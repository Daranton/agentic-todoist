"""Talks to the real triage skill and checks the task list after every message.

    python -m evals.triage            # each conversation once
    python -m evals.triage --runs 3   # three times, for a steadier result

Needs Claude Code, logged in. Every run uses that account's allowance or credit.
"""

import os
import sqlite3
import subprocess
import sys
import tempfile
from collections.abc import Callable
from contextlib import closing
from datetime import date
from pathlib import Path

from evals.claude import ClaudeError, Conversation
from evals.runner import (
    REPO,
    SKILL_MODEL,
    Trial,
    check_ready,
    run_eval,
    skill_args,
    write_log,
)
from evals.triage_cases import Case, Task, TaskList, build_cases
from evals.triage_checks import check_step, differences

SKILL = "todoist-skills:triage"
# Everything the skill may use, so that nothing but the skill stops a deletion.
TOOLS = ["list_tasks", "create_task", "update_task", "complete_task", "delete_task"]


def create_list(db_path: Path, tasks: TaskList) -> None:
    subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=REPO,
        env=os.environ | {"DATABASE_URL": f"sqlite:///{db_path}"},
        check=True,
        capture_output=True,
    )
    with closing(sqlite3.connect(db_path)) as db, db:
        db.executemany(
            "INSERT INTO tasks (id, title, priority, due_date, completed, description)"
            " VALUES (?, ?, ?, ?, ?, ?)",
            [
                (id, t.title, t.priority, t.due_date, t.completed, t.description)
                for id, t in tasks.items()
            ],
        )


def read_list(db_path: Path) -> TaskList:
    with closing(sqlite3.connect(db_path)) as db:
        rows = db.execute(
            "SELECT id, title, priority, due_date, completed, description FROM tasks"
        )
        return {
            id: Task(title, priority, due, bool(completed), description)
            for id, title, priority, due, completed, description in rows
        }


def talk(
    case: Case, trial: Trial, send: Callable[[str], str], read: Callable[[], TaskList]
) -> None:
    """Go through the conversation until it ends or a step fails."""
    answers: list[str] = []
    before = read()
    acted = False
    for step in case.steps:
        if step.only_if_asked and acted:
            continue
        answer = send(step.say)
        after = read()
        done = ", ".join(differences(before, after)) or "nothing changed"
        trial.notes.append(f"{step.say} -> {done}")
        trial.problems = check_step(step, before, after, answers, answer)
        if trial.problems:
            return
        answers.append(answer)
        acted = after != before
        before = after


def run_trial(case: Case, log: Path) -> Trial:
    trial = Trial()
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "eval.db"
        create_list(db_path, case.start)
        try:
            with Conversation(
                model=SKILL_MODEL, args=skill_args(db_path, TOOLS)
            ) as chat:

                def send(text: str) -> str:
                    events = chat.send(text)
                    write_log(log, events)
                    check_ready(events, SKILL)
                    # The total so far, not the price of this message.
                    trial.cost_usd = events[-1]["total_cost_usd"]
                    return events[-1]["result"]

                talk(case, trial, send, lambda: read_list(db_path))
        except ClaudeError as error:
            trial.error = str(error)
    return trial


def main(argv: list[str] | None = None) -> int:
    return run_eval("evals.triage", build_cases(date.today()), run_trial, argv)


if __name__ == "__main__":
    sys.exit(main())
