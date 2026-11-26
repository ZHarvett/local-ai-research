"""The run record (S2): one file per attempt, never overwritten; docs/bench/run-record.md.

<task>__<arm>__<k>__a<n>.json under data/bench/runs/<campaign>/, n = 1 or 2 (D14). The
transcript and patch live beside the runs, gitignored, under data/bench/transcripts/
(D17: run records are public, transcripts and patches are not).
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path

SCHEMA = 1
OUTCOMES = ("resolved", "unresolved", "infrastructure-error")
INFRA_KINDS = (
    "image-load",
    "container",
    "server-health",
    "harness-start",
    "props-context",
    "link",
    "watchdog",
    "session-log",
)
LIMITS = ("time-cap", "request-cap")
TIMESTAMPS = (
    "server_start",
    "server_ready",
    "container_ready",
    "agent_start",
    "agent_end",
    "evaluation_end",
)
REQUIRED = {
    "schema": int,
    "campaign": str,
    "task": str,
    "arm": str,
    "index": int,
    "attempt": int,
    "block_position": (int, type(None)),
    "cap_minutes": (int, float),
    "overhead_minutes": (int, float),
    "timestamps": dict,
    "agent_seconds": (int, float, type(None)),
    "outcome": str,
    "infra_kind": (str, type(None)),
    "escalate": bool,
    "limit_hit": (str, type(None)),
    "requests": list,
    "request_totals": dict,
    "max_context_tokens": (int, type(None)),
    "props": (dict, type(None)),
    "telemetry": dict,
    "link_samples": list,
    "commit": str,
    "executor_model": str,
    "patch_sha256": (str, type(None)),
    "ledger_id": (str, type(None)),
    "server_seconds": (int, float, type(None)),
    "image_id": (str, type(None)),
    "dsh_exit_code": (int, type(None)),
    "eval": (dict, type(None)),
    "run_dir": (str, type(None)),
    "recorded_utc": str,
}
# E-024: every run from T-122 writes these; pre-T-122 records (pilot v1) lack them.
OPTIONAL = {
    "compaction_events": int,
    "compaction_completed": int,
    "max_prompt_eval_ms": (int, float, type(None)),
}
_NAME_RE = re.compile(r"^(.+)__([ST])__(\d+)__a([12])\.json$")


def check_record(rec: dict) -> list[str]:
    """Every schema rule; empty list = the record matches."""
    errors = []
    for key, typ in REQUIRED.items():
        if key not in rec:
            errors.append(f"missing field {key}")
        elif not isinstance(rec[key], typ):
            errors.append(f"field {key} has type {type(rec[key]).__name__}, want {typ}")
    for key, typ in OPTIONAL.items():
        if key in rec and not isinstance(rec[key], typ):
            errors.append(f"field {key} has type {type(rec[key]).__name__}, want {typ}")
    if errors:
        return errors
    if rec["schema"] != SCHEMA:
        errors.append(f"schema {rec['schema']} != {SCHEMA}")
    if rec["arm"] not in ("S", "T"):
        errors.append(f"arm {rec['arm']!r} not S or T")
    if rec["attempt"] not in (1, 2):
        errors.append(f"attempt {rec['attempt']} not 1 or 2")
    if rec["outcome"] not in OUTCOMES:
        errors.append(f"outcome {rec['outcome']!r} not in {OUTCOMES}")
    if rec["outcome"] == "infrastructure-error":
        if rec["infra_kind"] not in INFRA_KINDS:
            errors.append(f"infra_kind {rec['infra_kind']!r} not in {INFRA_KINDS}")
    elif rec["infra_kind"] is not None:
        errors.append("infra_kind set on a non-infrastructure outcome")
    if rec["limit_hit"] is not None and rec["limit_hit"] not in LIMITS:
        errors.append(f"limit_hit {rec['limit_hit']!r} not in {LIMITS}")
    ts = rec["timestamps"]
    for k in TIMESTAMPS:
        if k not in ts:
            errors.append(f"missing timestamp {k}")
    if rec["outcome"] != "infrastructure-error":
        present = [ts[k] for k in TIMESTAMPS if ts.get(k)]
        if len(present) != len(TIMESTAMPS):
            errors.append("a valid outcome needs all six R11 timestamps")
        elif present != sorted(present, key=lambda s: s[:19]):  # E-020: StartedAt has nanoseconds
            errors.append("timestamps out of order")
        if rec["agent_seconds"] is None or rec["agent_seconds"] < 0:
            errors.append("a valid outcome needs agent_seconds >= 0")
        if rec["outcome"] == "resolved" and rec["limit_hit"] is not None:
            errors.append("a run that hit a D14 limit is unresolved (R8)")
    for r in rec["requests"]:
        for k in ("prompt_n", "predicted_n", "prompt_ms", "predicted_ms", "time_ms"):
            if k not in r:
                errors.append(f"request missing {k}")
                break
    if (
        rec["props"] is not None
        and rec["outcome"] != "infrastructure-error"
        and rec["props"].get("n_ctx_slot") != 65536
    ):
        errors.append("per-slot context != 65536 (D10/B3)")
    return errors


def check_dir(directory: Path) -> tuple[int, list[str]]:
    """0 only if every record in the directory matches the schema."""
    problems = []
    files = sorted(directory.glob("*.json"))
    for f in files:
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            problems.append(f"{f.name}: unreadable: {e}")
            continue
        problems += [f"{f.name}: {e}" for e in check_record(rec)]
    return (1 if problems else 0), problems


def attempt_name(task: str, arm: str, index: int, attempt: int) -> str:
    return f"{task}__{arm}__{index}__a{attempt}"


def next_attempt(runs_dir: Path, task: str, arm: str, index: int) -> int:
    """The next free attempt number; a unit has at most 2 (D14). Never reuses a file."""
    used = set()
    for f in runs_dir.glob(f"{task}__{arm}__{index}__a*.json"):
        m = _NAME_RE.match(f.name)
        if m:
            used.add(int(m[4]))
    for n in (1, 2):
        if n not in used:
            return n
    raise FileExistsError(f"unit {task}/{arm}/{index} already has attempts 1 and 2")


def write_record(runs_dir: Path, rec: dict) -> Path:
    """One new file, never an existing one (shared rule 3, D14)."""
    name = attempt_name(rec["task"], rec["arm"], rec["index"], rec["attempt"])
    path = runs_dir / f"{name}.json"
    runs_dir.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(rec, indent=1) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return path
