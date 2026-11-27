"""Sign-in and ticket routes refuse a burst from one address."""

from app.config import get_settings
from app.main import app
from app.security.rate_limit import reset_limits
from tests.conftest import Api

_PASSWORD = "correct-horse-1"


def _tight() -> None:
    reset_limits()
    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(
        update={
            "speech_provider": "fake",
            "auth_rate_per_minute": 2,
            "ticket_rate_per_minute": 2,
        }
    )


async def test_login_returns_retry_after(api: Api) -> None:
    _tight()
    body = {"email": "nobody@example.com", "password": "not-the-password"}
    for _ in range(2):
        response = await api.client.post("/api/v1/auth/login", json=body)
        assert response.status_code == 401
    blocked = await api.client.post("/api/v1/auth/login", json=body)
    assert blocked.status_code == 429
    assert blocked.headers["retry-after"] == "60"
    assert blocked.json()["code"] == "RATE_LIMITED"


async def test_ticket_route_is_limited_per_account(api: Api) -> None:
    registered = await api.client.post(
        "/api/v1/auth/register",
        json={"email": "tickets@example.com", "password": _PASSWORD},
    )
    assert registered.status_code == 201
    token = registered.json()["access_token"]
    created = await api.client.post(
        "/api/v1/sessions",
        headers={"Authorization": f"Bearer {token}"},
        json={"language_mode": "en", "text_only": False},
    )
    assert created.status_code == 201
    session_id = created.json()["id"]
    _tight()
    headers = {"Authorization": f"Bearer {token}"}
    for _ in range(2):
        allowed = await api.client.post(f"/api/v1/sessions/{session_id}/ws-ticket", headers=headers)
        assert allowed.status_code == 200
    blocked = await api.client.post(f"/api/v1/sessions/{session_id}/ws-ticket", headers=headers)
    assert blocked.status_code == 429
    assert blocked.json()["code"] == "RATE_LIMITED"
