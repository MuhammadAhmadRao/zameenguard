"""ZameenGuard FastAPI application entrypoint."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

try:
    from backend.schemas import ErrorDetail, ErrorResponse, HealthResponse
except ModuleNotFoundError:
    from schemas import ErrorDetail, ErrorResponse, HealthResponse

from .config import Settings, configure_logging, get_settings
from .deps import AppContainer, get_container
from .errors import ApiError
from .routes.cases import router as cases_router

logger = logging.getLogger(__name__)


def create_app(settings_override: Settings | None = None) -> FastAPI:
    """Create and configure the ZameenGuard FastAPI application."""
    settings = settings_override or get_settings()
    configure_logging(settings.log_level)

    application = FastAPI(
        title=settings.app_name,
        version="0.2.0",
        description="ZameenGuard property due-diligence API (not legal advice).",
    )

    if settings_override is not None:
        isolated_container = AppContainer(settings_override)
        application.dependency_overrides[get_settings] = lambda: settings_override
        application.dependency_overrides[get_container] = lambda: isolated_container

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_allowed_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @application.exception_handler(ApiError)
    async def _handle_api_error(_request: Request, exc: ApiError) -> JSONResponse:
        payload = ErrorResponse(
            error=ErrorDetail(code=exc.code, message=exc.message, details=exc.details)
        )
        return JSONResponse(status_code=exc.status_code, content=payload.model_dump())

    @application.exception_handler(RequestValidationError)
    async def _handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        payload = ErrorResponse(
            error=ErrorDetail(
                code="VALIDATION_ERROR",
                message="Request validation failed.",
                details={"errors": exc.errors()},
            )
        )
        return JSONResponse(status_code=422, content=payload.model_dump())

    @application.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        """Return service health status."""
        return HealthResponse(status="ok")

    application.include_router(cases_router)
    logger.info("Initialized %s app_env=%s mock_pipeline=%s", settings.app_name, settings.app_env, settings.mock_pipeline)
    return application


app = create_app()
