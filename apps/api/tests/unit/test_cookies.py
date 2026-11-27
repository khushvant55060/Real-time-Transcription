"""Cross-site refresh cookies stay valid on the Python Render runs."""

from types import SimpleNamespace

from fastapi import Response

from app.api.cookies import clear_refresh_cookie, set_refresh_cookie


def test_secure_cookie_includes_partitioned() -> None:
    response = Response()
    settings = SimpleNamespace(cookie_secure=True, refresh_token_days=14)
    set_refresh_cookie(response, "raw-token", settings)  # type: ignore[arg-type]
    cookie = response.headers["set-cookie"].lower()
    assert "partitioned" in cookie
    assert "samesite=none" in cookie
    assert "secure" in cookie


def test_clearing_a_secure_cookie_includes_partitioned() -> None:
    response = Response()
    settings = SimpleNamespace(cookie_secure=True, refresh_token_days=14)
    clear_refresh_cookie(response, settings)  # type: ignore[arg-type]
    cookie = response.headers["set-cookie"].lower()
    assert "partitioned" in cookie
    assert "max-age=0" in cookie
