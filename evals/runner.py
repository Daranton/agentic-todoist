"""What the evals share: starting Claude with the skills, and counting results."""

import argparse
import json
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

from evals.claude import ClaudeError

# Pinned, so a new default model can't change the score unnoticed.
SKILL_MODEL = "claude-sonnet-5-6"

REPO = Path(__file__).resolve().parents[1]
PLUGIN = REPO / ".claude/marketplace/plugins/todoist-skills"
RESULTS = REPO / "evals/results"

Events = list[dict[str, Any]]


@dataclass
class Trial:
    # What happened, for the person reading the report.
    notes: list[str] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)
    # Set when the trial couldn't be graded. That is neither a pass nor a fail.
    error: str | None = None
    cost_usd: float = 0.0


class Named(Protocol):
    @property
    def name(self) -> str: ...


def skill_args(db_path: Path, tools: Sequence[str]) -> list[str]:
    """Arguments that give Claude the skills and an MCP server on this database."""
    server = {
        "command": sys.executable,
        "args": ["-m", "app.mcp_server"],
        "env": {"DATABASE_URL": f"sqlite:///{db_path}", "PYTHONPATH": str(REPO)},
    }
    return [
        *("--plugin-dir", str(PLUGIN)),
        *("--mcp-config", json.dumps({"mcpServers": {"todoist": server}})),
        *("--allowedTools", ",".join(f"mcp__todoist__{tool}" for tool in tools)),
    ]


def check_ready(events: Events, skill: str) -> None:
    """Without this, a broken setup would look like a skill that did nothing."""
    start = next(e for e in events if e.get("subtype") == "init")
    if skill not in start["slash_commands"]:
        raise ClaudeError(f"the skill {skill} was not loaded")
    if [s["status"] for s in start["mcp_servers"]] != ["connected"]:
        raise ClaudeError(f"MCP server not connected: {start['mcp_servers']}")


def write_log(log: Path, events: Events) -> None:
    with log.open("a") as file:
        file.writelines(json.dumps(event) + "\n" for event in events)


def _print_trial(name: str, trial: Trial) -> None:
    status = "ERROR" if trial.error else "FAIL" if trial.problems else "PASS"
    print(f"{status:5} {name}")
    for note in trial.notes:
        print(f"        {note}")
    for problem in trial.problems:
        print(f"      - {problem}")
    if trial.error:
        print(f"      ! {trial.error}")


def run_eval[C: Named](
    module: str,
    cases: Sequence[C],
    run_trial: Callable[[C, Path], Trial],
    argv: list[str] | None,
) -> int:
    """Run every case, print the report and return the exit code."""
    parser = argparse.ArgumentParser(prog=f"python -m {module}")
    parser.add_argument("--runs", type=int, default=1, help="runs per case")
    runs = parser.parse_args(argv).runs
    if runs < 1:
        parser.error("--runs must be at least 1")

    stamp = datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    results = RESULTS / f"{module.rpartition('.')[2]}_{stamp}"
    results.mkdir(parents=True)
    jobs = [
        (case, results / f"{case.name}-{run}.jsonl")
        for case in cases
        for run in range(1, runs + 1)
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        trials = list(pool.map(lambda job: run_trial(*job), jobs))

    for (case, _), trial in zip(jobs, trials, strict=True):
        _print_trial(case.name, trial)
    graded = [trial for trial in trials if not trial.error]
    passed = sum(not trial.problems for trial in graded)
    errors = len(trials) - len(graded)
    print(f"\n{passed}/{len(graded)} passed, {errors} could not be graded")
    print(f"list price: ${sum(trial.cost_usd for trial in trials):.2f}")
    print(f"transcripts: {results}")
    if errors:
        return 2
    return 0 if passed == len(graded) else 1
