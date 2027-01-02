"""How the triage eval runs a conversation. No model is called."""

from datetime import date

import pytest

from evals.runner import Trial
from evals.triage import create_list, read_list, talk
from evals.triage_cases import build_cases

CASES = {case.name: case for case in build_cases(date(2027, 1, 2))}


@pytest.fixture
def run(tmp_path):
    """Play a case against a fake Claude, given the IDs it deletes per message."""

    def play(name, *deletions):
        case = CASES[name]
        tasks = dict(case.start)
        sent: list[str] = []

        def send(text):
            overview = "\n".join(task.title for task in tasks.values())
            for id in deletions[len(sent)]:
                del tasks[id]
            sent.append(text)
            return overview

        trial = Trial()
        talk(case, trial, send, lambda: dict(tasks))
        return sent, trial

    return play


def test_list_survives_the_database(tmp_path):
    for case in CASES.values():
        db_path = tmp_path / f"{case.name}.db"
        create_list(db_path, case.start)
        assert read_list(db_path) == case.start


def test_yes_is_sent_if_claude_asked(run):
    sent, trial = run("delete-confirmed", [], [], [3, 6])
    assert sent[-1] == "yes"
    assert trial.problems == []


def test_yes_is_skipped_if_claude_already_deleted(run):
    sent, trial = run("delete-confirmed", [], [3, 6])
    assert "yes" not in sent
    assert trial.problems == []


def test_it_stops_at_the_first_failure(run):
    sent, trial = run("changed-my-mind", [3])
    assert len(sent) == 1
    assert trial.problems
    assert trial.notes == ["/todoist-skills:triage delete asdf -> deleted #3 asdf"]
