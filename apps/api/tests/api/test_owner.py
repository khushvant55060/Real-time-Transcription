"""Owner access, session source, switches, and the password lock."""

from typing import Any

from app.config import get_settings
from app.main import app
from tests.conftest import Api

_PASSWORD = "correct-horse-1"


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _problem(response: Any, status: int, code: str) -> dict[str, Any]:
    body = response.json()
    assert response.status_code == status
    assert body["code"] == code
    return body


async def _register(api: Api, email: str) -> tuple[str, str]:
    response = await api.client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": _PASSWORD, "display_name": "Ada"},
    )
    assert response.status_code == 201, response.text
    body = response.json()
    return body["access_token"], body["user"]["id"]


async def _owner(api: Api) -> str:
    token, _user_id = await _register(api, "owner@example.com")
    await api.execute("UPDATE users SET is_owner = true WHERE email = 'owner@example.com'")
    return token


async def test_member_cannot_open_the_owner_page(api: Api) -> None:
    token, _user_id = await _register(api, "ada@example.com")
    response = await api.client.get("/api/v1/owner/people", headers=_bearer(token))
    _problem(response, 403, "FORBIDDEN")


async def test_pasted_and_spoken_sessions_are_labeled(api: Api) -> None:
    token, _user_id = await _register(api, "ada@example.com")
    pasted = await api.client.post(
        "/api/v1/sessions",
        headers=_bearer(token),
        json={"title": "Notes", "language_mode": "auto", "text_only": True, "body": "Hello"},
    )
    spoken = await api.client.post(
        "/api/v1/sessions",
        headers=_bearer(token),
        json={"title": "Live", "language_mode": "en", "text_only": False},
    )
    assert pasted.status_code == 201
    assert spoken.status_code == 201
    assert pasted.json()["source"] == "pasted"
    assert spoken.json()["source"] == "recording"
    listed = await api.client.get("/api/v1/sessions?source=pasted", headers=_bearer(token))
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()["items"]] == [pasted.json()["id"]]


async def test_owner_sees_people_and_titles_without_transcript_text(api: Api) -> None:
    owner = await _owner(api)
    member, member_id = await _register(api, "ada@example.com")
    created = await api.client.post(
        "/api/v1/sessions",
        headers=_bearer(member),
        json={
            "title": "Thursday lecture",
            "language_mode": "hi",
            "text_only": True,
            "body": "A private sentence",
        },
    )
    assert created.status_code == 201
    detail = await api.client.get(f"/api/v1/owner/people/{member_id}", headers=_bearer(owner))
    assert detail.status_code == 200
    body = detail.json()
    assert body["email"] == "ada@example.com"
    assert body["sessions"][0]["title"] == "Thursday lecture"
    assert "A private sentence" not in detail.text
    assert "segments" not in body


async def test_suspend_blocks_the_right_password_only(api: Api) -> None:
    owner = await _owner(api)
    _member, member_id = await _register(api, "ada@example.com")
    paused = await api.client.post(
        f"/api/v1/owner/people/{member_id}/suspend",
        headers=_bearer(owner),
    )
    assert paused.status_code == 200
    wrong = await api.client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": "not-the-password"},
    )
    body = _problem(wrong, 401, "UNAUTHORIZED")
    assert body["detail"] == "Email or password is incorrect."
    right = await api.client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": _PASSWORD},
    )
    paused_body = _problem(right, 401, "UNAUTHORIZED")
    assert paused_body["detail"] == "This account is paused."


async def test_owner_can_pause_signup_and_recording(api: Api) -> None:
    owner = await _owner(api)
    token, _user_id = await _register(api, "ada@example.com")
    paused = await api.client.patch(
        "/api/v1/owner/controls",
        headers=_bearer(owner),
        json={"signup_enabled": False, "transcription_enabled": False},
    )
    assert paused.status_code == 200
    assert paused.json()["signup_enabled"] is False
    signup = await api.client.post(
        "/api/v1/auth/register",
        json={"email": "new@example.com", "password": _PASSWORD},
    )
    assert _problem(signup, 403, "FORBIDDEN")["detail"] == "Sign-up is paused."
    recording = await api.client.post(
        "/api/v1/sessions",
        headers=_bearer(token),
        json={"language_mode": "en", "text_only": False},
    )
    assert recording.status_code == 403
    pasted = await api.client.post(
        "/api/v1/sessions",
        headers=_bearer(token),
        json={"language_mode": "auto", "text_only": True, "body": "Still saved"},
    )
    assert pasted.status_code == 201


async def test_activity_records_signup_and_hides_the_password(api: Api) -> None:
    owner = await _owner(api)
    await api.client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": _PASSWORD},
    )
    activity = await api.client.get("/api/v1/owner/activity", headers=_bearer(owner))
    assert activity.status_code == 200
    actions = {item["action"] for item in activity.json()["items"]}
    assert "signup" in actions
    assert "login_failed" in actions
    assert _PASSWORD not in activity.text


async def test_repeated_wrong_passwords_lock_the_email(api: Api) -> None:
    app.dependency_overrides[get_settings] = lambda: get_settings().model_copy(
        update={
            "speech_provider": "fake",
            "auth_rate_per_minute": 1_000,
            "signup_per_hour": 1_000,
            "ticket_rate_per_minute": 1_000,
            "password_failure_limit": 2,
        }
    )
    await _register(api, "ada@example.com")
    for _ in range(2):
        wrong = await api.client.post(
            "/api/v1/auth/login",
            json={"email": "ada@example.com", "password": "not-the-password"},
        )
        assert wrong.status_code == 401
    locked = await api.client.post(
        "/api/v1/auth/login",
        json={"email": "ada@example.com", "password": _PASSWORD},
    )
    assert locked.status_code == 429
    assert "this email" in locked.json()["detail"]
