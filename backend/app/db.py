import logging
from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import DatabaseSettings

logger = logging.getLogger(__name__)


def _build_engine(url: str, connect_timeout: int = 10) -> Engine:
    return create_engine(
        url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": connect_timeout},
    )


def create_db_engine(settings: DatabaseSettings) -> Engine:
    """Create the primary database engine, falling back locally if AWS RDS is unreachable."""
    timeout = getattr(settings, "db_connect_timeout", 10)
    primary = _build_engine(settings.database_url.get_secret_value(), timeout)
    if settings.fallback_database_url is None:
        return primary

    try:
        with primary.connect() as conn:
            conn.execute(text("SELECT 1"))
        logger.info("Connected to primary database.")
        return primary
    except SQLAlchemyError as exc:
        logger.warning(
            "Primary database unreachable (%s); falling back to FALLBACK_DATABASE_URL.",
            type(exc).__name__,
        )
        primary.dispose()
        return _build_engine(settings.fallback_database_url.get_secret_value(), timeout)


def get_session(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as session:
        yield session
