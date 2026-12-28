import os
import sys

import anyio
import pytest
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.mark.anyio
async def test_server_starts_and_lists_tools(tmp_path):
    env = dict(os.environ, DATABASE_URL=f"sqlite:///{tmp_path}/mcp.db")
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "app.mcp_server"], env=env
    )
    # Fail fast instead of hanging CI if the server starts but never answers.
    with anyio.fail_after(10):
        async with stdio_client(params) as (read, write):
            async with ClientSession(read, write) as session:
                await session.initialize()
                names = {t.name for t in (await session.list_tools()).tools}
    assert {"create_task", "list_tasks", "complete_task", "delete_task"} <= names
