"""TXT and PDF downloads stay inside the owner's library."""

from typing import Any

from tests.conftest import Api

_PASSWORD = "correct-horse-1"


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def _user(api: Api, email: str) -> str:
    response = await api.client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": _PASSWORD},
    )
    assert response.status_code == 201
    token: str = response.json()["access_token"]
    return token


async def _create(api: Api, token: str) -> dict[str, Any]:
    response = await api.client.post(
        "/api/v1/sessions",
        headers=_bearer(token),
        json={
            "title": "Thursday lecture",
            "language_mode": "hinglish",
            "text_only": True,
            "body": "Aaj hum caching ke baare mein baat karenge",
        },
    )
    assert response.status_code == 201, response.text
    payload: dict[str, Any] = response.json()
    return payload


async def test_export_uses_the_edit_and_embeds_devanagari(api: Api) -> None:
    token = await _user(api, "export@example.com")
    created = await _create(api, token)
    segment = created["segments"][0]
    edited = await api.client.patch(
        f"/api/v1/segments/{segment['id']}",
        headers=_bearer(token),
        json={"version": segment["version"], "text": "नमस्ते caching"},
    )
    assert edited.status_code == 200
    txt = await api.client.get(
        f"/api/v1/sessions/{created['id']}/export",
        headers=_bearer(token),
        params={"format": "txt", "version": "edited", "timestamps": "true"},
    )
    assert txt.status_code == 200
    assert txt.headers["content-type"].startswith("text/plain")
    assert "Thursday lecture" in txt.text
    assert "नमस्ते caching" in txt.text
    assert "[00:00–00:00]" in txt.text
    assert "Aaj hum" not in txt.text
    original = await api.client.get(
        f"/api/v1/sessions/{created['id']}/export",
        headers=_bearer(token),
        params={"format": "txt", "version": "original"},
    )
    assert "Aaj hum caching" in original.text
    assert "[00:00" not in original.text
    pdf = await api.client.get(
        f"/api/v1/sessions/{created['id']}/export",
        headers=_bearer(token),
        params={"format": "pdf", "version": "edited"},
    )
    assert pdf.status_code == 200
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content.startswith(b"%PDF")
    assert b"NotoSansDevanagari" in pdf.content
    assert b"NotoSans" in pdf.content


async def test_export_is_hidden_from_another_account(api: Api) -> None:
    owner = await _user(api, "owner-export@example.com")
    other = await _user(api, "other-export@example.com")
    created = await _create(api, owner)
    response = await api.client.get(
        f"/api/v1/sessions/{created['id']}/export",
        headers=_bearer(other),
        params={"format": "txt"},
    )
    assert response.status_code == 404
    assert response.json()["code"] == "NOT_FOUND"
