"""Runs the real brain-dump skill on messy inputs and grades the tasks it creates.

    python -m evals.brain_dump            # each input once
    python -m evals.brain_dump --runs 3   # three times, for a steadier result

Needs Claude Code, logged in. Every run uses that account's allowance or credit.
"""

import sqlite3
import sys
import tempfile
from contextlib import closing
from datetime import date
from pathlib import Path

from evals.cases import Case, build_cases
from evals.checks import Task, check
from evals.claude import ClaudeError, run_claude
from evals.judge import judge
from evals.runner import (
    SKILL_MODEL,
    Trial,
    check_ready,
    run_eval,
    skill_args,
    write_log,
)

SKILL = "todoist-skills:brain-dump"


def run_skill(case: Case, log: Path) -> tuple[list[Task], float]:
    """Run the skill on a new temporary database and return what it created."""
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "eval.db"
        events = run_claude(
            f"/{SKILL} {case.text}",
            model=SKILL_MODEL,
            args=skill_args(db_path, ["create_task"]),
        )
        write_log(log, events)
        check_ready(events, SKILL)

        with closing(sqlite3.connect(db_path)) as db:
            rows = db.execute("SELECT title, priority, due_date FROM tasks ORDER BY id")
            tasks: list[Task] = [
                {"title": title, "priority": priority, "due_date": due}
                for title, priority, due in rows
            ]
    return tasks, events[-1]["total_cost_usd"]


def run_trial(case: Case, today: date, log: Path) -> Trial:
    trial = Trial(notes=[case.text])
    try:
        tasks, trial.cost_usd = run_skill(case, log)
        trial.notes += [
            f"  {task['title']} | {task['priority']} | {task['due_date']}"
            for task in tasks
        ]
        if date.today() != today:
            raise ClaudeError(
                "midnight passed during the run, so dates can't be graded"
            )

        report = check(case, tasks)
        trial.problems = report.problems
        for expected, task in report.pairs:
            verdict = judge(expected.title, task["title"])
            trial.cost_usd += verdict.cost_usd
            if not verdict.same_task:
                trial.problems.append(f"{task['title']}: wrong title. {verdict.reason}")
    except ClaudeError as error:
        trial.error = str(error)
    return trial


def main(argv: list[str] | None = None) -> int:
    today = date.today()
    return run_eval(
        "evals.brain_dump",
        build_cases(today),
        lambda case, log: run_trial(case, today, log),
        argv,
    )


if __name__ == "__main__":
    sys.exit(main())
