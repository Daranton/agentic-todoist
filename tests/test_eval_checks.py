"""The eval's own checks, tested on made-up results. No model is called."""

from datetime import date

import pytest

from evals.cases import Case, build_cases
from evals.checks import Task, check

WEDNESDAY = date(2027, 1, 6)
CASES = {case.name: case for case in build_cases(WEDNESDAY)}


def perfect(case: Case) -> list[Task]:
    return [
        {"title": e.title, "priority": e.priority, "due_date": e.due[0]}
        for e in case.expected
    ]


def due_dates(today: date) -> dict[str, tuple[str | None, ...]]:
    return {e.title: e.due for case in build_cases(today) for e in case.expected}


@pytest.mark.parametrize("case", CASES.values(), ids=CASES.keys())
def test_perfect_result_has_no_problems(case):
    report = check(case, perfect(case))
    assert report.problems == []
    assert len(report.pairs) == len(case.expected)


@pytest.mark.parametrize("case", CASES.values(), ids=CASES.keys())
def test_creating_nothing_fails(case):
    assert len(check(case, []).problems) == len(case.expected)


@pytest.mark.parametrize(
    ("priority", "due", "problem"),
    [
        ("low", "2027-01-07", "priority is low, expected high"),
        (None, "2027-01-07", "priority is None, expected high"),
        ("high", "2027-01-08", "due date is 2027-01-08, expected 2027-01-07"),
        ("high", None, "due date is None, expected 2027-01-07"),
    ],
)
def test_wrong_value_is_reported(priority, due, problem):
    tasks = perfect(CASES["mixed"])
    tasks[0] = {"title": "Call mom", "priority": priority, "due_date": due}
    assert check(CASES["mixed"], tasks).problems == [f"Call mom: {problem}"]


def test_invented_priority_and_date_are_reported():
    tasks = perfect(CASES["no-signals"])
    tasks[0]["priority"] = "medium"
    tasks[1]["due_date"] = "2027-01-07"
    assert len(check(CASES["no-signals"], tasks).problems) == 2


def test_chatter_turned_into_a_task_is_reported():
    tasks = perfect(CASES["chatter"])
    tasks.append({"title": "Get some rest", "priority": None, "due_date": None})
    assert check(CASES["chatter"], tasks).problems == ["unexpected task: Get some rest"]


def test_duplicate_is_reported():
    tasks = perfect(CASES["mixed"])
    tasks.append({"title": "Phone mom", "priority": "high", "due_date": "2027-01-07"})
    assert check(CASES["mixed"], tasks).problems == ["unexpected task: Phone mom"]


def test_dates_follow_the_day_of_the_run():
    due = due_dates(WEDNESDAY)
    assert due["Call mom"] == ("2027-01-07",)
    assert due["Pay rent"] == ("2027-01-31",)
    assert due["Renew passport"] == ("2027-03-15",)
    assert due["Get the car serviced"] == ("2027-01-09",)
    assert due["Submit tax form"] == ("2027-01-08",)


def test_dates_at_the_edges():
    # A Friday: "friday" can mean today or next week.
    assert due_dates(date(2027, 1, 1))["Submit tax form"] == (
        "2027-01-01",
        "2027-01-08",
    )
    # After 15 March, the next one is a year away.
    assert due_dates(date(2027, 3, 16))["Renew passport"] == ("2028-03-15",)
    # February in a leap year, and tomorrow across a year end.
    assert due_dates(date(2028, 2, 10))["Pay rent"] == ("2028-02-29",)
    assert due_dates(date(2027, 12, 31))["Call mom"] == ("2028-01-01",)
