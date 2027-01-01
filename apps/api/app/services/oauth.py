"""OAuth clients. Each turns an authorization code into a verified identity."""

from dataclasses import dataclass
from typing import Any, Protocol
from urllib.parse import urlencode

import httpx

from app.core.config import Settings
from app.core.errors import InvalidInputError, UnavailableError
from app.core.security import pkce_challenge


@dataclass(frozen=True)
class Identity:
    provider: str
    subject: str
    email: str
    name: str


class OAuthClient(Protocol):
    def authorize_url(self, *, state: str, verifier: str, redirect_uri: str) -> str: ...

    async def identity(self, *, code: str, verifier: str, redirect_uri: str) -> Identity: ...


class _HttpOAuthClient:
    name: str
    authorize_endpoint: str
    token_endpoint: str
    scope: str

    def __init__(self, client_id: str, client_secret: str, http: httpx.AsyncClient) -> None:
        self.client_id, self.client_secret, self.http = client_id, client_secret, http

    def authorize_url(self, *, state: str, verifier: str, redirect_uri: str) -> str:
        query = {
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "response_type": "code",
            "scope": self.scope,
            "state": state,
            "code_challenge": pkce_challenge(verifier),
            "code_challenge_method": "S256",
        }
        return f"{self.authorize_endpoint}?{urlencode(query)}"

    async def _json(self, method: str, url: str, **kwargs: Any) -> Any:
        try:
            response = await self.http.request(method, url, timeout=10, **kwargs)
            response.raise_for_status()
            return response.json()
        except (httpx.HTTPError, ValueError) as error:
            raise UnavailableError("The sign-in provider did not answer. Please try again.") from error

    async def _access_token(self, code: str, verifier: str, redirect_uri: str) -> str:
        form = {
            "grant_type": "authorization_code",
            "client_id": self.client_id,
            "client_secret": self.client_secret,
            "code": code,
            "code_verifier": verifier,
            "redirect_uri": redirect_uri,
        }
        body = await self._json("POST", self.token_endpoint, data=form, headers={"Accept": "application/json"})
        token = body.get("access_token")
        if not isinstance(token, str):
            raise InvalidInputError("Sign-in was not completed. Please try again.")
        return token


class GoogleClient(_HttpOAuthClient):
    name = "google"
    authorize_endpoint = "https://accounts.google.com/o/oauth2/v2/auth"
    token_endpoint = "https://oauth2.googleapis.com/token"  # noqa: S105
    scope = "openid email profile"

    async def identity(self, *, code: str, verifier: str, redirect_uri: str) -> Identity:
        token = await self._access_token(code, verifier, redirect_uri)
        info = await self._json(
            "GET", "https://openidconnect.googleapis.com/v1/userinfo", headers={"Authorization": f"Bearer {token}"}
        )
        if not info.get("email") or info.get("email_verified") is not True:
            raise InvalidInputError("Your Google account has no verified email address.")
        return Identity("google", str(info["sub"]), info["email"].lower(), info.get("name") or "")


class GitHubClient(_HttpOAuthClient):
    name = "github"
    authorize_endpoint = "https://github.com/login/oauth/authorize"
    token_endpoint = "https://github.com/login/oauth/access_token"  # noqa: S105
    scope = "read:user user:email"

    async def identity(self, *, code: str, verifier: str, redirect_uri: str) -> Identity:
        token = await self._access_token(code, verifier, redirect_uri)
        headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json"}
        user = await self._json("GET", "https://api.github.com/user", headers=headers)
        emails = await self._json("GET", "https://api.github.com/user/emails", headers=headers)
        email = next((e["email"] for e in emails if e.get("primary") and e.get("verified")), None)
        if email is None:
            raise InvalidInputError("Your GitHub account has no verified primary email address.")
        return Identity("github", str(user["id"]), email.lower(), user.get("name") or user["login"])


def oauth_clients(settings: Settings, http: httpx.AsyncClient) -> dict[str, OAuthClient]:
    """Only providers with a configured client ID are offered."""
    clients: dict[str, OAuthClient] = {}
    if settings.google_client_id:
        clients["google"] = GoogleClient(
            settings.google_client_id, settings.google_client_secret.get_secret_value(), http
        )
    if settings.github_client_id:
        clients["github"] = GitHubClient(
            settings.github_client_id, settings.github_client_secret.get_secret_value(), http
        )
    return clients
