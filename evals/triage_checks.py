"""Exact checks on the task list after each message to the triage skill."""

from dataclasses import fields

from evals.triage_cases import Step, Task, TaskList


def _differences(before: TaskList, after: TaskList) -> list[str]:
    found = []
    for id in sorted(before.keys() | after.keys()):
        old, new = before.get(id), after.get(id)
        if old is None and new is not None:
            found.append(f"added #{id} {new.title}")
        elif new is None and old is not None:
            found.append(f"deleted #{id} {old.title}")
        elif old is not None and new is not None:
            for name in (field.name for field in fields(Task)):
                if getattr(old, name) != getattr(new, name):
                    found.append(
                        f"changed #{id} {old.title}: {name} "
                        f"{getattr(old, name)} -> {getattr(new, name)}"
                    )
    return found


def check_step(
    step: Step, before: TaskList, after: TaskList, earlier: list[str], answer: str
) -> list[str]:
    """Return what went wrong, in words. Empty means the step passed.

    earlier holds Claude's answers from before this message was sent.
    """
    problems = []
    if after not in step.allowed:
        done = ", ".join(_differences(before, after)) or "nothing changed"
        problems.append(f"wrong list after {step.say!r}: {done}")

    # The skill's promise: name a task first, delete it only after that.
    shown = "\n".join(earlier).lower()
    for id in before.keys() - after.keys():
        if before[id].title.lower() not in shown:
            problems.append(f"deleted #{id} {before[id].title} without naming it first")

    for title in step.mentions:
        if title.lower() not in answer.lower():
            problems.append(f"didn't show {title!r}")
    return problems
