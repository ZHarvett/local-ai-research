"""T-204 S2: re-match dsh step usages to requests by exact token counts."""

from __future__ import annotations

import json

import pytest

from smallbench import usage_match

USAGE_A = {"inputTokens": 900, "outputTokens": 40, "totalTokens": 940}
USAGE_B = {"inputTokens": 1200, "outputTokens": 80, "totalTokens": 1280}
USAGE_D1 = {"inputTokens": 50, "outputTokens": 20, "totalTokens": 70}
USAGE_D2 = {"inputTokens": 50, "outputTokens": 20, "totalTokens": 70}

REQUESTS = [
    # prompt_total (2100) differs from prompt_n (900): a non-zero cache read.
    {
        "order": 1,
        "kind": "main",
        "prompt_n": 900,
        "cache_n": 1200,
        "prompt_total": 2100,
        "predicted_n": 40,
        "usage": {"inputTokens": 1, "outputTokens": 2},  # Step 1's wrong attachment
    },
    # A compaction request between main steps; it has no step usage.
    {
        "order": 2,
        "kind": "auxiliary",
        "prompt_n": 7000,
        "cache_n": 0,
        "prompt_total": 7000,
        "predicted_n": 60,
        "usage": None,
    },
    {
        "order": 3,
        "kind": "main",
        "prompt_n": 1200,
        "cache_n": 0,
        "prompt_total": 1200,
        "predicted_n": 80,
        "usage": None,
    },
    # Two step usages share these counts: the pair is ambiguous.
    {
        "order": 4,
        "kind": "main",
        "prompt_n": 50,
        "cache_n": 300,
        "prompt_total": 350,
        "predicted_n": 20,
        "usage": None,
    },
    # No step usage has these counts.
    {
        "order": 5,
        "kind": "main",
        "prompt_n": 33,
        "cache_n": 0,
        "prompt_total": 33,
        "predicted_n": 7,
        "usage": None,
    },
]
USAGES = [USAGE_A, USAGE_B, USAGE_D1, USAGE_D2]


def events_text(usages: list[dict]) -> str:
    lines = [json.dumps({"type": "status", "phase": "start"})]
    lines += [json.dumps({"type": "status", "phase": "step_end", "usage": u}) for u in usages]
    return "\n".join(lines) + "\n"


def test_match_marks_matched_unmatched_and_ambiguous() -> None:
    rows = usage_match.match_requests(REQUESTS, USAGES)

    assert [r["status"] for r in rows] == [
        "matched",
        "unmatched",
        "matched",
        "ambiguous",
        "unmatched",
    ]
    assert [r["candidates"] for r in rows] == [1, 0, 1, 2, 0]
    assert rows[0]["usage"] == USAGE_A  # prompt_n, not the 2100-token full prompt
    assert rows[1]["usage"] is None
    assert rows[2]["usage"] == USAGE_B
    assert rows[3]["usage"] is None
    assert [r["request"] for r in rows] == [1, 2, 3, 4, 5]
    assert rows[1]["kind"] == "auxiliary"


def test_rematch_writes_one_line_per_request(tmp_path) -> None:
    runs = tmp_path / "runs"
    runs.mkdir()
    transcript = tmp_path / "task__S__0__a1.events.jsonl"
    transcript.write_text(events_text(USAGES))
    record = {
        "task": "task",
        "arm": "S",
        "index": 0,
        "transcript": str(transcript),
        "usage_totals": {"steps": len(USAGES)},
        "requests": REQUESTS,
    }
    (runs / "task__S__0__a1.json").write_text(json.dumps(record))
    # An infrastructure-error attempt has no transcript and is skipped.
    (runs / "task__S__0__a2.json").write_text(
        json.dumps({"task": "task", "arm": "S", "index": 0, "transcript": None, "requests": []})
    )

    out = tmp_path / "out.jsonl"
    counts = usage_match.rematch(runs, out)

    assert counts == {
        "records": 1,
        "skipped": 1,
        "requests": 5,
        "matched": 2,
        "unmatched": 2,
        "ambiguous": 1,
    }
    rows = [json.loads(line) for line in out.read_text().splitlines()]
    assert len(rows) == 5
    assert {r["record"] for r in rows} == {"task__S__0__a1.json"}
    assert rows[0]["status"] == "matched"
    assert rows[0]["usage"] == USAGE_A


def test_rematch_fails_on_a_missing_transcript(tmp_path) -> None:
    runs = tmp_path / "runs"
    runs.mkdir()
    record = {"transcript": str(tmp_path / "gone.events.jsonl"), "requests": []}
    (runs / "task__T__0__a1.json").write_text(json.dumps(record))

    with pytest.raises(FileNotFoundError):
        usage_match.rematch(runs, tmp_path / "out.jsonl")


def test_rematch_fails_when_the_event_steps_disagree(tmp_path) -> None:
    runs = tmp_path / "runs"
    runs.mkdir()
    transcript = tmp_path / "task__T__0__a1.events.jsonl"
    transcript.write_text(events_text(USAGES))
    record = {
        "transcript": str(transcript),
        "usage_totals": {"steps": len(USAGES) + 1},
        "requests": REQUESTS,
    }
    (runs / "task__T__0__a1.json").write_text(json.dumps(record))

    with pytest.raises(ValueError):
        usage_match.rematch(runs, tmp_path / "out.jsonl")
