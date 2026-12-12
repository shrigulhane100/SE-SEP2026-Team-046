from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import get_session
from app.main import create_app


@pytest.fixture
def client_and_session():
    app = create_app(
        Settings(
            database_url="postgresql+psycopg://localhost/rockstarz_test",
            cors_origins=["http://localhost:5173"],
            jwt_secret="local-test-key-for-health-tests-only",
        )
    )
    session = Mock(spec=Session)
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client, session


def test_health_checks_the_database(client_and_session):
    client, session = client_and_session

    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "reachable"}
    session.execute.assert_called_once()
    assert str(session.execute.call_args.args[0]) == "SELECT 1"


def test_health_reports_a_database_failure_without_connection_details(
    client_and_session,
):
    client, session = client_and_session
    session.execute.side_effect = OperationalError(
        "SELECT 1", {}, RuntimeError("private connection details")
    )

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}


def test_cors_allows_the_configured_frontend_origin(client_and_session):
    client, _ = client_and_session

    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "Authorization",
        },
    )

    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:5173"


def test_create_db_engine_uses_fallback_when_primary_unreachable(monkeypatch):
    from sqlalchemy.engine import Engine
    from app.config import DatabaseSettings
    from app import db as db_mod

    primary_engine = Mock(spec=Engine)
    primary_engine.connect.side_effect = OperationalError("SELECT 1", {}, RuntimeError("timeout"))
    fallback_engine = Mock(spec=Engine)

    created_urls = []

    def fake_build(url: str, *_args, **_kwargs):
        created_urls.append(url)
        return primary_engine if "rds.example.com" in url else fallback_engine

    monkeypatch.setattr(db_mod, "_build_engine", fake_build)

    settings = DatabaseSettings(
        database_url="postgresql+psycopg://u:p@rds.example.com:5432/postgres?sslmode=require",
        fallback_database_url="postgresql+psycopg://u:p@127.0.0.1:5432/rockstarz_dev",
    )
    chosen = db_mod.create_db_engine(settings)

    assert chosen is fallback_engine
    primary_engine.dispose.assert_called_once()
    assert len(created_urls) == 2


def test_create_db_engine_keeps_primary_when_reachable(monkeypatch):
    from unittest.mock import MagicMock
    from sqlalchemy.engine import Engine
    from app.config import DatabaseSettings
    from app import db as db_mod

    primary_engine = MagicMock(spec=Engine)
    conn = primary_engine.connect.return_value.__enter__.return_value
    conn.execute.return_value = None

    monkeypatch.setattr(db_mod, "_build_engine", lambda *_args, **_kwargs: primary_engine)

    settings = DatabaseSettings(
        database_url="postgresql+psycopg://u:p@rds.example.com:5432/postgres?sslmode=require",
        fallback_database_url="postgresql+psycopg://u:p@127.0.0.1:5432/rockstarz_dev",
    )
    chosen = db_mod.create_db_engine(settings)

    assert chosen is primary_engine
    conn.execute.assert_called_once()
