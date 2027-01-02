import hmac
import json
import uuid
from typing import Annotated, Literal
from urllib.parse import urlencode

from fastapi import APIRouter, Query, Request, Response
from fastapi.responses import RedirectResponse

from app.api.deps import SESSION_COOKIE, AuthDep, CurrentUser, SettingsDep, rate_limit
from app.core.config import Settings
from app.core.errors import ConflictError, DomainError, NotFoundError, NotSignedInError
from app.core.security import new_token, own_path
from app.schemas.auth import LinkStart, Me, SignInOptions, TestSignIn, Visitor
from app.services.oauth import Identity, OAuthClient

router = APIRouter(prefix="/auth", tags=["auth"])
FLOW_COOKIE = "jobpilot_oauth"
FLOW_SECONDS = 600


def _set_cookie(response: Response, settings: Settings, name: str, value: str, max_age: int) -> None:
    # region: cookie
    response.set_cookie(
        settings.cookie_name(name),
        value,
        max_age=max_age,
        path="/",
        httponly=True,
        secure=settings.is_production,
        samesite="lax",
    )
    # endregion: cookie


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


@router.get("/visitor")
async def visitor(request: Request, auth: AuthDep, settings: SettingsDep) -> Visitor:
    """For pages that need no login. Being signed out is a normal answer here, not an error."""
    try:
        await auth.authenticate(request.cookies.get(settings.cookie_name(SESSION_COOKIE)))
    except NotSignedInError:
        return Visitor(signed_in=False)
    return Visitor(signed_in=True)


def _begin(
    request: Request,
    response: Response,
    settings: Settings,
    provider: str,
    *,
    back_to: str = "/home",
    link_user: uuid.UUID | None = None,
) -> str:
    """Return the provider's address. State, verifier and where to go afterwards wait in a short-lived cookie."""
    client = _client(request, provider)
    state, verifier = new_token(), new_token()
    flow = {"p": provider, "s": state, "v": verifier, "u": str(link_user) if link_user else None, "n": back_to}
    value = json.dumps(flow, separators=(",", ":"))
    _set_cookie(response, settings, FLOW_COOKIE, value, FLOW_SECONDS)
    return client.authorize_url(state=state, verifier=verifier, redirect_uri=_callback_url(settings, provider))


@router.get("/{provider}/start", dependencies=[rate_limit("auth", limit=20, seconds=60)])
async def start(
    provider: Literal["google", "github"],
    request: Request,
    settings: SettingsDep,
    back_to: Annotated[str, Query(alias="next", description="A page of this site to open afterwards")] = "",
) -> RedirectResponse:
    response = RedirectResponse("/", status_code=303)
    response.headers["location"] = _begin(request, response, settings, provider, back_to=own_path(back_to))
    return response


@router.post("/{provider}/link", dependencies=[rate_limit("auth", limit=20, seconds=60)])
async def link(
    provider: Literal["google", "github"],
    request: Request,
    response: Response,
    user: CurrentUser,
    settings: SettingsDep,
) -> LinkStart:
    """Start connecting another sign-in method. A POST, so another website cannot trigger it."""
    return LinkStart(url=_begin(request, response, settings, provider, link_user=user.id))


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
        flow = json.loads(request.cookies.get(settings.cookie_name(FLOW_COOKIE), ""))
        valid = flow["p"] == provider and bool(code) and hmac.compare_digest(str(flow["s"]), state)
        verifier, link_user = str(flow["v"]), uuid.UUID(flow["u"]) if flow["u"] else None
        back_to = own_path(str(flow["n"]))
    except (ValueError, KeyError, TypeError):
        valid, verifier, link_user, back_to = False, "", None, "/home"

    def finish(path: str) -> RedirectResponse:
        response = RedirectResponse(f"{settings.web_origin}{path}", status_code=303)
        response.delete_cookie(
            settings.cookie_name(FLOW_COOKIE), path="/", secure=settings.is_production, httponly=True
        )
        return response

    def refuse(code: str) -> RedirectResponse:
        # The next try still knows where the person wanted to go.
        return finish("/sign-in?" + urlencode({"error": code} | ({"next": back_to} if back_to != "/home" else {})))

    if not valid:
        return refuse("invalid_state")
    try:
        identity = await _client(request, provider).identity(
            code=code, verifier=verifier, redirect_uri=_callback_url(settings, provider)
        )
        current = (
            await auth.authenticate(request.cookies.get(settings.cookie_name(SESSION_COOKIE))) if link_user else None
        )
        if current is not None and current.id != link_user:
            raise ConflictError("You signed in as someone else while connecting this method.")
        _, token = await auth.sign_in(identity, current_user_id=current.id if current else None)
    except DomainError as error:
        return refuse(error.code)
    response = finish("/settings?connected=1" if link_user else back_to)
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
async def sign_out(request: Request, auth: AuthDep, settings: SettingsDep) -> Response:
    token = request.cookies.get(settings.cookie_name(SESSION_COOKIE))
    if token:
        await auth.sign_out(token)
    response = Response(status_code=204)
    response.delete_cookie(settings.cookie_name(SESSION_COOKIE), path="/", secure=settings.is_production, httponly=True)
    return response


@router.post("/sign-out-everywhere", status_code=204)
async def sign_out_everywhere(user: CurrentUser, auth: AuthDep, settings: SettingsDep) -> Response:
    await auth.sign_out_everywhere(user.id)
    response = Response(status_code=204)
    response.delete_cookie(settings.cookie_name(SESSION_COOKIE), path="/", secure=settings.is_production, httponly=True)
    return response
