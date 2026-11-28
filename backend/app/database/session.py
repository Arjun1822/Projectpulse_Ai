"""Database session factory and connectivity checks."""

from collections.abc import Generator
import logging
from typing import Any

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

logger = logging.getLogger(__name__)


def get_mysql_connection_params(database_url: str | None = None) -> dict[str, Any]:
    """Extract normalized MySQL connection parameters from configured SQLAlchemy URI."""
    url = make_url(database_url or settings.sqlalchemy_database_uri)
    return {
        "host": url.host or settings.MYSQL_HOST,
        "port": int(url.port or settings.MYSQL_PORT),
        "user": url.username or settings.MYSQL_USER,
        "password": url.password if url.password is not None else settings.MYSQL_PASSWORD,
        "database": url.database or settings.MYSQL_DATABASE,
    }


def build_engine(database_url: str | None = None) -> Engine:
    """Create a configured SQLAlchemy Engine for MySQL 8.0 (or test URL)."""
    target_url = database_url or settings.sqlalchemy_database_uri
    engine_kwargs: dict[str, Any] = {
        "pool_pre_ping": True,
        "future": True,
    }
    if not target_url.startswith("sqlite"):
        engine_kwargs.update(
            {
                "pool_recycle": 1800,
                "pool_size": 10,
                "max_overflow": 20,
            }
        )
    return create_engine(target_url, **engine_kwargs)


engine = build_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine, class_=Session)


def get_db() -> Generator[Session, None, None]:
    """Yield a scoped database session per API request with explicit rollback on error."""
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_connection(
    target_engine: Engine | None = None,
    *,
    include_error_details: bool | None = None,
) -> dict[str, Any]:
    """Verify database connectivity and inspect version/dialect safely."""
    active_engine = target_engine or engine
    expose_details = settings.APP_DEBUG if include_error_details is None else include_error_details
    try:
        with active_engine.connect() as conn:
            if active_engine.dialect.name == "sqlite":
                row = conn.execute(text("SELECT sqlite_version()")).fetchone()
                version = row[0] if row else "unknown"
                database_name = "sqlite"
            else:
                row = conn.execute(text("SELECT VERSION(), DATABASE()")).fetchone()
                version = row[0] if row else "unknown"
                database_name = row[1] if row and len(row) > 1 else settings.MYSQL_DATABASE
        return {
            "connected": True,
            "dialect": active_engine.dialect.name,
            "server_version": version,
            "database": database_name,
            "error": None,
        }
    except SQLAlchemyError as exc:
        logger.warning("Database connectivity check failed: %s", type(exc).__name__)
        driver_error = getattr(exc, "orig", None) or exc.__cause__ or exc
        error_message = (
            f"{type(exc).__name__}: {str(driver_error)}"
            if expose_details
            else "Database connection unavailable"
        )
        return {
            "connected": False,
            "dialect": active_engine.dialect.name,
            "server_version": None,
            "database": active_engine.url.database or settings.MYSQL_DATABASE,
            "error": error_message,
        }
