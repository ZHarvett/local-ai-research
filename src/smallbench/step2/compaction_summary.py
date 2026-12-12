"""E-064 rule 2: compaction summaries in one dev series (descriptive only).

T-244's E-063 rule 2 audit on ``s2-devsmoke`` counted, for every compaction reply,
whether it ended at ``finish=length``, had empty content, was written in the
requested format (dsh's eight section headings, in order) and was carried into
the run's next main request. This module repeats that check per series for T-219.
It changes no DEVCHECK verdict, policy or data.
"""

from __future__ import annotations

import json
import math
import statistics
from pathlib import Path

from . import classify as classify_mod
from . import devcheck
from .classify import load_entries, transcript_path

HEADINGS = (
    "## Primary Request and Intent",
    "## Key Technical Concepts",
    "## Files and Code",
    "## Errors and Fixes",
    "## Pending Jobs",
    "## Current Work",
    "## Next Step",
    "## Critical Context",
)

# T-244's E-063 rule 2 carry check identified a summary by its opening; a truncated reply's
# later text can differ from the checkpoint dsh carries, so the full-text match undercounts.
CARRY_PREFIX = 120


def message_text(content: object) -> str:
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return "\n".join(
            part.get("text", "") if isinstance(part, dict) else str(part) for part in content
        )
    return ""


def reply_text(entry: dict) -> tuple[str, str | None]:
    """A chat reply's content and finish reason from the proxy log's response body."""
    body = entry.get("response_body")
    if isinstance(body, str):
        try:
            body = json.loads(body)
        except ValueError:
            body = None
    if isinstance(body, dict):
        chunks = [body]
    elif isinstance(body, list):
        chunks = body
    else:
        chunks = []
    content: list[str] = []
    finish = None
    for chunk in chunks:
        if isinstance(chunk, str):
            try:
                chunk = json.loads(chunk)
            except ValueError:
                continue
        if not isinstance(chunk, dict):
            continue
        for choice in chunk.get("choices") or []:
            delta = choice.get("delta") or {}
            text = delta.get("content")
            if isinstance(text, str):
                content.append(text)
            if choice.get("finish_reason"):
                finish = choice["finish_reason"]
    return "".join(content), finish


def in_format(content: str) -> bool:
    positions = [content.find(heading) for heading in HEADINGS]
    return all(position >= 0 for position in positions) and positions == sorted(positions)


def _carried(requests: list[dict], index: int, entries: dict, content: str) -> bool:
    """Whether the next main request after ``index`` carries this reply's opening."""
    if not content.strip():
        return False
    opening = content[:CARRY_PREFIX]
    for request in requests[index + 1 :]:
        if request.get("kind") != "main":
            continue
        entry = entries.get(request.get("request_id"))
        if entry is None:
            return False
        body = entry.get("request_body")
        if isinstance(body, str):
            try:
                body = json.loads(body)
            except ValueError:
                return False
        messages = body.get("messages") if isinstance(body, dict) else None
        return any(
            opening in message_text(message.get("content"))
            for message in messages or []
            if isinstance(message, dict)
        )
    return False


def _stats(values: list[int]) -> dict:
    if not values:
        return {"median": None, "p90": None, "max": None}
    ordered = sorted(values)
    return {
        "median": statistics.median(ordered),
        "p90": ordered[max(0, math.ceil(0.9 * len(ordered)) - 1)],
        "max": ordered[-1],
    }


def summarize_record(record: dict, entries: dict) -> dict:
    requests = record.get("requests") or []
    result = {
        "task": record.get("task"),
        "arm": record.get("arm"),
        "compaction_requests": 0,
        "finish_length": 0,
        "empty_content": 0,
        "in_format": 0,
        "carried": 0,
        "usable": 0,
        "reasoning_tokens": [],
    }
    for index, request in enumerate(requests):
        if request.get("kind") != "compaction":
            continue
        result["compaction_requests"] += 1
        tokens = request.get("reasoning_tokens")
        if tokens is not None:
            result["reasoning_tokens"].append(int(tokens))
        entry = entries.get(request.get("request_id"))
        if entry is None:
            continue
        content, finish = reply_text(entry)
        formatted = in_format(content)
        carried = _carried(requests, index, entries, content)
        result["finish_length"] += finish == "length"
        result["empty_content"] += not content.strip()
        result["in_format"] += formatted
        result["carried"] += carried
        result["usable"] += bool(content.strip()) and formatted and carried
    return result


def summarize_series(series: str, root: Path, data_root: Path | None = None) -> dict:
    """The E-064 counts for one dev series, over its effective attempts."""
    root = Path(root)
    data_root = Path(data_root or root)
    records = devcheck._records(root, data_root, series)
    classify_mod.reclassify(records, data_root)
    total = {
        "series": series,
        "compaction_requests": 0,
        "finish_length": 0,
        "empty_content": 0,
        "in_format": 0,
        "carried": 0,
        "usable": 0,
        "reasoning_tokens": [],
        "records": [],
    }
    for record in devcheck._effective(records):
        path = transcript_path(data_root, record)
        if path is None or not (path.exists() or path.with_suffix("").exists()):
            raise FileNotFoundError(f"proxy log for {record.get('task')} not found: {path}")
        entries = {entry.get("request_id"): entry for entry in load_entries(path)}
        row = summarize_record(record, entries)
        total["records"].append(row)
        for key in (
            "compaction_requests",
            "finish_length",
            "empty_content",
            "in_format",
            "carried",
            "usable",
        ):
            total[key] += row[key]
        total["reasoning_tokens"].extend(row["reasoning_tokens"])
    total.update(_stats(total.pop("reasoning_tokens")))
    return total
