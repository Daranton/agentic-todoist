"""A failed Claude call must raise, never turn into a verdict. No model is called."""

import json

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
def claude_prints(fake_claude):
    def set_output(stdout):
        fake_claude(f"print({stdout!r})")

    return set_output


def test_verdict_is_read_from_the_result(claude_prints):
    claude_prints(json.dumps(GOOD))
    verdict = judge("Call mom", "Phone mom")
    assert verdict.same_task is True
    assert verdict.reason == "Same call."


@pytest.mark.parametrize(
    ("stdout", "message"),
    [
        ("Not logged in", "unreadable output: Not logged in"),
        (json.dumps({"type": "system"}), "no result"),
        (
            json.dumps(GOOD | {"is_error": True, "result": "usage limit reached"}),
            "usage limit reached",
        ),
        (json.dumps(GOOD | {"subtype": "error_max_turns"}), "error_max_turns"),
        (json.dumps(GOOD | {"modelUsage": {"other": {}}}), "asked for .* got .*other"),
        (json.dumps(GOOD | {"structured_output": None}), "gave no verdict"),
        (
            json.dumps(GOOD | {"structured_output": {"same_task": "yes"}}),
            "gave no verdict",
        ),
    ],
    ids=[
        "not-json",
        "no-result",
        "usage-limit",
        "did-not-finish",
        "wrong-model",
        "no-verdict",
        "verdict-not-boolean",
    ],
)
def test_failed_call_raises(claude_prints, stdout, message):
    claude_prints(stdout)
    with pytest.raises(ClaudeError, match=message):
        judge("Call mom", "Phone mom")
