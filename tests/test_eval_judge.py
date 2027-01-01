"""A failed Claude call must raise, never turn into a verdict. No model is called."""

import json
import subprocess

import pytest

from evals.claude import ClaudeError
from evals.judge import JUDGE_MODEL, judge

GOOD = {
    "type": "result",
    "subtype": "success",
    "is_error": False,
    "modelUsage": {JUDGE_MODEL: {}},
    "total_cost_usd": 0.01,
    "structured_output": {"same_task": True, "reason": "Same call."},
}


@pytest.fixture
def claude_prints(monkeypatch):
    def set_output(stdout):
        def fake_run(command, **kwargs):
            return subprocess.CompletedProcess(command, 0, stdout, "")

        monkeypatch.setattr("evals.claude.subprocess.run", fake_run)

    return set_output


def test_verdict_is_read_from_the_result(claude_prints):
    claude_prints(json.dumps(GOOD))
    verdict = judge("Call mom", "Phone mom")
    assert verdict.same_task is True
    assert verdict.reason == "Same call."


@pytest.mark.parametrize(
    "stdout",
    [
        "",
        "Not logged in",
        json.dumps({"type": "system"}),
        json.dumps(GOOD | {"is_error": True, "result": "usage limit reached"}),
        json.dumps(GOOD | {"subtype": "error_max_turns"}),
        json.dumps(GOOD | {"modelUsage": {"some-other-model": {}}}),
        json.dumps(GOOD | {"structured_output": None}),
        json.dumps(GOOD | {"structured_output": {"same_task": "yes", "reason": ""}}),
    ],
    ids=[
        "empty",
        "not-json",
        "no-result",
        "usage-limit",
        "did-not-finish",
        "wrong-model",
        "no-verdict",
        "verdict-not-boolean",
    ],
)
def test_failed_call_raises(claude_prints, stdout):
    claude_prints(stdout)
    with pytest.raises(ClaudeError):
        judge("Call mom", "Phone mom")


@pytest.mark.parametrize(
    "error", [FileNotFoundError(), subprocess.TimeoutExpired("claude", 180)]
)
def test_claude_missing_or_stuck_raises(monkeypatch, error):
    def fake_run(*args, **kwargs):
        raise error

    monkeypatch.setattr("evals.claude.subprocess.run", fake_run)
    with pytest.raises(ClaudeError):
        judge("Call mom", "Phone mom")
