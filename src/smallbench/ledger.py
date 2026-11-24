"""GPU ledger (R16): append-only JSON lines in data/bench/gpu-ledger.jsonl.

A start line is written and fsynced before the server starts, its end line after
it stops. A start with no end counts as its reservation (reserve_minutes).
"""

from __future__ import annotations

import json
import os
import uuid
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LEDGER_PATH = REPO_ROOT / "data" / "bench" / "gpu-ledger.jsonl"
EXECUTOR_MODEL_FILE = REPO_ROOT / "docs" / "recon" / "executor-model.txt"


def _executor_model() -> str:
    return EXECUTOR_MODEL_FILE.read_text(encoding="utf-8").strip()


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _append(record: dict, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
        f.flush()
        os.fsync(f.fileno())


def _records(path: Path) -> list[dict]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def add(
    what: str, seconds: float, campaign: str | None = None, *, path: Path = LEDGER_PATH
) -> None:
    """Append one complete measured-use line."""
    _append(
        {
            "time": _now(),
            "kind": "add",
            "what": what,
            "campaign": campaign,
            "seconds": seconds,
            "executor_model": _executor_model(),
        },
        path,
    )


def start(
    what: str, reserve_minutes: float, campaign: str | None = None, *, path: Path = LEDGER_PATH
) -> str:
    """Write and fsync a start line; return its id."""
    start_id = uuid.uuid4().hex
    _append(
        {
            "time": _now(),
            "kind": "start",
            "id": start_id,
            "what": what,
            "campaign": campaign,
            "reserve_minutes": reserve_minutes,
            "executor_model": _executor_model(),
        },
        path,
    )
    return start_id


def end(start_id: str, seconds: float | None = None, *, path: Path = LEDGER_PATH) -> None:
    """Write the matching end line; seconds None means measured from the start line's time."""
    starts = (r for r in _records(path) if r["kind"] == "start" and r["id"] == start_id)
    started = next(starts, None)
    if started is None:
        raise ValueError(f"ledger: no start line with id {start_id}")
    if seconds is None:
        elapsed = datetime.now(UTC) - datetime.fromisoformat(started["time"])
        seconds = elapsed.total_seconds()
    _append(
        {
            "time": _now(),
            "kind": "end",
            "id": start_id,
            "seconds": seconds,
            "executor_model": _executor_model(),
        },
        path,
    )


def total_seconds(path: Path = LEDGER_PATH) -> float:
    """R16 total: adds, closed starts at their end's seconds, open starts at their reservation."""
    records = _records(path)
    ends = {r["id"]: r["seconds"] for r in records if r["kind"] == "end"}
    total = sum(r["seconds"] for r in records if r["kind"] == "add")
    for r in records:
        if r["kind"] == "start":
            total += ends.get(r["id"], r["reserve_minutes"] * 60.0)
    return total
