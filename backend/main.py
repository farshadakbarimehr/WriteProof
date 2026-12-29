from __future__ import annotations

import logging
import hmac
import os
import sys
from contextlib import asynccontextmanager
from pathlib import Path
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from starlette.middleware.base import BaseHTTPMiddleware

from backend.api.routes import router
from backend.config import Settings, get_settings
from backend.db.session import configure_database
from backend.schemas.models import ErrorResponse
from backend.services.analyzer import LLMResponseError
from backend.services.llm_client import LLMProviderError, LLMRateLimitError


API_VERSION = "1.0.0"
BUNDLE_ROOT = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
PROJECT_ROOT = BUNDLE_ROOT
FRONTEND_ROOT = PROJECT_ROOT / "frontend"
logger = logging.getLogger(__name__)


def normalize_correlation_id(value: str | None) -> UUID:
    if value:
        try:
            return UUID(value)
        except ValueError:
            logger.warning("Invalid X-Correlation-Id received; generating a new one")
    return uuid4()


class SecurityContextMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        request.state.correlation_id = normalize_correlation_id(
            request.headers.get("X-Correlation-Id")
        )
        response = await call_next(request)
        response.headers["API-Version"] = API_VERSION
        response.headers["X-Correlation-Id"] = str(request.state.correlation_id)
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        return response


def error_response(
    request: Request,
    status_code: int,
    error_code: str,
    message: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    correlation_id = getattr(request.state, "correlation_id", uuid4())
    payload = ErrorResponse(
        error_code=error_code,
        message=message,
        correlation_id=correlation_id,
    )
    return JSONResponse(
        status_code=status_code,
        content=payload.model_dump(mode="json"),
        headers=headers,
    )


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(HTTPException)
    async def http_exception_handler(request: Request, exc: HTTPException):
        detail = exc.detail if isinstance(exc.detail, dict) else {}
        return error_response(
            request,
            exc.status_code,
            str(detail.get("error_code", "http_error")),
            str(detail.get("message", "The request could not be completed")),
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(
        request: Request,
        exc: RequestValidationError,
    ):
        logger.info(
            "Request validation failed correlation_id=%s errors=%d",
            request.state.correlation_id,
            len(exc.errors()),
        )
        return error_response(
            request,
            422,
            "validation_error",
            "The request body or parameters are invalid",
        )

    @app.exception_handler(LLMRateLimitError)
    async def rate_limit_exception_handler(
        request: Request,
        exc: LLMRateLimitError,
    ):
        return error_response(
            request,
            429,
            "rate_limit_exceeded",
            "The correction rate limit has been reached",
            headers={"Retry-After": str(exc.retry_after)},
        )

    @app.exception_handler(LLMProviderError)
    @app.exception_handler(LLMResponseError)
    async def llm_exception_handler(request: Request, exc: Exception):
        logger.error(
            "Correction unavailable correlation_id=%s",
            request.state.correlation_id,
            exc_info=exc,
        )
        return error_response(
            request,
            503,
            "correction_unavailable",
            "The correction service is temporarily unavailable",
        )

    @app.exception_handler(Exception)
    async def unexpected_exception_handler(request: Request, exc: Exception):
        logger.exception(
            "Unhandled application error correlation_id=%s",
            request.state.correlation_id,
        )
        return error_response(
            request,
            500,
            "internal_error",
            "The request could not be completed",
        )


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or get_settings()

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        configure_database(resolved_settings)
        yield

    app = FastAPI(
        title="WriteProof",
        version=API_VERSION,
        description="Writing correction and feedback for language learners.",
        openapi_version="3.1.0",
        lifespan=lifespan,
    )
    if resolved_settings.env == "dev":
        app.add_middleware(
            CORSMiddleware,
            allow_origins=["http://localhost:3000"],
            allow_credentials=False,
            allow_methods=["GET", "POST"],
            allow_headers=["Content-Type", "X-API-Key", "X-Correlation-Id"],
        )
    app.add_middleware(SecurityContextMiddleware)
    register_exception_handlers(app)
    app.mount("/static", StaticFiles(directory=FRONTEND_ROOT), name="static")
    app.include_router(router)

    @app.get("/", include_in_schema=False)
    async def frontend_index(request: Request):
        supplied_token = request.query_params.get("desktop_token")
        desktop_token = os.environ.get("WFA_DESKTOP_TOKEN")
        if (
            supplied_token
            and desktop_token
            and hmac.compare_digest(supplied_token, desktop_token)
        ):
            response = RedirectResponse("/", status_code=303)
            response.set_cookie(
                "wfa_desktop_session",
                desktop_token,
                httponly=True,
                samesite="strict",
            )
            return response
        return FileResponse(FRONTEND_ROOT / "index.html")

    @app.get("/settings", include_in_schema=False)
    async def settings_page():
        return FileResponse(FRONTEND_ROOT / "settings.html")

    @app.get("/archive", include_in_schema=False)
    async def archive_page():
        return FileResponse(FRONTEND_ROOT / "archive.html")

    @app.get("/app.js", include_in_schema=False)
    async def legacy_frontend_script():
        return FileResponse(FRONTEND_ROOT / "app.js", media_type="application/javascript")

    return app


app = create_app()
