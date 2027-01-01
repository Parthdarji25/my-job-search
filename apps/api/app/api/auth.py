import hmac
import json
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from app.api.deps import SESSION_COOKIE, AuthDep, CurrentUser, SettingsDep, rate_limit
from app.core.config import Settings
from app.core.errors import DomainError, NotFoundError
from app.core.security import new_token
from app.schemas.auth import Me, SignInOptions, TestSignIn
from app.services.oauth import Identity, OAuthClient

router = APIRouter(prefix="/auth", tags=["auth"])
FLOW_COOKIE = "jobpilot_oauth"
FLOW_SECONDS = 600


def _set_cookie(response: Response, settings: Settings, name: str, value: str, max_age: int) -> None:
    response.set_cookie(
        name, value, max_age=max_age, path="/", httponly=True, secure=settings.is_production, samesite="lax"
    )


def _client(request: Request, provider: str) -> OAuthClient:
    client: OAuthClient | None = request.app.state.oauth.get(provider)
    if client is None:
        raise NotFoundError("This sign-in method is not available.")
    return client


def _callback_url(settings: Settings, provider: str) -> str:
    return f"{settings.web_origin}/api/auth/{provider}/callback"


@router.get("/options")
async def options(request: Request, settings: SettingsDep) -> SignInOptions:
    test = ["test"] if settings.test_sign_in_enabled else []
    return SignInOptions(providers=[*request.app.state.oauth, *test])


@router.get("/me")
async def me(user: CurrentUser, auth: AuthDep) -> Me:
    return Me(id=user.id, email=user.email, name=user.name, providers=await auth.connected_providers(user.id))


@router.get("/{provider}/start", dependencies=[rate_limit("auth", limit=20, seconds=60)])
async def start(
    provider: Literal["google", "github"], request: Request, settings: SettingsDep, link: bool = False
) -> RedirectResponse:
    """Send the browser to the provider. State and the PKCE verifier wait in a short-lived cookie."""
    client = _client(request, provider)
    state, verifier = new_token(), new_token()
    url = client.authorize_url(state=state, verifier=verifier, redirect_uri=_callback_url(settings, provider))
    response = RedirectResponse(url, status_code=303)
    flow = json.dumps({"p": provider, "s": state, "v": verifier, "l": link}, separators=(",", ":"))
    _set_cookie(response, settings, FLOW_COOKIE, flow, FLOW_SECONDS)
    return response


@router.get("/{provider}/callback", dependencies=[rate_limit("auth", limit=20, seconds=60)])
async def callback(
    provider: Literal["google", "github"],
    request: Request,
    auth: AuthDep,
    settings: SettingsDep,
    code: Annotated[str, Query(max_length=2048)] = "",
    state: Annotated[str, Query(max_length=200)] = "",
) -> RedirectResponse:
    try:
        flow = json.loads(request.cookies.get(FLOW_COOKIE, ""))
        valid = flow["p"] == provider and bool(code) and hmac.compare_digest(str(flow["s"]), state)
        verifier, link = str(flow["v"]), bool(flow["l"])
    except (ValueError, KeyError, TypeError):
        valid, verifier, link = False, "", False

    def finish(path: str) -> RedirectResponse:
        response = RedirectResponse(f"{settings.web_origin}{path}", status_code=303)
        response.delete_cookie(FLOW_COOKIE, path="/")
        return response

    if not valid:
        return finish("/sign-in?" + urlencode({"error": "invalid_state"}))
    try:
        identity = await _client(request, provider).identity(
            code=code, verifier=verifier, redirect_uri=_callback_url(settings, provider)
        )
        current = await auth.authenticate(request.cookies.get(SESSION_COOKIE)) if link else None
        _, token = await auth.sign_in(identity, current_user_id=current.id if current else None)
    except DomainError as error:
        return finish("/sign-in?" + urlencode({"error": error.code}))
    response = finish("/settings?connected=1" if link else "/home")
    _set_cookie(response, settings, SESSION_COOKIE, token, settings.session_days * 86400)
    return response


@router.post("/test", dependencies=[rate_limit("auth-test", limit=300, seconds=60)])
async def test_sign_in(body: TestSignIn, response: Response, auth: AuthDep, settings: SettingsDep) -> Me:
    """Sign in without a provider, for automated tests. Production refuses to start with this enabled."""
    if settings.is_production or not settings.test_sign_in_enabled:
        raise NotFoundError("This sign-in method is not available.")
    email = body.email.lower()
    user, token = await auth.sign_in(Identity("test", email, email, body.name))
    _set_cookie(response, settings, SESSION_COOKIE, token, settings.session_days * 86400)
    return Me(id=user.id, email=user.email, name=user.name, providers=["test"])


@router.post("/sign-out", status_code=204)
async def sign_out(request: Request, auth: AuthDep) -> Response:
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        await auth.sign_out(token)
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response


@router.post("/sign-out-everywhere", status_code=204)
async def sign_out_everywhere(user: CurrentUser, auth: AuthDep) -> Response:
    await auth.sign_out_everywhere(user.id)
    response = Response(status_code=204)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return response
