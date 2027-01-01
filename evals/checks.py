"""Exact checks on the tasks a brain dump created. No model is involved."""

from dataclasses import dataclass, field
from typing import TypedDict

from evals.cases import Case, Expected


class Task(TypedDict):
    title: str
    priority: str | None
    due_date: str | None


@dataclass
class Report:
    problems: list[str] = field(default_factory=list)
    # Expected and created tasks that belong together, for the judge to compare.
    pairs: list[tuple[Expected, Task]] = field(default_factory=list)


def check(case: Case, tasks: list[Task]) -> Report:
    report = Report()
    unpaired = list(tasks)

    for expected in case.expected:
        task = next(
            (
                t
                for t in unpaired
                if any(word in t["title"].lower() for word in expected.keywords)
            ),
            None,
        )
        if task is None:
            report.problems.append(f"missing task: {expected.title}")
            continue
        unpaired.remove(task)
        report.pairs.append((expected, task))

        if task["priority"] != expected.priority:
            report.problems.append(
                f"{task['title']}: priority is {task['priority']}, "
                f"expected {expected.priority}"
            )
        if task["due_date"] not in expected.due:
            wanted = " or ".join(str(due) for due in expected.due)
            report.problems.append(
                f"{task['title']}: due date is {task['due_date']}, expected {wanted}"
            )

    report.problems += [f"unexpected task: {task['title']}" for task in unpaired]
    return report
