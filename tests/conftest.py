import os
import sys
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


@pytest.fixture(autouse=True)
def no_real_claude(monkeypatch, tmp_path_factory):
    """A test that forgets its fake must not spend the account's allowance."""
    folder = tmp_path_factory.mktemp("no-claude")
    (folder / "claude").write_text("#!/bin/sh\necho 'tests must not call claude' >&2\n")
    (folder / "claude").chmod(0o755)
    monkeypatch.setenv("PATH", f"{folder}{os.pathsep}{os.environ['PATH']}")


@pytest.fixture
def fake_claude(monkeypatch, tmp_path):
    """Put a claude command on PATH that runs the given Python code."""

    def install(code):
        script = tmp_path / "claude"
        script.write_text(
            f"#!{sys.executable}\n"
            "import json, sys, time\n"
            "def answer(text, subtype='success', model='test-model'):\n"
            "    print(json.dumps({'type': 'result', 'subtype': subtype,\n"
            "        'is_error': subtype != 'success', 'result': text,\n"
            "        'modelUsage': {model: {}}}), flush=True)\n" + code
        )
        script.chmod(0o755)
        monkeypatch.setenv("PATH", str(tmp_path))

    return install
