"""T-244 S1: one shared request classifier, tested on the s2-devsmoke request bodies.

The bodies here are the classification-relevant messages copied from the dev smoke proxy
logs (first developer message and last message, trimmed to their opening text). The
full-log test runs only where the local-only transcripts exist (they are gitignored).
"""

from __future__ import annotations

import json
from collections import Counter
from pathlib import Path

import pytest
from effortctl.turns import request_class, request_kind, turn_class

from smallbench.step2 import classify, record

LOG_DIR = Path(__file__).resolve().parents[2] / "data/bench/transcripts/s2-devsmoke"
SYSTEM = "You are an AI agent powered by DeepSeek Harness.\n\nYou are a"
COMPACTION = (
    "You are now acting as a compaction engine for this AI coding assistant. Condense the "
    "conversation ABOVE into a structured checkpoint"
)
TITLE = (
    "Create a concise title for an AI coding-assistant session from the supplied human messages."
)


def compaction_body(conversation: int = 0) -> dict:
    return {
        "max_completion_tokens": 8192,
        "messages": [
            {"role": "developer", "content": SYSTEM},
            {"role": "user", "content": f"human {conversation}"},
            {"role": "assistant", "content": "reply", "tool_calls": []},
            {"role": "user", "content": COMPACTION},
        ],
    }


def title_body() -> dict:
    return {
        "max_completion_tokens": 4096,
        "messages": [
            {"role": "developer", "content": TITLE},
            {"role": "user", "content": "Generate the session title from this JSON array"},
        ],
    }


def main_body(last_role: str = "tool") -> dict:
    last = {"role": last_role, "content": "<path>/testbed/src/module.py</path>\n<type>file</type>"}
    if last_role == "user":
        last["content"] = "Current runtime context. This snapshot supersedes earlier runtime facts."
    return {
        "max_completion_tokens": 16384,
        "messages": [
            {"role": "developer", "content": SYSTEM},
            {"role": "assistant", "content": "working", "tool_calls": []},
            last,
        ],
    }


def test_copied_bodies_classify_as_recorded():
    assert request_class(compaction_body(), "compaction") == "compaction"
    assert request_kind(compaction_body(), "compaction") == "compaction"
    assert turn_class(compaction_body(), "compaction", ()) == "compaction"
    assert request_class(title_body(), "compaction") == "title"
    assert request_kind(title_body(), "compaction") == "other"
    assert request_class(main_body(), "compaction") == "main"
    assert request_class(main_body("user"), "compaction") == "main"


def test_plain_requests_stay_main():
    assert request_class(main_body(), "compaction") == "main"
    assert request_class({}, "compaction") == "main"


@pytest.mark.skipif(not LOG_DIR.is_dir(), reason="the s2-devsmoke proxy logs are local-only")
def test_every_devsmoke_request_is_classified_exactly():
    entries = []
    for path in sorted(LOG_DIR.glob("*.proxy.jsonl.zst")):
        entries += [e for e in classify.load_entries(path) if record.request_body(e) is not None]
    counts = Counter(request_class(record.request_body(e), "compaction") for e in entries)
    assert counts == {"main": 803, "compaction": 46, "title": 10}
    assert all(
        request_kind(record.request_body(e), "compaction") in ("main", "compaction", "other")
        for e in entries
    )


def test_reclassify_rewrites_old_record_classes_from_the_log(tmp_path):
    name = "t__B__0__a1"
    log = tmp_path / "data/bench/transcripts/s2-devsmoke" / f"{name}.proxy.jsonl"
    log.parent.mkdir(parents=True)
    log.write_text(
        "\n".join(
            json.dumps({"request_id": rid, "request_body": body})
            for rid, body in (
                ("c", compaction_body()),
                ("t", title_body()),
                ("m", main_body()),
            )
        )
        + "\n",
        encoding="utf-8",
    )
    rec = {
        "campaign": "s2-devsmoke",
        "task": "t",
        "arm": "B",
        "index": 0,
        "attempt": 1,
        "policy": None,
        "requests": [
            {"request_id": "c", "kind": "main", "turn_class": "other"},
            {"request_id": "t", "kind": "main", "turn_class": "first"},
            {"request_id": "m", "kind": "main", "turn_class": "success"},
        ],
    }
    assert classify.reclassify([rec], tmp_path) == 1
    assert [(r["kind"], r["turn_class"]) for r in rec["requests"]] == [
        ("compaction", "compaction"),
        ("other", "first"),
        ("main", "success"),
    ]
    assert [r["request_class"] for r in rec["requests"]] == ["compaction", "title", "main"]
