import ast
import os
import sys
from contextlib import asynccontextmanager

import anyio
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.fixture
def anyio_backend():
    return "asyncio"


@asynccontextmanager
async def mcp_session(tmp_path):
    env = dict(os.environ, DATABASE_URL=f"sqlite:///{tmp_path}/mcp.db")
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "app.mcp_server"], env=env
    )
    # Fail fast instead of hanging CI if the server starts but never answers.
    with anyio.fail_after(30):
        async with (
            stdio_client(params) as (read, write),
            ClientSession(read, write) as session,
        ):
            await session.initialize()
            yield session


async def call(session, tool, **args):
    """Call a tool and return (is_error, text)."""
    result = await session.call_tool(tool, args)
    return result.is_error, result.content[0].text


async def call_ok(session, tool, **args):
    """Call a tool that should succeed and parse the task(s) it returns."""
    is_error, text = await call(session, tool, **args)
    assert not is_error, text
    return ast.literal_eval(text)


@pytest.mark.anyio
async def test_server_starts_and_lists_tools(tmp_path):
    async with mcp_session(tmp_path) as session:
        names = {t.name for t in (await session.list_tools()).tools}
    assert {
        "create_task",
        "list_tasks",
        "update_task",
        "complete_task",
        "delete_task",
    } <= names


@pytest.mark.anyio
async def test_task_lifecycle(tmp_path):
    async with mcp_session(tmp_path) as session:
        task = await call_ok(
            session,
            "create_task",
            title="File taxes",
            priority="high",
            due_date="2027-01-31",
        )
        assert task["priority"] == "high"
        assert task["due_date"] == "2027-01-31"

        updated = await call_ok(
            session,
            "update_task",
            task_id=task["id"],
            title="File 2026 taxes",
            priority="medium",
        )
        assert updated["title"] == "File 2026 taxes"
        assert updated["priority"] == "medium"
        assert updated["due_date"] == "2027-01-31"  # not passed, so unchanged

        done = await call_ok(session, "complete_task", task_id=task["id"])
        assert done["completed"] is True

        assert [t["id"] for t in await call_ok(session, "list_tasks")] == [task["id"]]

        _, text = await call(session, "delete_task", task_id=task["id"])
        assert "Deleted task" in text
        assert await call_ok(session, "list_tasks") == []


@pytest.mark.anyio
@pytest.mark.parametrize("tool", ["update_task", "complete_task", "delete_task"])
async def test_missing_task_is_reported(tmp_path, tool):
    async with mcp_session(tmp_path) as session:
        _, text = await call(session, tool, task_id=999)
    assert text == "Task 999 not found."


@pytest.mark.anyio
@pytest.mark.parametrize(
    "tool, args, reason",
    [
        (
            "create_task",
            {"title": "x" * 101},
            "title: String should have at most 100 characters",
        ),
        ("create_task", {"title": "ok", "due_date": "2026-02-30"}, "due_date"),
        ("create_task", {"title": "ok", "priority": "urgent"}, "priority"),
        (
            "update_task",
            {"task_id": 1, "title": ""},
            "title: String should have at least 1 character",
        ),
    ],
    ids=["long-title", "impossible-date", "unknown-priority", "empty-title-update"],
)
async def test_invalid_input_returns_reason(tmp_path, tool, args, reason):
    async with mcp_session(tmp_path) as session:
        await call_ok(session, "create_task", title="Existing task")
        is_error, text = await call(session, tool, **args)
        tasks = await call_ok(session, "list_tasks")
    assert is_error
    assert reason in text
    assert [t["title"] for t in tasks] == ["Existing task"]  # nothing saved or changed


@pytest.mark.anyio
async def test_list_tasks_returns_more_than_100(tmp_path):
    async with mcp_session(tmp_path) as session:
        for i in range(105):
            await call_ok(session, "create_task", title=f"Task {i}")
        tasks = await call_ok(session, "list_tasks")
    assert len(tasks) == 105
