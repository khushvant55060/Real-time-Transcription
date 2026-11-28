"""Visitor address as seen by the hosting proxy."""

from dataclasses import dataclass

from fastapi import Request


@dataclass(frozen=True)
class ClientInfo:
    ip: str
    user_agent: str | None


def client_ip(request: Request) -> str:
    """Return the visitor address.

    Render appends the address that connected to it. The rightmost value is
    that address. A value invented by the browser sits further left.
    """
    forwarded = request.headers.get("x-forwarded-for", "")
    parts = [part.strip() for part in forwarded.split(",") if part.strip()]
    if parts:
        return parts[-1][:80]
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


def client_info(request: Request) -> ClientInfo:
    raw = request.headers.get("user-agent")
    agent = None
    if raw:
        cleaned = raw.replace("\r", " ").replace("\n", " ").strip()
        agent = cleaned[:200] or None
    return ClientInfo(ip=client_ip(request), user_agent=agent)
