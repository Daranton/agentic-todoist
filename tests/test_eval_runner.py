"""How the eval counts passes, failures and errors. No model is called."""

import pytest

from evals import brain_dump, runner
from evals.claude import ClaudeError
from evals.judge import Verdict


@pytest.fixture
def run_eval(monkeypatch, tmp_path, capsys):
    """Run the eval with a fake skill and judge; return exit code and output."""
    monkeypatch.setattr(runner, "RESULTS", tmp_path)

    def run(skill, same_task=True):
        monkeypatch.setattr(brain_dump, "run_skill", skill)
        monkeypatch.setattr(
            brain_dump, "judge", lambda *_: Verdict(same_task, "Because.", 0.01)
        )
        return brain_dump.main([]), capsys.readouterr().out

    return run


def perfect_skill(case, log):
    tasks = [
        {"title": e.title, "priority": e.priority, "due_date": e.due[0]}
        for e in case.expected
    ]
    return tasks, 0.02


def test_all_pass(run_eval):
    code, output = run_eval(perfect_skill)
    assert code == 0
    assert "5/5 passed, 0 could not be graded" in output


def test_skill_that_creates_nothing_fails(run_eval):
    code, output = run_eval(lambda case, log: ([], 0.02))
    assert code == 1
    assert "0/5 passed, 0 could not be graded" in output


def test_title_rejected_by_the_judge_fails(run_eval):
    code, output = run_eval(perfect_skill, same_task=False)
    assert code == 1
    assert "0/5 passed" in output
    assert "Call mom: wrong title. Because." in output


def test_error_is_neither_pass_nor_fail(run_eval):
    def skill(case, log):
        if case.name == "mixed":
            raise ClaudeError("usage limit reached")
        return perfect_skill(case, log)

    code, output = run_eval(skill)
    assert code == 2
    assert "4/4 passed, 1 could not be graded" in output
    assert "usage limit reached" in output
