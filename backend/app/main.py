"""FastAPI application factory for ProjectPulse AI."""

from contextlib import asynccontextmanager
import logging
import time
import uuid

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError

from app.api.v1.router import api_router
from app.core.config import settings
from app.core.logging import configure_logging
from app.database.session import SessionLocal
from app.schemas.health import ErrorResponse, RootResponse
from app.services.rbac_service import seed_rbac_defaults

configure_logging(settings.LOG_LEVEL)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def _lifespan(_application: FastAPI):
    """Ensure canonical RBAC roles and permissions exist when the database is reachable."""
    db = SessionLocal()
    try:
        seed_rbac_defaults(db)
    except SQLAlchemyError as exc:
        logger.warning("Skipping startup RBAC seed (database unavailable or unmigrated): %s", exc)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    """Create and configure the FastAPI application instance."""
    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.APP_DEBUG,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url=f"{settings.API_V1_PREFIX}/openapi.json",
        lifespan=_lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "X-Request-ID"],
    )

    @application.middleware("http")
    async def request_context_and_security_headers(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex
        request.state.request_id = request_id
        started = time.perf_counter()
        response = await call_next(request)
        duration_ms = round((time.perf_counter() - started) * 1000.0, 2)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        logger.info(
            "http_request method=%s path=%s status=%s duration_ms=%s request_id=%s",
            request.method,
            request.url.path,
            response.status_code,
            duration_ms,
            request_id,
        )
        return response

    @application.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        request_id = getattr(request.state, "request_id", None)
        logger.exception("Unhandled error for request_id=%s: %s", request_id, type(exc).__name__)
        payload = ErrorResponse(detail="Internal server error", request_id=request_id)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content=payload.model_dump(),
        )

    application.include_router(api_router, prefix=settings.API_V1_PREFIX)

    @application.get("/", response_model=RootResponse, tags=["root"])
    def root() -> RootResponse:
        return RootResponse(
            service=settings.APP_NAME,
            version=settings.APP_VERSION,
            docs="/docs",
            health=f"{settings.API_V1_PREFIX}/health",
        )

    logger.info("Initialized %s (%s)", settings.APP_NAME, settings.APP_ENV)
    return application


app = create_app()
