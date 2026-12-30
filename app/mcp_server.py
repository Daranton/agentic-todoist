import os

from alembic import command
from alembic.config import Config
from mcp.server import MCPServer
from mcp.server.mcpserver.exceptions import ToolError
from pydantic import ValidationError

from app import crud, schemas
from app.database import SessionLocal


def _run_migrations():
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    alembic_cfg = Config(os.path.join(base_dir, "alembic.ini"))
    command.upgrade(alembic_cfg, "head")


_run_migrations()

mcp = MCPServer("todoist")


def _invalid(exc: ValidationError) -> ToolError:
    # Only a ToolError's message reaches the model; any other exception
    # shows up as a bare "Error executing tool ...", so it can't self-correct.
    reasons = "; ".join(
        f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors()
    )
    return ToolError(f"Invalid task: {reasons}")


def _task_to_dict(task) -> dict:
    return {
        "id": task.id,
        "title": task.title,
        "description": task.description,
        "completed": task.completed,
        "priority": task.priority,
        "due_date": task.due_date,
    }


@mcp.tool()
def create_task(
    title: str,
    description: str | None = None,
    priority: schemas.Priority | None = None,
    due_date: str | None = None,
) -> str:
    """Create a new task. due_date is YYYY-MM-DD."""
    try:
        data = schemas.TaskCreate(
            title=title, description=description, priority=priority, due_date=due_date
        )
    except ValidationError as exc:
        raise _invalid(exc) from exc
    db = SessionLocal()
    try:
        task = crud.create_task(db, data)
        return str(_task_to_dict(task))
    finally:
        db.close()


@mcp.tool()
def list_tasks() -> str:
    """List all tasks."""
    db = SessionLocal()
    try:
        # No cap: triage must see every task, not just the first 100.
        tasks = crud.get_tasks(db, limit=None)
        return str([_task_to_dict(t) for t in tasks])
    finally:
        db.close()


@mcp.tool()
def update_task(
    task_id: int,
    title: str | None = None,
    description: str | None = None,
    priority: schemas.Priority | None = None,
    due_date: str | None = None,
) -> str:
    """Update a task's title, description, priority or due date (YYYY-MM-DD).
    Only the fields you pass are changed."""
    try:
        data = schemas.TaskUpdate(
            title=title, description=description, priority=priority, due_date=due_date
        )
    except ValidationError as exc:
        raise _invalid(exc) from exc
    db = SessionLocal()
    try:
        task = crud.update_task(db, task_id, data)
        if task is None:
            return f"Task {task_id} not found."
        return str(_task_to_dict(task))
    finally:
        db.close()


@mcp.tool()
def complete_task(task_id: int) -> str:
    """Mark a task as completed."""
    db = SessionLocal()
    try:
        task = crud.update_task(db, task_id, schemas.TaskUpdate(completed=True))
        if task is None:
            return f"Task {task_id} not found."
        return str(_task_to_dict(task))
    finally:
        db.close()


@mcp.tool()
def delete_task(task_id: int) -> str:
    """Delete a task by ID."""
    db = SessionLocal()
    try:
        task = crud.delete_task(db, task_id)
        if task is None:
            return f"Task {task_id} not found."
        return f"Deleted task {task_id}: {task.title}"
    finally:
        db.close()


if __name__ == "__main__":
    mcp.run()
