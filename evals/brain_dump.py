"""Runs the real brain-dump skill on messy inputs and grades the tasks it creates.

    python -m evals.brain_dump            # each input once
    python -m evals.brain_dump --runs 3   # three times, for a steadier result

Needs Claude Code, logged in. Every run uses that account's allowance or credit.
"""

import argparse
import json
import sqlite3
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path

from evals.cases import Case, build_cases
from evals.checks import Task, check
from evals.claude import ClaudeError, run_claude
from evals.judge import judge

# Pinned, so a new default model can't change the score unnoticed.
SKILL_MODEL = "claude-sonnet-5-6"
SKILL = "todoist-skills:brain-dump"

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / ".claude/marketplace/plugins/todoist-skills"
RESULTS = REPO / "evals/results"


@dataclass
class Trial:
    case: Case
    tasks: list[Task] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    # Set when the trial couldn't be graded. That is neither a pass nor a fail.
    error: str | None = None
    cost_usd: float = 0.0


def run_skill(case: Case, log: Path) -> tuple[list[Task], float]:
    """Run the skill on a new temporary database and return what it created."""
    with tempfile.TemporaryDirectory() as tmp:
        db_path = Path(tmp) / "eval.db"
        server = {
            "command": sys.executable,
            "args": ["-m", "app.mcp_server"],
            "env": {
                "DATABASE_URL": f"sqlite:///{db_path}",
                "PYTHONPATH": str(REPO),
            },
        }
        events = run_claude(
            f"/{SKILL} {case.text}",
            model=SKILL_MODEL,
            args=[
                *("--plugin-dir", str(PLUGIN)),
                *("--mcp-config", json.dumps({"mcpServers": {"todoist": server}})),
                *("--allowedTools", "mcp__todoist__create_task"),
            ],
        )
        log.write_text("".join(json.dumps(event) + "\n" for event in events))

        # Without these, a broken setup would look like a skill that did nothing.
        start = next(e for e in events if e.get("subtype") == "init")
        if SKILL not in start["slash_commands"]:
            raise ClaudeError("the brain-dump skill was not loaded")
        if [s["status"] for s in start["mcp_servers"]] != ["connected"]:
            raise ClaudeError(f"MCP server not connected: {start['mcp_servers']}")

        with closing(sqlite3.connect(db_path)) as db:
            rows = db.execute("SELECT title, priority, due_date FROM tasks ORDER BY id")
            tasks: list[Task] = [
                {"title": title, "priority": priority, "due_date": due}
                for title, priority, due in rows
            ]
    return tasks, events[-1]["total_cost_usd"]


def run_trial(case: Case, today: date, log: Path) -> Trial:
    trial = Trial(case)
    try:
        trial.tasks, trial.cost_usd = run_skill(case, log)
        if date.today() != today:
            raise ClaudeError(
                "midnight passed during the run, so dates can't be graded"
            )

        report = check(case, trial.tasks)
        trial.problems = report.problems
        for expected, task in report.pairs:
            verdict = judge(expected.title, task["title"])
            trial.cost_usd += verdict.cost_usd
            if not verdict.same_task:
                trial.problems.append(f"{task['title']}: wrong title. {verdict.reason}")
    except ClaudeError as error:
        trial.error = str(error)
    return trial


def print_trial(trial: Trial) -> None:
    status = "ERROR" if trial.error else "FAIL" if trial.problems else "PASS"
    print(f"{status:5} {trial.case.name}: {trial.case.text}")
    for task in trial.tasks:
        print(f"        {task['title']} | {task['priority']} | {task['due_date']}")
    for problem in trial.problems:
        print(f"      - {problem}")
    if trial.error:
        print(f"      ! {trial.error}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m evals.brain_dump")
    parser.add_argument("--runs", type=int, default=1, help="runs per input")
    runs = parser.parse_args(argv).runs
    if runs < 1:
        parser.error("--runs must be at least 1")

    today = date.today()
    results = RESULTS / datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    results.mkdir(parents=True)
    jobs = [
        (case, today, results / f"{case.name}-{run}.jsonl")
        for case in build_cases(today)
        for run in range(1, runs + 1)
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        trials = list(pool.map(lambda job: run_trial(*job), jobs))

    for trial in trials:
        print_trial(trial)
    graded = [trial for trial in trials if not trial.error]
    passed = sum(not trial.problems for trial in graded)
    errors = len(trials) - len(graded)
    print(f"\n{passed}/{len(graded)} passed, {errors} could not be graded")
    print(f"list price: ${sum(trial.cost_usd for trial in trials):.2f}")
    print(f"transcripts: {results}")
    if errors:
        return 2
    return 0 if passed == len(graded) else 1


if __name__ == "__main__":
    sys.exit(main())
