"""Account routes."""

from datetime import UTC, datetime
from decimal import Decimal

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.cookies import clear_refresh_cookie, set_refresh_cookie
from app.api.deps import CurrentUser, DbSession, SettingsDep, reject_foreign_origin
from app.domain import REFRESH_COOKIE
from app.errors import LoginDenied
from app.repositories.usage import UsageRepository
from app.schemas.auth import (
    AuthOut,
    AuthStatusOut,
    LoginIn,
    MePatch,
    MonthUsageOut,
    ProductOut,
    RegisterIn,
    UserOut,
)
from app.security.client_ip import client_info, client_ip
from app.security.rate_limit import (
    assert_password_allowed,
    auth_limit,
    record_password_failure,
    refresh_limit,
    signup_limit,
)
from app.services.auth import AuthService
from app.services.controls import load_controls
from app.services.turnstile import verify_turnstile

router = APIRouter()


def _service(session: DbSession, settings: SettingsDep) -> AuthService:
    return AuthService(session, settings)


@router.get("/auth/status", response_model=AuthStatusOut)
async def auth_status(session: DbSession, settings: SettingsDep) -> AuthStatusOut:
    controls = await load_controls(session, settings)
    key = settings.turnstile_site_key.strip()
    site_key = key if controls.turnstile_enabled and key else None
    return AuthStatusOut(
        signup_enabled=controls.signup_enabled and not controls.emergency_lock,
        turnstile_site_key=site_key,
    )


@router.post("/auth/register", response_model=AuthOut, status_code=status.HTTP_201_CREATED)
async def register(
    body: RegisterIn,
    request: Request,
    response: Response,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> AuthOut:
    info = client_info(request)
    await auth_limit(request, settings, body.email)
    await signup_limit(request, settings)
    controls = await load_controls(session, settings)
    if controls.turnstile_enabled:
        await verify_turnstile(
            body.turnstile_token,
            settings.turnstile_secret.get_secret_value(),
            client_ip(request),
        )
    issued = await _service(session, settings).register(
        body.email,
        body.password,
        body.display_name,
        info,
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
    info = client_info(request)
    await auth_limit(request, settings, body.email)
    await assert_password_allowed(request, body.email)
    try:
        issued = await _service(session, settings).login(body.email, body.password, info)
    except LoginDenied:
        await record_password_failure(request, settings, body.email, info)
        raise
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
    await refresh_limit(request, settings)
    issued = await _service(session, settings).refresh(
        request.cookies.get(REFRESH_COOKIE),
        client_info(request).user_agent,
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
    await _service(session, settings).logout(
        request.cookies.get(REFRESH_COOKIE), client_info(request)
    )
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_refresh_cookie(response, settings)
    return response


@router.post("/auth/logout-all", status_code=status.HTTP_204_NO_CONTENT)
async def logout_all(
    request: Request,
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
    _: None = Depends(reject_foreign_origin),
) -> Response:
    await _service(session, settings).logout_all(user, client_info(request))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_refresh_cookie(response, settings)
    return response


@router.get("/me", response_model=UserOut)
async def me(user: CurrentUser, session: DbSession, settings: SettingsDep) -> UserOut:
    return await _service(session, settings).profile(user)


@router.get("/me/product", response_model=ProductOut)
async def my_product(user: CurrentUser, session: DbSession, settings: SettingsDep) -> ProductOut:
    del user
    controls = await load_controls(session, settings)
    return ProductOut(
        transcription_enabled=controls.transcription_enabled,
        read_aloud_enabled=controls.read_aloud_enabled,
    )


@router.get("/me/usage", response_model=MonthUsageOut)
async def my_usage(user: CurrentUser, session: DbSession) -> MonthUsageOut:
    now = datetime.now(UTC)
    start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    row = await UsageRepository(session).breakdown(start, user.id)
    seconds = row.stt_audio_seconds.quantize(Decimal("0.001"))
    return MonthUsageOut(
        transcription_seconds=str(seconds),
        read_aloud_characters=row.tts_characters,
    )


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
    request: Request,
    user: CurrentUser,
    session: DbSession,
    settings: SettingsDep,
) -> Response:
    await _service(session, settings).delete_account(user, client_info(request))
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_refresh_cookie(response, settings)
    return response
