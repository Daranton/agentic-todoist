"""Talking to Claude Code. A small script stands in for the claude command."""

import pytest

from evals.claude import ClaudeError, Conversation, run_claude

# Answers each message with its number and text, like a Claude that remembers.
ECHO = """
for number, line in enumerate(sys.stdin, 1):
    text = json.loads(line)["message"]["content"]
    print(json.dumps({"type": "assistant"}), flush=True)
    answer(f"{number}: {text}")
"""


def ask(text="hi", timeout=30):
    return run_claude(text, model="test-model", args=[], timeout=timeout)


def test_one_conversation_takes_several_messages(fake_claude):
    fake_claude(ECHO)
    with Conversation(model="test-model", args=[]) as chat:
        first = chat.send("hello")
        second = chat.send("line one\nline two")
    assert [event["type"] for event in first] == ["assistant", "result"]
    assert first[-1]["result"] == "1: hello"
    assert second[-1]["result"] == "2: line one\nline two"


def test_each_run_claude_starts_fresh(fake_claude):
    fake_claude(ECHO)
    assert ask()[-1]["result"] == ask()[-1]["result"] == "1: hi"


def test_claude_not_installed(monkeypatch, tmp_path):
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(ClaudeError, match="not installed"):
        ask()


@pytest.mark.parametrize(
    ("code", "message"),
    [
        ("sys.exit('please log in')", "no result: please log in"),
        ("print('not json', flush=True); time.sleep(60)", "unreadable output"),
        ("answer('limit reached', subtype='error')", "error: limit reached"),
        ("answer('hi', model='other')", "asked for test-model, got .*other"),
    ],
)
def test_unusable_answers_are_errors(fake_claude, code, message):
    fake_claude(code)
    with pytest.raises(ClaudeError, match=message):
        ask()


def test_no_answer_in_time(fake_claude):
    fake_claude("time.sleep(60)")
    with pytest.raises(ClaudeError, match=r"no answer after 0\.5 seconds"):
        ask(timeout=0.5)
