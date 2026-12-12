from __future__ import annotations

import re

import pytest

from effortctl.turns import TITLE_PROMPT, request_class, request_kind, turn_class

PATTERNS = (re.compile("(?im)^error"), re.compile("(?i)traceback"))


def cls(body, purpose="compaction"):
    return turn_class(body, purpose, PATTERNS)


def test_request_kind():
    assert request_kind({}, "compaction") == "main"
    assert request_kind({"purpose": "compaction"}, "compaction") == "compaction"
    assert request_kind({"purpose": "session-title"}, "compaction") == "other"


def test_compaction_content_marker_wins_over_first():
    body = {
        "messages": [
            {"role": "developer", "content": "system"},
            {
                "role": "user",
                "content": (
                    "You are now acting as a compaction engine for this AI coding assistant. "
                    "Condense"
                ),
            },
        ]
    }
    assert request_class(body, "compaction") == "compaction"
    assert cls(body) == "compaction"


def test_title_content_marker_classifies_as_title_but_kind_other():
    body = {
        "messages": [
            {"role": "developer", "content": TITLE_PROMPT + " from the supplied human messages."},
            {"role": "user", "content": "Generate the session title."},
        ]
    }
    assert request_class(body, "compaction") == "title"
    assert request_kind(body, "compaction") == "other"
    assert cls(body) == "first"


def test_first():
    assert cls({"messages": [{"role": "system"}, {"role": "user", "content": "u"}]}) == "first"


def test_compaction():
    body = {
        "purpose": "compaction",
        "messages": [
            {"role": "user", "content": "u"},
            {"role": "assistant", "content": "a"},
            {"role": "user", "content": "compact now"},
        ],
    }
    assert cls(body) == "compaction"


def test_error():
    body = {
        "messages": [
            {"role": "user", "content": "u"},
            {"role": "assistant", "content": "a"},
            {"role": "tool", "content": "Error: command failed\ntraceback follows"},
        ]
    }
    assert cls(body) == "error"


def test_repeat():
    call = {"function": {"name": "run", "arguments": '{"a":1}'}}
    body = {
        "messages": [
            {"role": "user", "content": "u"},
            {"role": "assistant", "tool_calls": [call]},
            {"role": "tool", "content": "ok"},
            {"role": "assistant", "tool_calls": [call]},
            {"role": "tool", "content": "ok"},
        ]
    }
    assert cls(body) == "repeat"


def test_success():
    first = {"function": {"name": "run", "arguments": '{"a":1}'}}
    second = {"function": {"name": "run", "arguments": '{"a":2}'}}
    body = {
        "messages": [
            {"role": "user", "content": "u"},
            {"role": "assistant", "tool_calls": [first]},
            {"role": "tool", "content": "ok"},
            {"role": "assistant", "tool_calls": [second]},
            {"role": "tool", "content": "ok"},
        ]
    }
    assert cls(body) == "success"


def test_other():
    body = {
        "messages": [
            {"role": "user", "content": "u"},
            {"role": "assistant", "content": "a"},
            {"role": "user", "content": "again"},
        ]
    }
    assert cls(body) == "other"


def test_error_wins_over_repeat():
    call = {"function": {"name": "run", "arguments": '{"a":1}'}}
    body = {
        "messages": [
            {"role": "user", "content": "u"},
            {"role": "assistant", "tool_calls": [call]},
            {"role": "tool", "content": "ok"},
            {"role": "assistant", "tool_calls": [call]},
            {"role": "tool", "content": "Error: no"},
        ]
    }
    assert cls(body) == "error"


def test_unknown_class_in_loader_is_a_policy_error(tmp_path):
    from effortctl.policy import PolicyError, load_policy

    path = tmp_path / "p.toml"
    path.write_text('[classes.nope]\nlevel = "high"\nbudget = "none"\n')
    with pytest.raises(PolicyError):
        load_policy(path)
