"""Unit tests for Phase 1 backend foundation (config, database engine, safety)."""

import json
import logging
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.database import session as db_session
from app.database.base import Base
from app.database.session import build_engine, check_database_connection


def test_settings_builds_encoded_mysql_uri() -> None:
    """Password special characters must be URL-encoded in generated MySQL URI."""
    cfg = Settings(
        _env_file=None,
        MYSQL_USER="pulse_user",
        MYSQL_PASSWORD="p@ss:word/123",
        MYSQL_HOST="127.0.0.1",
        MYSQL_PORT=3306,
        MYSQL_DATABASE="projectpulse_ai",
        DATABASE_URL=None,
    )
    assert (
        cfg.sqlalchemy_database_uri
        == "mysql+pymysql://pulse_user:p%40ss%3Aword%2F123@127.0.0.1:3306/projectpulse_ai?charset=utf8mb4"
    )


def test_settings_respects_explicit_database_url_override() -> None:
    """Explicit DATABASE_URL must override discrete MYSQL_* fields."""
    cfg = Settings(
        _env_file=None,
        DATABASE_URL="sqlite:///./override.db",
    )
    assert cfg.sqlalchemy_database_uri == "sqlite:///./override.db"


def test_cors_origins_parsing() -> None:
    """Comma-separated CORS origins should be parsed cleanly."""
    cfg = Settings(
        _env_file=None,
        CORS_ORIGINS="http://localhost:5173, https://app.example.com ",
    )
    assert cfg.cors_origins_list == ["http://localhost:5173", "https://app.example.com"]


def test_metadata_naming_convention_configured() -> None:
    """Declarative Base metadata must define deterministic constraint naming."""
    assert "fk" in Base.metadata.naming_convention
    assert "ix" in Base.metadata.naming_convention
    assert "uq" in Base.metadata.naming_convention


def test_database_connectivity_helper_succeeds_on_valid_engine() -> None:
    """check_database_connection should verify live SQL execution."""
    sqlite_engine = build_engine("sqlite:///:memory:")
    result = check_database_connection(sqlite_engine)
    assert result["connected"] is True
    assert result["dialect"] == "sqlite"
    assert result["error"] is None
    sqlite_engine.dispose()


def test_database_connectivity_helper_handles_unreachable_db_safely() -> None:
    """Connection failures must return structured errors without exposing passwords."""
    bad_engine = create_engine("mysql+pymysql://user:topsecret@127.0.0.1:1/nonexistent_db")
    result = check_database_connection(bad_engine)
    assert result["connected"] is False
    assert result["error"] is not None
    assert "topsecret" not in result["error"]
    bad_engine.dispose()


def test_get_db_yields_and_closes_session(monkeypatch) -> None:
    """get_db dependency should yield a SQLAlchemy Session and close it after use."""
    sqlite_engine = build_engine("sqlite:///:memory:")
    test_session_local = sessionmaker(autocommit=False, autoflush=False, bind=sqlite_engine, class_=Session)
    monkeypatch.setattr(db_session, "SessionLocal", test_session_local)

    gen = db_session.get_db()
    session = next(gen)
    assert isinstance(session, Session)
    assert session.bind is sqlite_engine
    gen.close()
    sqlite_engine.dispose()


def test_alembic_config_and_script_directory_valid() -> None:
    """Alembic ini and script directory should load cleanly."""
    root = Path(__file__).resolve().parents[2]
    cfg = Config(str(root / "backend" / "alembic.ini"))
    cfg.set_main_option("script_location", str(root / "backend" / "alembic"))
    script_dir = ScriptDirectory.from_config(cfg)
    heads = script_dir.get_heads()
    assert len(heads) == 1
    assert heads[0] == "883c11b0b651"


def test_settings_rejects_placeholder_secret_in_production() -> None:
    """Production/staging settings must reject placeholder or short SECRET_KEY."""
    import pytest

    with pytest.raises(ValueError, match="SECRET_KEY"):
        Settings(
            _env_file=None,
            APP_ENV="production",
            SECRET_KEY="dev-only-change-before-production-secret-key-2026",
        )


def test_settings_rejects_invalid_risk_thresholds() -> None:
    """Risk thresholds must stay strictly ordered inside [0, 100]."""
    import pytest

    with pytest.raises(ValueError, match="Risk thresholds"):
        Settings(
            _env_file=None,
            RISK_THRESHOLD_MEDIUM=70,
            RISK_THRESHOLD_HIGH=60,
            RISK_THRESHOLD_CRITICAL=80,
        )


def test_database_connectivity_helper_redacts_error_when_not_debug(monkeypatch) -> None:
    """Non-debug mode must redact internal SQL driver error details."""
    from app.database import session as db_sess

    monkeypatch.setattr(db_sess.settings, "APP_DEBUG", False)
    bad_engine = create_engine("mysql+pymysql://secret_user:topsecret@127.0.0.1:1/nonexistent_db")
    result = check_database_connection(bad_engine)
    assert result["connected"] is False
    assert result["error"] == "Database connection unavailable"
    bad_engine.dispose()


def test_get_db_rolls_back_and_closes_on_exception(monkeypatch) -> None:
    """get_db must rollback the session if an exception propagates."""
    import pytest

    sqlite_engine = build_engine("sqlite:///:memory:")
    test_session_local = sessionmaker(autocommit=False, autoflush=False, bind=sqlite_engine, class_=Session)
    monkeypatch.setattr(db_session, "SessionLocal", test_session_local)

    rollback_called = False
    gen = db_session.get_db()
    session = next(gen)
    original_rollback = session.rollback

    def spy_rollback() -> None:
        nonlocal rollback_called
        rollback_called = True
        original_rollback()

    monkeypatch.setattr(session, "rollback", spy_rollback)
    with pytest.raises(RuntimeError):
        gen.throw(RuntimeError("boom"))
    assert rollback_called is True
    sqlite_engine.dispose()


def test_get_mysql_connection_params_respects_database_url(monkeypatch) -> None:
    """get_mysql_connection_params must extract host/port/user/password/db from URI."""
    from app.database.session import get_mysql_connection_params

    params = get_mysql_connection_params(
        "mysql+pymysql://custom_user:custom%40pass@db.internal:3307/pulse_prod?charset=utf8mb4"
    )
    assert params["host"] == "db.internal"
    assert params["port"] == 3307
    assert params["user"] == "custom_user"
    assert params["password"] == "custom@pass"
    assert params["database"] == "pulse_prod"


def test_json_formatter_outputs_valid_json() -> None:
    """JsonFormatter should serialize log records as valid single-line JSON."""
    formatter = JsonFormatter()
    record = logging.LogRecord(
        name="projectpulse.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello %s",
        args=("world",),
        exc_info=None,
    )
    parsed = json.loads(formatter.format(record))
    assert parsed["level"] == "INFO"
    assert parsed["logger"] == "projectpulse.test"
    assert parsed["message"] == "hello world"
    assert "timestamp" in parsed
