# Pydantic schemas are for data validation, serialization and documentation.
# Data validation - check input data is correct, complete, meets rules.
# Serialization - convert models into JSON-safe data structure for response.
# Documentation - API docs from schemas & routes
from datetime import date
from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, ConfigDict, Field

Priority = Literal["high", "medium", "low"]


def _iso_date(value: str) -> str:
    # Rejects impossible dates like 2026-02-30 and stores one canonical form.
    try:
        return date.fromisoformat(value).isoformat()
    except ValueError:
        raise ValueError("must be a date in YYYY-MM-DD format") from None


# Stored as a string column; validated here so only real dates get in.
DueDate = Annotated[str, AfterValidator(_iso_date)]


class TaskBase(BaseModel):
    title: str = Field(..., min_length=1, max_length=100, description="Title")
    description: str | None = Field(
        None, max_length=500, description="Optional task details"
    )
    priority: Priority | None = Field(None, description="high, medium or low")
    due_date: DueDate | None = Field(None, description="Due date, YYYY-MM-DD")


class TaskCreate(TaskBase):
    pass


# Every field is optional so a PUT can change just one, but each keeps the
# same limits as TaskBase. Redeclaring a field replaces it, limits included.
class TaskUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=100, description="Title")
    description: str | None = Field(
        None, max_length=500, description="Optional task details"
    )
    priority: Priority | None = Field(None, description="high, medium or low")
    due_date: DueDate | None = Field(None, description="Due date, YYYY-MM-DD")
    completed: bool | None = None


class Task(TaskBase):
    id: int
    completed: bool

    model_config = ConfigDict(from_attributes=True)
