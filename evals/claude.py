"""Runs Claude Code headless, using whatever login it already has."""

import json
import os
import subprocess
import tempfile
from threading import Timer
from typing import Any, Self


class ClaudeError(Exception):
    """Claude Code didn't give a usable answer. Says nothing about the skill."""


class Conversation:
    """Several messages to one Claude, which remembers the earlier ones.

    with Conversation(model=..., args=[...]) as chat:
        first = chat.send("...")
        second = chat.send("...")
    """

    def __init__(self, *, model: str, args: list[str], timeout: float = 180) -> None:
        self.model = model
        self.args = args
        self.timeout = timeout  # per message

    def __enter__(self) -> Self:
        command = [
            "claude",
            "-p",
            *("--model", self.model),
            # Only what the eval passes in: no personal settings, servers or tools.
            *("--setting-sources", ""),
            "--strict-mcp-config",
            *("--tools", ""),
            "--no-session-persistence",
            *("--input-format", "stream-json"),
            *("--output-format", "stream-json", "--verbose"),
            *self.args,
        ]
        # Set when the eval is started from inside Claude Code.
        env = {k: v for k, v in os.environ.items() if k != "CLAUDECODE"}

        self._empty_dir = tempfile.TemporaryDirectory()
        # A file, because a full pipe that nobody reads would block claude.
        self._stderr = tempfile.TemporaryFile("w+")
        try:
            self._process = subprocess.Popen(
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=self._stderr,
                text=True,
                cwd=self._empty_dir.name,
                env=env,
            )
        except FileNotFoundError:
            self._clean_up()
            raise ClaudeError("the claude command is not installed") from None
        return self

    def __exit__(self, *_: object) -> None:
        self._process.kill()
        self._process.communicate()
        self._clean_up()

    def _clean_up(self) -> None:
        self._stderr.close()
        self._empty_dir.cleanup()

    def send(self, text: str) -> list[dict[str, Any]]:
        """Return every event of the answer. The last one is the result.

        Its total_cost_usd covers the whole conversation so far.
        """
        timed_out = False

        def stop() -> None:
            nonlocal timed_out
            timed_out = True
            self._process.kill()

        timer = Timer(self.timeout, stop)
        timer.start()
        try:
            events = self._exchange(text)
        finally:
            timer.cancel()
        if timed_out:
            raise ClaudeError(f"no answer after {self.timeout} seconds")
        if not events or events[-1].get("type") != "result":
            self._stderr.seek(0)
            raise ClaudeError(f"no result: {self._stderr.read()[:300]}")

        result = events[-1]
        if result["is_error"] or result["subtype"] != "success":
            raise ClaudeError(f"{result['subtype']}: {result.get('result')}")
        if self.model not in result["modelUsage"]:
            raise ClaudeError(f"asked for {self.model}, got {[*result['modelUsage']]}")
        return events

    def _exchange(self, text: str) -> list[dict[str, Any]]:
        assert self._process.stdin and self._process.stdout
        message = {"type": "user", "message": {"role": "user", "content": text}}
        events = []
        try:
            self._process.stdin.write(json.dumps(message) + "\n")
            self._process.stdin.flush()
            for line in self._process.stdout:
                events.append(json.loads(line))
                if events[-1].get("type") == "result":
                    break
        except json.JSONDecodeError:
            raise ClaudeError(f"unreadable output: {line[:300]}") from None
        except BrokenPipeError:
            pass  # claude has stopped; send() reports why
        return events


def run_claude(
    prompt: str, *, model: str, args: list[str], timeout: float = 180
) -> list[dict[str, Any]]:
    """Send one message and return every event of the answer."""
    with Conversation(model=model, args=args, timeout=timeout) as chat:
        return chat.send(prompt)
