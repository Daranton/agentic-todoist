import os
import tempfile
from pathlib import Path

# app.database creates its engine on import, from DATABASE_URL, and falls back
# to the real ./todo.db. Point it at a throwaway file before anything imports
# the app, so no test can reach the real database by accident.
os.environ["DATABASE_URL"] = f"sqlite:///{tempfile.mkdtemp()}/unused.db"

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import app, get_db

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


@pytest.fixture
def client(tmp_path, monkeypatch):
    """An API client backed by a fresh, migrated database for each test."""
    url = f"sqlite:///{tmp_path}/test.db"
    # alembic/env.py reads DATABASE_URL to decide which database to migrate.
    monkeypatch.setenv("DATABASE_URL", url)
    command.upgrade(Config(str(ALEMBIC_INI)), "head")

    engine = create_engine(url, connect_args={"check_same_thread": False})
    TestSession = sessionmaker(bind=engine, autoflush=False)

    def get_test_db():
        db = TestSession()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = get_test_db
    # Not used as a context manager, so the app's startup migration doesn't
    # run: the database above is already migrated.
    yield TestClient(app)
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def cli_client(client, monkeypatch):
    """Send the CLI's HTTP requests to the in-process app instead of a server."""
    monkeypatch.setattr("cli.todo.requests", client)
    return client
