"""Account routes."""

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.cookies import clear_refresh_cookie, set_refresh_cookie
from app.api.deps import CurrentUser, DbSession, SettingsDep, reject_foreign_origin, user_agent
from app.domain import REFRESH_COOKIE
from app.schemas.auth import AuthOut, LoginIn, MePatch, RegisterIn, UserOut
from app.security.rate_limit import auth_limit, refresh_limit
from app.services.auth import AuthService

router = APIRouter()


def _service(session: DbSession, settings: SettingsDep) -> AuthService:
    return AuthService(session, settings)


@router.post("/auth/register", response_model=AuthOut, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterIn,
    request: Request,
    response: Response,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> AuthOut:
    auth_limit(request, settings, body.email)
    issued = await _service(session, settings).register(
        body.email,
        body.password,
        body.display_name,
        user_agent(request),
    )
    set_refresh_cookie(response, issued.refresh_token, settings)
    return issued.body


@router.post("/auth/login", response_model=AuthOut)
async def login(
    body: LoginIn,
    request: Request,
    response: Response,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> AuthOut:
    auth_limit(request, settings, body.email)
    issued = await _service(session, settings).login(
        body.email,
        body.password,
        user_agent(request),
    )
    set_refresh_cookie(response, issued.refresh_token, settings)
    return issued.body


@router.post("/auth/refresh", response_model=AuthOut)
async def refresh(
    request: Request,
    response: Response,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> AuthOut:
    refresh_limit(request, settings)
    issued = await _service(session, settings).refresh(
        request.cookies.get(REFRESH_COOKIE),
        user_agent(request),
    )
    set_refresh_cookie(response, issued.refresh_token, settings)
    return issued.body


@router.post("/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> Response:
    await _service(session, settings).logout(request.cookies.get(REFRESH_COOKIE))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_refresh_cookie(response, settings)
    return response


@router.post("/auth/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> Response:
    await _service(session, settings).logout_all(user.id)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_refresh_cookie(response, settings)
    return response


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser, session: DbSession, settings: SettingsDep) -> UserOut:
    return await _service(session, settings).profile(user)


@router.patch("/me", response_model=UserOut)
async def update_me(
    body: MePatch,
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
) -> UserOut:
    return await _service(session, settings).update_profile(user, body)


@router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def delete_me(
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
) -> Response:
    await _service(session, settings).delete_account(user.id)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_refresh_cookie(response, settings)
    return response
