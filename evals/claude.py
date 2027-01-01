"""Runs Claude Code headless, using whatever login it already has."""

import json
import os
import subprocess
import tempfile
from typing import Any


class ClaudeError(Exception):
    """Claude Code didn't give a usable answer. Says nothing about the skill."""


def run_claude(
    prompt: str, *, model: str, args: list[str], timeout: int = 180
) -> list[dict[str, Any]]:
    """Return every event of the run. The last one is the result."""
    command = [
        "claude",
        "-p",
        *("--model", model),
        # Only what the eval passes in: no personal settings, servers or tools.
        *("--setting-sources", ""),
        "--strict-mcp-config",
        *("--tools", ""),
        "--no-session-persistence",
        *("--output-format", "stream-json", "--verbose"),
        *args,
    ]
    # Set when the eval is started from inside Claude Code.
    env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}

    with tempfile.TemporaryDirectory() as empty_dir:
        try:
            done = subprocess.run(
                command,
                input=prompt,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=empty_dir,
                env=env,
            )
        except FileNotFoundError:
            raise ClaudeError("the claude command is not installed") from None
        except subprocess.TimeoutExpired:
            raise ClaudeError(f"no answer after {timeout} seconds") from None

    try:
        events = [json.loads(line) for line in done.stdout.splitlines() if line]
    except json.JSONDecodeError:
        raise ClaudeError(f"unreadable output: {done.stdout[:300]}") from None
    if not events or events[-1].get("type") != "result":
        raise ClaudeError(f"no result: {(done.stderr or done.stdout)[:300]}")

    result = events[-1]
    if result["is_error"] or result["subtype"] != "success":
        raise ClaudeError(f"{result['subtype']}: {result.get('result')}")
    if model not in result["modelUsage"]:
        raise ClaudeError(f"asked for {model}, got {list(result['modelUsage'])}")
    return events
