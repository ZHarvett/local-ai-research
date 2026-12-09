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
    what: str,
    seconds: float,
    campaign: str | None = None,
    *,
    path: Path = LEDGER_PATH,
    kind: str | None = None,
) -> None:
    """Append one complete measured-use line.

    ``kind`` is the Step 2 D26 kind (pilot, recon, ...); without it the line keeps the
    Step 1 shape exactly.
    """
    rec = {
        "time": _now(),
        "kind": "add" if kind is None else kind,
        "what": what,
        "campaign": campaign,
        "seconds": seconds,
        "executor_model": _executor_model(),
    }
    if kind is not None:
        rec["op"] = "add"
    _append(rec, path)


def start(
    what: str,
    reserve_minutes: float,
    campaign: str | None = None,
    *,
    path: Path = LEDGER_PATH,
    kind: str | None = None,
) -> str:
    """Write and fsync a start line; return its id."""
    start_id = uuid.uuid4().hex
    rec = {
        "time": _now(),
        "kind": "start" if kind is None else kind,
        "id": start_id,
        "what": what,
        "campaign": campaign,
        "reserve_minutes": reserve_minutes,
        "executor_model": _executor_model(),
    }
    if kind is not None:
        rec["op"] = "start"
    _append(rec, path)
    return start_id


def end(start_id: str, seconds: float | None = None, *, path: Path = LEDGER_PATH) -> None:
    """Write the matching end line; seconds None means measured from the start line's time."""
    starts = (r for r in _records(path) if _event(r) == "start" and r["id"] == start_id)
    started = next(starts, None)
    if started is None:
        raise ValueError(f"ledger: no start line with id {start_id}")
    if seconds is None:
        elapsed = datetime.now(UTC) - datetime.fromisoformat(started["time"])
        seconds = elapsed.total_seconds()
    rec = {
        "time": _now(),
        "kind": "end",
        "id": start_id,
        "seconds": seconds,
        "executor_model": _executor_model(),
    }
    if started.get("op") is not None:  # Step 2: every line carries its D26 kind
        rec["kind"] = started["kind"]
        rec["op"] = "end"
    _append(rec, path)


def _event(rec: dict) -> str:
    """The line type: "op" on Step 2 lines, the "kind" field on Step 1 lines."""
    return rec.get("op") or rec["kind"]


def _use_kind(rec: dict) -> str | None:
    return rec["kind"] if rec.get("op") is not None else None


def total_seconds(
    path: Path = LEDGER_PATH,
    *,
    counted: bool = False,
    kind: str | None = None,
    counted_kinds: list[str] | None = None,
) -> float:
    """R16 total: adds, closed starts at their end's seconds, open starts at their reservation.

    ``counted`` keeps only the D26 counted kinds (``counted_kinds``); ``kind`` keeps only one
    D26 kind. Both apply to Step 2 lines; a Step 1 line has no use kind and is never kept by
    either filter.
    """
    records = _records(path)
    ends = {r["id"]: r["seconds"] for r in records if _event(r) == "end"}
    total = 0.0
    for r in records:
        event = _event(r)
        use = _use_kind(r)
        if counted and use not in (counted_kinds or []):
            continue
        if kind is not None and use != kind:
            continue
        if event == "add":
            total += r["seconds"]
        elif event == "start":
            total += ends.get(r["id"], r["reserve_minutes"] * 60.0)
    return total


def kinds_seconds(path: Path = LEDGER_PATH) -> dict[str, float]:
    """Seconds per D26 kind (Step 2 lines only), with the same reservation rule as total."""
    records = _records(path)
    ends = {r["id"]: r["seconds"] for r in records if _event(r) == "end"}
    out: dict[str, float] = {}
    for r in records:
        use = _use_kind(r)
        if use is None:
            continue
        event = _event(r)
        if event == "add":
            out[use] = out.get(use, 0.0) + r["seconds"]
        elif event == "start":
            out[use] = out.get(use, 0.0) + ends.get(r["id"], r["reserve_minutes"] * 60.0)
    return out
