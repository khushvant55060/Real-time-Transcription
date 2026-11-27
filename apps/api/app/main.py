"""VaaniFlow API process."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import router
from app.api.deps import request_id
from app.api.gateway import router as gateway_router
from app.config import get_settings
from app.db import SessionLocal
from app.errors import AppError, RateLimitedError

logger = logging.getLogger("vaaniflow")
settings = get_settings()
app = FastAPI(title="VaaniFlow API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["X-Request-ID", "Retry-After", "Content-Disposition"],
)
app.state.session_factory = SessionLocal
app.include_router(router)
app.include_router(gateway_router)


@app.middleware("http")
async def add_request_id(request: Request, call_next: Any) -> Any:
    identifier = request_id(request.headers.get("x-request-id"))
    response = await call_next(request)
    response.headers["X-Request-ID"] = identifier
    return response


def _problem(
    status_code: int, code: str, detail: str, errors: list[dict[str, str]] | None = None
) -> JSONResponse:
    body: dict[str, object] = {
        "type": "about:blank",
        "title": code,
        "status": status_code,
        "detail": detail,
        "code": code,
    }
    if errors:
        body["errors"] = errors
    return JSONResponse(status_code=status_code, content=body)


@app.exception_handler(AppError)
async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
    response = _problem(exc.status_code, exc.code, exc.message)
    if isinstance(exc, RateLimitedError):
        response.headers["Retry-After"] = str(exc.retry_after)
    return response


@app.exception_handler(RequestValidationError)
async def handle_validation(_request: Request, exc: RequestValidationError) -> JSONResponse:
    errors: list[dict[str, str]] = []
    for error in exc.errors():
        loc = ".".join(str(part) for part in error.get("loc", []) if part != "body")
        errors.append({"field": loc, "message": str(error.get("msg", "Invalid value"))})
    return _problem(422, "VALIDATION_ERROR", "Check the fields and try again.", errors)


@app.exception_handler(Exception)
async def handle_unexpected(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("request failed on %s", request.url.path)
    response = _problem(500, "INTERNAL", "Something went wrong. Try again.")
    # This handler runs outside the CORS middleware, so the browser would
    # otherwise hide the failure and the page would call it a network error.
    origin = request.headers.get("origin")
    if origin and origin in settings.cors_origin_list:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers["Vary"] = "Origin"
    detail = "".join(ch if 32 <= ord(ch) < 127 else " " for ch in str(exc))
    response.headers["X-Error-Type"] = type(exc).__name__
    response.headers["X-Error-Detail"] = " ".join(detail.split())[:200]
    return response
