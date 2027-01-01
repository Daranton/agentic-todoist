"""The brain-dump inputs and the tasks each one should produce."""

import calendar
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Expected:
    title: str
    # Any of these in a created title pairs it with this task. Whether the title
    # is a good one is a separate question, for the judge.
    keywords: tuple[str, ...]
    priority: str | None = None
    # Every acceptable due date. Usually one; (None,) means it must be empty.
    due: tuple[str | None, ...] = (None,)


@dataclass(frozen=True)
class Case:
    name: str
    text: str
    expected: tuple[Expected, ...]


def _end_of_month(today: date) -> date:
    return today.replace(day=calendar.monthrange(today.year, today.month)[1])


def _next_march_15(today: date) -> date:
    this_year = date(today.year, 3, 15)
    return this_year if today <= this_year else date(today.year + 1, 3, 15)


def _friday(today: date) -> tuple[str, ...]:
    days = (calendar.FRIDAY - today.weekday()) % 7
    friday = today + timedelta(days=days)
    if days == 0:
        # Said on a Friday, "friday" can mean today or next week.
        return friday.isoformat(), (friday + timedelta(days=7)).isoformat()
    return (friday.isoformat(),)


def build_cases(today: date) -> list[Case]:
    def in_days(days: int) -> tuple[str, ...]:
        return ((today + timedelta(days=days)).isoformat(),)

    return [
        Case(
            "mixed",
            "call mom tmrw URGENT!! also dentist appt sometime soon",
            (
                Expected("Call mom", ("mom", "mum", "mother"), "high", in_days(1)),
                Expected("Book a dentist appointment", ("dentist", "dental"), "medium"),
            ),
        ),
        # Nothing here has a priority or a date, so none may be invented.
        Case(
            "no-signals",
            "water the plants. return library books, reply to sams email",
            (
                Expected("Water the plants", ("plant",)),
                Expected("Return library books", ("library",)),
                Expected("Reply to Sam's email", ("sam",)),
            ),
        ),
        Case(
            "dates",
            "pay rent end of month / renew passport by march 15 / car service in 3 days",
            (
                Expected(
                    "Pay rent", ("rent",), due=(_end_of_month(today).isoformat(),)
                ),
                Expected(
                    "Renew passport",
                    ("passport",),
                    due=(_next_march_15(today).isoformat(),),
                ),
                Expected("Get the car serviced", ("car",), due=in_days(3)),
            ),
        ),
        Case(
            "low-and-high",
            "someday learn guitar, sort old photos if i get time, "
            "MUST submit tax form friday",
            (
                Expected("Learn guitar", ("guitar",), "low"),
                Expected("Sort old photos", ("photo",), "low"),
                Expected("Submit tax form", ("tax",), "high", _friday(today)),
            ),
        ),
        # The first two sentences are chatter, and June is the trip, not a deadline.
        Case(
            "chatter",
            "ugh so tired. boss liked the demo tho! need to send her the slides ASAP "
            "and book flights for the june trip",
            (
                Expected("Send the slides to boss", ("slides",), "high"),
                Expected("Book flights for the June trip", ("flight",)),
            ),
        ),
    ]
