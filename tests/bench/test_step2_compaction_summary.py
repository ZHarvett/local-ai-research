"""E-064 rule 2: compaction-summary counts, tested on synthetic proxy entries."""

from __future__ import annotations

import json

import pytest

from smallbench.step2 import compaction_summary

SUMMARY = "\n\n".join(f"{heading}\n- x" for heading in compaction_summary.HEADINGS)


def entry(request_id: str, content: str, finish: str | None, messages=None) -> dict:
    chunks = []
    if content:
        chunks.append(json.dumps({"choices": [{"delta": {"content": content}}]}))
    chunks.append(json.dumps({"choices": [{"delta": {}, "finish_reason": finish}]}))
    return {
        "request_id": request_id,
        "request_body": {"messages": messages or []},
        "response_body": chunks,
    }


def request(request_id: str, kind: str, reasoning: int | None = None) -> dict:
    return {"request_id": request_id, "kind": kind, "reasoning_tokens": reasoning}


def test_counts_empty_format_and_carry():
    entries = {
        "c1": entry("c1", SUMMARY, "stop"),
        "m1": entry("m1", "", "stop", [{"role": "user", "content": "carry " + SUMMARY}]),
        "c2": entry("c2", "", "length"),
        "m2": entry("m2", "", "stop"),
        "c3": entry("c3", "not a summary", "stop"),
        "m3": entry("m3", "", "stop", [{"role": "user", "content": "other"}]),
        "c4": entry("c4", SUMMARY, "stop"),
    }
    record = {
        "task": "t",
        "arm": "E",
        "requests": [
            request("c1", "compaction", 8192),
            request("m1", "main"),
            request("c2", "compaction", 8192),
            request("m2", "main"),
            request("c3", "compaction", 100),
            request("m3", "main"),
            request("c4", "compaction", 50),
        ],
    }
    row = compaction_summary.summarize_record(record, entries)
    assert row["compaction_requests"] == 4
    assert row["finish_length"] == 1
    assert row["empty_content"] == 1
    assert row["in_format"] == 2
    assert row["carried"] == 1
    assert row["usable"] == 1
    assert compaction_summary._stats(row["reasoning_tokens"]) == {
        "median": 4146.0,
        "p90": 8192,
        "max": 8192,
    }


def test_format_requires_every_heading_in_order():
    assert compaction_summary.in_format(SUMMARY)
    assert not compaction_summary.in_format(SUMMARY.replace("## Next Step", "## Next"))
    swapped = (
        SUMMARY.replace("## Next Step", "## TMP")
        .replace("## Pending Jobs", "## Next Step")
        .replace("## TMP", "## Pending Jobs")
    )
    assert not compaction_summary.in_format(swapped)


def test_carry_reads_the_next_main_request_only():
    entries = {
        "c": entry("c", SUMMARY, "stop"),
        "m1": entry("m1", "", "stop", [{"role": "user", "content": "nothing yet"}]),
        "c2": entry("c2", SUMMARY, "stop"),
        "m2": entry("m2", "", "stop", [{"role": "user", "content": SUMMARY}]),
    }
    requests = [request("c", "compaction"), request("m1", "main")]
    assert not compaction_summary._carried(requests, 0, entries, SUMMARY)
    # A later main request does not carry an earlier compaction reply.
    requests += [request("c2", "compaction"), request("m2", "main")]
    assert not compaction_summary._carried(requests, 0, entries, SUMMARY)
    assert compaction_summary._carried(requests, 2, entries, SUMMARY)


@pytest.mark.parametrize("values,expected", [([], None), ([7], 7.0), ([1, 2], 1.5)])
def test_median_edge_cases(values, expected):
    assert compaction_summary._stats(values)["median"] == expected


def test_reply_text_handles_a_non_streamed_body():
    body = {"choices": [{"delta": {"content": "x"}, "finish_reason": "stop"}]}
    assert compaction_summary.reply_text({"response_body": json.dumps(body)}) == ("x", "stop")
