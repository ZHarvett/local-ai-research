"""The Step 2 run record (R22) and its checker (`smallbench step2 check-record`)."""

from __future__ import annotations

import hashlib
import json
import os
import re
import tomllib
from pathlib import Path

from effortctl.policy import Policy
from effortctl.turns import request_kind, turn_class

from .series import is_client_closed

SCHEMA = 2
ARMS = ("B", "E")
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
    "proxy",
    "ledger",
)
LIMITS = ("time-cap", "request-cap")
# dsh 0.2.1-rc.5's turn_end reason is an object; a reply at the token limit is this kind (E-054).
TOKEN_LIMIT_KIND = "max-tokens"
TIMESTAMPS = (
    "server_start",
    "server_ready",
    "container_ready",
    "agent_start",
    "agent_end",
    "evaluation_end",
)
STATUS_CLASSES = (
    "ok",
    "client-closed",
    "context_overflow",
    "configuration_error",
    "infrastructure",
    "other_error",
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
    "proxy_mode": str,
    "policy": (str, type(None)),
    "policy_sha256": (str, type(None)),
    "arms": dict,
    "mtp": (str, type(None)),
    "model_sha256": (str, type(None)),
    "server_sha256": (str, type(None)),
    "chat_template_sha256": (str, type(None)),
    "server_health_seconds": (int, float, type(None)),
    "requests": list,
    "dsh_usages": list,
    "request_totals": dict,
    "max_context_tokens": (int, type(None)),
    "turn_end_reason": (str, dict, type(None)),
    "compaction_events": int,
    "compaction_completed": int,
    "props": (dict, type(None)),
    "telemetry": dict,
    "cpu_outside_run": dict,
    "link_samples": list,
    "commit": str,
    "executor_model": str,
    "patch_sha256": (str, type(None)),
    "patch_bytes": (int, type(None)),
    "proxy_log_sha256": (str, type(None)),
    "ledger_id": (str, type(None)),
    "ledger_kind": str,
    "server_seconds": (int, float, type(None)),
    "image_id": (str, type(None)),
    "dsh_exit_code": (int, type(None)),
    "eval": (dict, type(None)),
    "run_dir": (str, type(None)),
    "recorded_utc": str,
}
_NAME_RE = re.compile(r"^(.+)__([BE])__(\d+)__a([12])\.json$")


def attempt_name(task: str, arm: str, index: int, attempt: int) -> str:
    return f"{task}__{arm}__{index}__a{attempt}"


def server_run_name(campaign: str, task: str, arm: str, index: int, attempt: int) -> str:
    """The server log directory's run id (T-234: it carries the campaign)."""
    return f"step2-{campaign}__{task}__{arm}__{index}__a{attempt}"


def find_server_run_dir(
    data_root: Path, campaign: str, task: str, arm: str, index: int, attempt: int
) -> Path:
    """An attempt's server log directory; a pre-T-234 run keeps the old name."""
    logs = Path(data_root) / "data/logs"
    new = logs / server_run_name(campaign, task, arm, index, attempt)
    if new.exists():
        return new
    old = logs / f"step2-{task}__{arm}__{index}__a{attempt}"
    return old if old.exists() else new


def next_attempt(runs_dir: Path, task: str, arm: str, index: int) -> int:
    used = set()
    for f in runs_dir.glob(f"{task}__{arm}__{index}__a*.json"):
        m = _NAME_RE.match(f.name)
        if m:
            used.add(int(m[4]))
    for n in (1, 2):
        if n not in used:
            return n
    raise FileExistsError(f"unit {task}/{arm}/{index} already has attempts 1 and 2")


def _campaign_series(data_root: Path, campaign: str) -> str | None:
    try:
        cfg = tomllib.loads(
            (Path(data_root) / "configs/bench/step2/series.toml").read_text(encoding="utf-8")
        )
    except (OSError, tomllib.TOMLDecodeError):
        return None
    for name, entry in cfg.items():
        if isinstance(entry, dict) and campaign in (entry.get("campaigns") or [name]):
            return name
    return None


def current_segment(runs_dir: Path, campaign: str) -> int:
    """The series' newest authorized segment; old records without one are segment 0 (T-247)."""
    runs_dir = Path(runs_dir)
    if len(runs_dir.parents) < 4:
        return 0
    data_root = runs_dir.parents[3]
    series = _campaign_series(data_root, campaign)
    if series is None:
        return 0
    path = data_root / "data/bench/cache/step2-series" / series / "status.json"
    try:
        status = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return 0
    segments = status.get("segments") or []
    return int(segments[-1]["index"]) if segments else 0


def write_record(runs_dir: Path, rec: dict) -> Path:
    name = attempt_name(rec["task"], rec["arm"], rec["index"], rec["attempt"])
    if "segment" not in rec:
        rec["segment"] = current_segment(runs_dir, rec.get("campaign") or "")
    path = runs_dir / f"{name}.json"
    runs_dir.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(json.dumps(rec, indent=1) + "\n")
        f.flush()
        os.fsync(f.fileno())
    return path


def load_log(path: Path) -> list[dict]:
    if not path.exists():
        return []
    text = path.read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def reasoning_text(entry: dict) -> str | None:
    """The reply's reasoning text from the proxy log entry, stream or non-stream."""
    body = entry.get("response_body")
    if isinstance(body, dict):
        message = (body.get("choices") or [{}])[0].get("message") or {}
        text = message.get("reasoning_content") or message.get("reasoning")
        return text or None
    if isinstance(body, list):
        parts = []
        for payload in body:
            try:
                obj = json.loads(payload)
            except (TypeError, ValueError):
                continue
            choices = obj.get("choices") or [{}]
            delta = (choices[0] or {}).get("delta") or {}
            text = delta.get("reasoning_content") or delta.get("reasoning")
            if text:
                parts.append(text)
        return "".join(parts) or None
    return None


def classify_upstream(status: int | None, body, kind: str | None) -> str:
    """R27's class for one upstream response."""
    if status is None or status == 502 or (status >= 500):
        return "infrastructure"
    if status == 400:
        text = body if isinstance(body, str) else json.dumps(body)
        lower = text.lower()
        if kind in ("main", "compaction") and (
            "reasoning" in lower or "chat template" in lower or "template" in lower
        ):
            return "configuration_error"
        if "context" in lower or ("prompt" in lower and "exceed" in lower):
            return "context_overflow"
        return "other_error"
    if 400 <= status < 500:
        return "other_error"
    return "ok"


def request_body(entry: dict) -> dict | None:
    """The chat body the proxy logged for this request, if any."""
    body = entry.get("request_body")
    if isinstance(body, dict):
        return body
    if isinstance(body, str) and body:
        try:
            value = json.loads(body)
        except ValueError:
            return None
        return value if isinstance(value, dict) else None
    return None


def classify_entry(entry: dict, policy: Policy | None) -> tuple[str | None, str | None]:
    """The request kind and turn class from the body (T-244); the log's values without one."""
    body = request_body(entry)
    if body is None:
        return entry.get("kind"), entry.get("turn_class")
    purpose = policy.compaction_purpose if policy is not None else "compaction"
    patterns = policy.error_res if policy is not None else ()
    return request_kind(body, purpose), turn_class(body, purpose, patterns)


def build_requests(entries: list[dict], policy: Policy | None = None) -> list[dict]:
    """R22: one record per proxied request, all fields paired by request_id."""
    out = []
    for e in entries:
        if not isinstance(e, dict) or not e.get("request_id"):
            continue
        timings = e.get("timings") or {}
        usage = e.get("usage") or {}
        status = e.get("upstream_status")
        kind, turn = classify_entry(e, policy)
        out.append(
            {
                "request_id": e["request_id"],
                "path": e.get("path"),
                "kind": kind,
                "turn_class": turn,
                "prompt_n": timings.get("prompt_n"),
                "cache_n": timings.get("cache_n"),
                "predicted_n": timings.get("predicted_n"),
                "prompt_ms": timings.get("prompt_ms"),
                "predicted_ms": timings.get("predicted_ms"),
                "usage": usage,
                "effort_field": e.get("effort_field"),
                "effort": e.get("effort"),
                "budget_field": e.get("budget_field"),
                "budget": e.get("budget"),
                "t_first_reasoning_delta": e.get("t_first_reasoning_delta"),
                "t_first_non_reasoning_delta": e.get("t_first_non_reasoning_delta"),
                "t_last_delta": e.get("t_last_delta"),
                "status": status,
                "status_class": (
                    "client-closed"
                    if is_client_closed(e)
                    else classify_upstream(status, e.get("response_body"), kind)
                ),
                "reasoning_tokens": None,
            }
        )
    return out


def reason_kind(value: object) -> str | None:
    """The kind of a turn_end reason: a string, a dict with a string "kind", or None."""
    if value is None:
        return None
    if isinstance(value, str):
        return value
    if isinstance(value, dict) and isinstance(value.get("kind"), str):
        return value["kind"]
    raise TypeError(f"turn_end_reason has an unexpected shape: {value!r}")


def check_record(rec: dict) -> list[str]:
    errors = []
    for key, typ in REQUIRED.items():
        if key not in rec:
            errors.append(f"missing field {key}")
        elif not isinstance(rec[key], typ):
            errors.append(f"field {key} has type {type(rec[key]).__name__}, want {typ}")
    if errors:
        return errors
    try:
        reason_kind(rec["turn_end_reason"])
    except TypeError as e:
        errors.append(f"turn_end_reason: {e}")
    if rec["schema"] != SCHEMA:
        errors.append(f"schema {rec['schema']} != {SCHEMA}")
    segment = rec.get("segment")
    if segment is not None and (
        not isinstance(segment, int) or isinstance(segment, bool) or segment < 0
    ):
        errors.append(f"field segment {segment!r} is not a non-negative int")
    if rec["arm"] not in ARMS:
        errors.append(f"arm {rec['arm']!r} not B or E")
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
        elif present != sorted(present, key=lambda s: s[:19]):
            errors.append("timestamps out of order")
        if rec["agent_seconds"] is None or rec["agent_seconds"] < 0:
            errors.append("a valid outcome needs agent_seconds >= 0")
        if rec["outcome"] == "resolved" and rec["limit_hit"] is not None:
            errors.append("a run that hit a D14 limit is unresolved (R8)")
    for r in rec["requests"]:
        for k in ("request_id", "status_class", "prompt_n", "cache_n"):
            if k not in r:
                errors.append(f"request missing {k}")
                break
        if r.get("status_class") not in STATUS_CLASSES:
            errors.append(f"request status_class {r.get('status_class')!r} unknown")
    if (
        rec["props"] is not None
        and rec["outcome"] != "infrastructure-error"
        and rec["props"].get("n_ctx_slot") != 65536
    ):
        errors.append("per-slot context != 65536 (D23/B10)")
    return errors


def check_dir(directory: Path) -> tuple[int, list[str]]:
    problems = []
    files = sorted(f for f in directory.glob("*.json") if _NAME_RE.match(f.name))
    for f in files:
        try:
            rec = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            problems.append(f"{f.name}: unreadable: {e}")
            continue
        problems += [f"{f.name}: {e}" for e in check_record(rec)]
    return (1 if problems else 0), problems


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
