"""Account routes: register, login, refresh rotation, and profile."""

from datetime import UTC, datetime, timedelta
from typing import Any

import jwt

from app.config import get_settings
from tests.conftest import Api

_PASSWORD = "correct-horse-1"


def _problem(response: Any, status: int, code: str) -> dict[str, Any]:
    body = response.json()
    assert response.status_code == status
    assert body["code"] == code
    assert body["detail"]
    assert body["status"] == status
    return body


def _cookie(response: Any) -> str:
    header = response.headers.get("set-cookie", "")
    assert "vaaniflow_refresh=" in header
    pair = header.split(";", 1)[0]
    return pair.split("=", 1)[1]


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _register(api: Api, email: str = "ada@example.com") -> Any:
    return await api.client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": _PASSWORD, "display_name": "Ada"},
    )


async def test_register_sets_an_httponly_cookie_and_hides_the_password(api: Api) -> None:
    response = await _register(api)
    body = response.json()
    assert response.status_code == 201
    assert body["token_type"] == "Bearer"
    assert body["user"]["email"] == "ada@example.com"
    assert body["user"]["display_name"] == "Ada"
    assert "password" not in response.text
    cookie = response.headers.get("set-cookie", "").lower()
    assert "httponly" in cookie
    if get_settings().cookie_secure:
        assert "samesite=none" in cookie
    else:
        assert "samesite=lax" in cookie
    me = await api.client.get("/api/v1/me", headers=_bearer(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["email"] == "ada@example.com"


async def test_duplicate_email_is_a_conflict(api: Api) -> None:
    assert (await _register(api)).status_code == 201
    again = await _register(api, "ADA@example.com")
    _problem(again, 409, "CONFLICT")


async def test_short_password_is_rejected_without_echoing_it(api: Api) -> None:
    response = await api.client.post(
        "/api/v1/auth/register",
        json={"email": "ada@example.com", "password": "tiny"},
    )
    _problem(response, 422, "VALIDATION_ERROR")
    assert "tiny" not in response.text


async def test_login_and_unknown_or_wrong_password(api: Api) -> None:
    await _register(api)
    ok = await api.client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": _PASSWORD},
    )
    assert ok.status_code == 200
    wrong = await api.client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": "not-the-password"},
    )
    _problem(wrong, 401, "UNAUTHORIZED")
    missing = await api.client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": _PASSWORD},
    )
    _problem(missing, 401, "UNAUTHORIZED")
    assert wrong.json()["detail"] == missing.json()["detail"]


async def test_me_requires_a_token(api: Api) -> None:
    _problem(await api.client.get("/api/v1/me"), 401, "UNAUTHORIZED")


async def test_patch_profile_and_settings(api: Api) -> None:
    registered = await _register(api)
    token = registered.json()["access_token"]
    response = await api.client.patch(
        "/api/v1/me",
        headers=_bearer(token),
        json={
            "display_name": "Augusta",
            "settings": {"language_mode": "hinglish", "theme": "dark", "speed": 1.25},
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["display_name"] == "Augusta"
    assert body["settings"]["language_mode"] == "hinglish"
    assert body["settings"]["theme"] == "dark"
    assert body["settings"]["speed"] == 1.25


async def test_refresh_rotates_and_reuse_revokes_the_family(api: Api) -> None:
    registered = await _register(api)
    cookie_a = _cookie(registered)
    api.client.cookies.clear()
    refreshed = await api.client.post(
        "/api/v1/auth/refresh",
        headers={"cookie": f"vaaniflow_refresh={cookie_a}"},
    )
    assert refreshed.status_code == 200
    cookie_b = _cookie(refreshed)
    api.client.cookies.clear()
    reused = await api.client.post(
        "/api/v1/auth/refresh",
        headers={"cookie": f"vaaniflow_refresh={cookie_a}"},
    )
    _problem(reused, 401, "UNAUTHORIZED")
    api.client.cookies.clear()
    after_reuse = await api.client.post(
        "/api/v1/auth/refresh",
        headers={"cookie": f"vaaniflow_refresh={cookie_b}"},
    )
    _problem(after_reuse, 401, "UNAUTHORIZED")


async def test_logout_revokes_the_current_cookie(api: Api) -> None:
    registered = await _register(api)
    cookie = _cookie(registered)
    api.client.cookies.clear()
    logged_out = await api.client.post(
        "/api/v1/auth/logout",
        headers={"cookie": f"vaaniflow_refresh={cookie}"},
    )
    assert logged_out.status_code == 204
    api.client.cookies.clear()
    refreshed = await api.client.post(
        "/api/v1/auth/refresh",
        headers={"cookie": f"vaaniflow_refresh={cookie}"},
    )
    _problem(refreshed, 401, "UNAUTHORIZED")


async def test_logout_everywhere_revokes_older_cookies(api: Api) -> None:
    registered = await _register(api)
    cookie_a = _cookie(registered)
    signed_in = await api.client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": _PASSWORD},
    )
    cookie_b = _cookie(signed_in)
    token = signed_in.json()["access_token"]
    api.client.cookies.clear()
    gone = await api.client.post("/api/v1/auth/logout-all", headers=_bearer(token))
    assert gone.status_code == 204
    for cookie in (cookie_a, cookie_b):
        api.client.cookies.clear()
        refreshed = await api.client.post(
            "/api/v1/auth/refresh",
            headers={"cookie": f"vaaniflow_refresh={cookie}"},
        )
        _problem(refreshed, 401, "UNAUTHORIZED")


async def test_delete_account_removes_login(api: Api) -> None:
    registered = await _register(api)
    token = registered.json()["access_token"]
    deleted = await api.client.delete("/api/v1/me", headers=_bearer(token))
    assert deleted.status_code == 204
    login = await api.client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": _PASSWORD},
    )
    _problem(login, 401, "UNAUTHORIZED")


async def test_foreign_origin_is_rejected(api: Api) -> None:
    response = await api.client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": _PASSWORD},
        headers={"origin": "https://evil.example"},
    )
    _problem(response, 403, "FORBIDDEN")


async def test_expired_or_wrong_token_type_is_rejected(api: Api) -> None:
    registered = await _register(api)
    user_id = registered.json()["user"]["id"]
    secret = get_settings().jwt_secret.get_secret_value()
    expired = jwt.encode(
        {
            "sub": user_id,
            "typ": "access",
            "exp": datetime.now(UTC) - timedelta(minutes=5),
        },
        secret,
        algorithm="HS256",
    )
    wrong_type = jwt.encode(
        {"sub": user_id, "typ": "refresh", "exp": datetime.now(UTC) + timedelta(minutes=5)},
        secret,
        algorithm="HS256",
    )
    for token in (expired, wrong_type):
        response = await api.client.get("/api/v1/me", headers=_bearer(token))
        _problem(response, 401, "UNAUTHORIZED")
