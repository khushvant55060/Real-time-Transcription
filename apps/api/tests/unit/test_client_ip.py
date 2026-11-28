"""The visitor address is the one the proxy actually saw."""

from starlette.requests import Request

from app.security.client_ip import client_ip


def _request(forwarded: str | None, host: str = "10.0.0.1") -> Request:
    headers = []
    if forwarded is not None:
        headers.append((b"x-forwarded-for", forwarded.encode()))
    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": "/",
        "raw_path": b"/",
        "query_string": b"",
        "headers": headers,
        "client": (host, 1234),
        "server": ("test", 80),
    }
    return Request(scope)


def test_rightmost_forwarded_address_is_the_visitor() -> None:
    request = _request("1.1.1.1, 203.0.113.8")
    assert client_ip(request) == "203.0.113.8"


def test_direct_connection_is_used_without_the_header() -> None:
    assert client_ip(_request(None, "127.0.0.1")) == "127.0.0.1"
