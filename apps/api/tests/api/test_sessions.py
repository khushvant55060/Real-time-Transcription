"""Session library routes, including a refusal for another user's rows."""

from datetime import UTC, datetime, timedelta
from typing import Any

from tests.conftest import Api

_PASSWORD = "correct-horse-1"


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _problem(response: Any, status: int, code: str) -> None:
    body = response.json()
    assert response.status_code == status
    assert body["code"] == code
    assert body["detail"]


async def _user(api: Api, email: str) -> str:
    response = await api.client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 201
    token: str = response.json()["access_token"]
    return token


async def _create(api: Api, token: str, **extra: object) -> dict[str, Any]:
    body: dict[str, object] = {"language_mode": "hinglish", "text_only": True}
    body.update(extra)
    response = await api.client.post("/api/v1/sessions", headers=_bearer(token), json=body)
    assert response.status_code == 201, response.text
    payload: dict[str, Any] = response.json()
    return payload


async def test_text_session_search_and_snippet(api: Api) -> None:
    token = await _user(api, "ada@example.com")
    created = await _create(
        api,
        token,
        title="Thursday lecture",
        notes="bring the diagram",
        tags=["class", "class", " cache "],
        body="Aaj hum caching ke baare mein baat karenge",
    )
    assert created["status"] == "completed"
    assert created["tags"] == ["cache", "class"]
    assert created["segments"][0]["original_text"].startswith("Aaj hum")
    assert created["segments"][0]["language"] == "latin"
    matched = await api.scalar(
        "SELECT search_vector @@ plainto_tsquery('simple', :q) "
        "FROM sessions WHERE id = CAST(:id AS uuid)",
        {"q": "caching", "id": created["id"]},
    )
    assert matched is True
    listed = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"q": "caching"},
    )
    assert listed.status_code == 200
    items = listed.json()["items"]
    assert len(items) == 1
    assert items[0]["snippet"].startswith("Aaj hum")
    assert items[0]["duration_ms"] == 0
    notes = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"q": "diagram"},
    )
    assert notes.json()["items"][0]["id"] == created["id"]
    missed = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"q": "zzzz-not-there"},
    )
    assert missed.json()["items"] == []


async def test_idempotency_key_returns_the_same_session(api: Api) -> None:
    token = await _user(api, "ada@example.com")
    headers = {**_bearer(token), "Idempotency-Key": "create-lecture-1"}
    first = await api.client.post(
        "/api/v1/sessions",
        headers=headers,
        json={"title": "Lecture", "language_mode": "hi", "text_only": True},
    )
    second = await api.client.post(
        "/api/v1/sessions",
        headers=headers,
        json={"title": "Different", "language_mode": "en", "text_only": True},
    )
    assert first.status_code == 201
    assert second.status_code == 200
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["title"] == "Lecture"
    listed = await api.client.get("/api/v1/sessions", headers=_bearer(token))
    assert len(listed.json()["items"]) == 1


async def test_recording_session_rejects_a_body(api: Api) -> None:
    token = await _user(api, "ada@example.com")
    created = await api.client.post(
        "/api/v1/sessions",
        headers=_bearer(token),
        json={"title": "Live", "language_mode": "auto", "text_only": False},
    )
    assert created.status_code == 201
    assert created.json()["status"] == "recording"
    assert created.json()["segments"] == []
    rejected = await api.client.post(
        "/api/v1/sessions",
        headers=_bearer(token),
        json={
            "title": "Live",
            "language_mode": "auto",
            "text_only": False,
            "body": "should not be stored",
        },
    )
    _problem(rejected, 422, "VALIDATION_ERROR")


async def test_update_pin_archive_and_stale_version(api: Api) -> None:
    token = await _user(api, "ada@example.com")
    created = await _create(api, token, title="Notes", body="hello नमस्ते")
    assert created["segments"][0]["language"] == "mixed"
    original = created["segments"][0]["original_text"]
    updated = await api.client.patch(
        f"/api/v1/sessions/{created['id']}",
        headers=_bearer(token),
        json={
            "version": created["version"],
            "title": "Interview notes",
            "notes": "follow up",
            "is_pinned": True,
            "archived": True,
            "tags": ["work"],
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["title"] == "Interview notes"
    assert body["is_pinned"] is True
    assert body["archived_at"] is not None
    assert body["tags"] == ["work"]
    assert body["segments"][0]["original_text"] == original
    stale = await api.client.patch(
        f"/api/v1/sessions/{created['id']}",
        headers=_bearer(token),
        json={"version": created["version"], "title": "Too late"},
    )
    _problem(stale, 409, "CONFLICT")
    hidden = await api.client.get("/api/v1/sessions", headers=_bearer(token))
    assert hidden.json()["items"] == []
    archived = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"archived": "only"},
    )
    assert archived.json()["items"][0]["id"] == created["id"]


async def test_soft_delete_restore_and_filters(api: Api) -> None:
    token = await _user(api, "ada@example.com")
    hindi = await _create(api, token, title="Hindi", language_mode="hi", tags=["class"])
    english = await _create(api, token, title="English", language_mode="en", body="hello")
    deleted = await api.client.delete(
        f"/api/v1/sessions/{english['id']}",
        headers=_bearer(token),
        params={"version": english["version"]},
    )
    assert deleted.status_code == 204
    remaining = await api.client.get("/api/v1/sessions", headers=_bearer(token))
    assert [item["id"] for item in remaining.json()["items"]] == [hindi["id"]]
    restored = await api.client.post(
        f"/api/v1/sessions/{english['id']}/restore",
        headers=_bearer(token),
    )
    assert restored.status_code == 200
    by_language = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"language": "en"},
    )
    assert [item["id"] for item in by_language.json()["items"]] == [english["id"]]
    by_tag = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"tag": "class"},
    )
    assert [item["id"] for item in by_tag.json()["items"]] == [hindi["id"]]
    future = datetime.now(UTC) + timedelta(days=1)
    empty = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"from": future.isoformat()},
    )
    assert empty.json()["items"] == []


async def test_cursor_pages_do_not_repeat(api: Api) -> None:
    token = await _user(api, "ada@example.com")
    created = []
    for title in ("Alpha", "Bravo", "Charlie"):
        created.append(await _create(api, token, title=title))
    pinned = created[0]
    await api.client.patch(
        f"/api/v1/sessions/{pinned['id']}",
        headers=_bearer(token),
        json={"version": pinned["version"], "is_pinned": True},
    )
    first = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"limit": 2},
    )
    page = first.json()
    assert page["items"][0]["id"] == pinned["id"]
    assert page["next_cursor"]
    second = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"limit": 2, "cursor": page["next_cursor"]},
    )
    ids = [item["id"] for item in page["items"] + second.json()["items"]]
    assert second.json()["next_cursor"] is None
    assert len(ids) == len(set(ids)) == 3
    bad = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"cursor": "not-a-page"},
    )
    _problem(bad, 422, "VALIDATION_ERROR")


async def test_resume_and_finish_only_for_interrupted(api: Api) -> None:
    token = await _user(api, "ada@example.com")
    created = await _create(api, token, title="Cut off", text_only=False)
    refused = await api.client.post(
        f"/api/v1/sessions/{created['id']}/finish",
        headers=_bearer(token),
    )
    _problem(refused, 409, "CONFLICT")
    await api.execute(
        "UPDATE sessions SET status = 'interrupted' WHERE id = CAST(:id AS uuid)",
        {"id": created["id"]},
    )
    resumed = await api.client.post(
        f"/api/v1/sessions/{created['id']}/resume",
        headers=_bearer(token),
    )
    assert resumed.status_code == 200
    assert resumed.json()["status"] == "recording"
    await api.execute(
        "UPDATE sessions SET status = 'interrupted' WHERE id = CAST(:id AS uuid)",
        {"id": created["id"]},
    )
    finished = await api.client.post(
        f"/api/v1/sessions/{created['id']}/finish",
        headers=_bearer(token),
    )
    assert finished.status_code == 200
    assert finished.json()["status"] == "completed"
    banner = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(token),
        params={"status": "interrupted"},
    )
    assert banner.json()["items"] == []


async def test_another_user_cannot_read_or_change_a_session(api: Api) -> None:
    owner = await _user(api, "ada@example.com")
    other = await _user(api, "grace@example.com")
    created = await _create(api, owner, title="Private", body="secret phrase")
    session_id = created["id"]
    searched = await api.client.get(
        "/api/v1/sessions",
        headers=_bearer(other),
        params={"q": "secret"},
    )
    assert searched.json()["items"] == []
    paths = [
        ("GET", f"/api/v1/sessions/{session_id}", None),
        ("PATCH", f"/api/v1/sessions/{session_id}", {"version": 1, "title": "Stolen"}),
        ("DELETE", f"/api/v1/sessions/{session_id}?version=1", None),
        ("POST", f"/api/v1/sessions/{session_id}/restore", None),
        ("POST", f"/api/v1/sessions/{session_id}/resume", None),
        ("POST", f"/api/v1/sessions/{session_id}/finish", None),
    ]
    for method, path, payload in paths:
        response = await api.client.request(method, path, headers=_bearer(other), json=payload)
        assert response.status_code == 404, (method, path, response.text)
        assert response.json()["code"] == "NOT_FOUND"
