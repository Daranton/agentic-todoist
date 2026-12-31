import os
import sqlite3
import subprocess
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def _migrate(monkeypatch, db_path, action, revision):
    # alembic/env.py reads DATABASE_URL and otherwise falls back to the real
    # ./todo.db, so always point it at the test database first.
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    action(Config(str(ALEMBIC_INI)), revision)


def _columns(db_path):
    with sqlite3.connect(db_path) as db:
        return [row[1] for row in db.execute("PRAGMA table_info(tasks)")]


def test_upgrade_empty_database(monkeypatch, tmp_path):
    db_path = tmp_path / "empty.db"
    _migrate(monkeypatch, db_path, command.upgrade, "head")

    assert "priority" in _columns(db_path)
    assert "due_date" in _columns(db_path)


def test_upgrade_keeps_existing_tasks(monkeypatch, tmp_path):
    db_path = tmp_path / "old.db"
    _migrate(monkeypatch, db_path, command.upgrade, "0001_initial_schema")
    with sqlite3.connect(db_path) as db:
        db.executemany(
            "INSERT INTO tasks (title, description, completed) VALUES (?, ?, ?)",
            [("Old task", "details", 0), ("Done task", None, 1)],
        )

    _migrate(monkeypatch, db_path, command.upgrade, "head")

    with sqlite3.connect(db_path) as db:
        rows = db.execute(
            "SELECT title, description, completed, priority FROM tasks ORDER BY id"
        ).fetchall()
    assert rows == [("Old task", "details", 0, None), ("Done task", None, 1, None)]


def test_downgrade_removes_priority_and_keeps_tasks(monkeypatch, tmp_path):
    db_path = tmp_path / "down.db"
    _migrate(monkeypatch, db_path, command.upgrade, "head")
    with sqlite3.connect(db_path) as db:
        db.execute("INSERT INTO tasks (title, priority) VALUES ('Keep me', 'high')")

    _migrate(monkeypatch, db_path, command.downgrade, "0001_initial_schema")

    assert "priority" not in _columns(db_path)
    with sqlite3.connect(db_path) as db:
        assert db.execute("SELECT title FROM tasks").fetchall() == [("Keep me",)]


def test_models_match_migrations(tmp_path):
    # Runs "alembic check" in a fresh process. In this one, conftest has already
    # imported app.models, so a missing "import app.models" in alembic/env.py
    # would go unnoticed. It also fails if a model changes without a migration.
    env = dict(os.environ, DATABASE_URL=f"sqlite:///{tmp_path}/check.db")
    for args in (["upgrade", "head"], ["check"]):
        result = subprocess.run(
            [sys.executable, "-m", "alembic", "-c", str(ALEMBIC_INI), *args],
            env=env,
            capture_output=True,
            text=True,
        )
        assert result.returncode == 0, result.stderr
