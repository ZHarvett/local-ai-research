"""The Step 2 series runner (T-210): plan, run, status, set-scope and verify (D30, D35).

A series is a plan-ordered list of blocks. A block is one stop-request unit and one
pilot/scope unit: the 10 dev tasks one run each, or R27's 4 runs per Tier A task (2 per arm)
and 2 per Tier B task (1 per arm when the scope says so, R26). The runner owns R25's
budget checks, R26's pilot and pause threshold, R27's stops, watchdog, upstream classes,
crash recovery and R12's per-session link rule, plus R23 and R24 at every block boundary.

The module is standard-library only at import time, so ``scripts/step2-campaign.sh`` can
run ``status``, ``stop``, ``health`` and ``reset-stale`` with the system python3 and no uv.
"""

from __future__ import annotations

import contextlib
import hashlib
import json
import os
import platform
import random
import re
import subprocess
import threading
import time
import tomllib
import traceback
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from . import sessions

SEED = 20261208  # R27's arm-order coin
STATUSES = ("NOT-STARTED", "RUNNING", "STOPPED", "INTERIM", "COMPLETE", "ESCALATE", "BUDGET")
DECISION_RE = re.compile(r"^E-\d{3}$")
REASON_RE = re.compile(r"^[A-Za-z0-9_:.-]+$")
FROZEN = (
    "src/",
    "effortctl/",
    "scripts/",
    "configs/",
    "pyproject.toml",
    "uv.lock",
    "docs/recon/bench-commands.env",
)
# T-247: a change here redefines what is measured, so it needs a new campaign, not a segment.
PROTECTED = (
    "effortctl/policies/",
    "configs/bench/step2/arms.toml",
    "configs/bench/step2/server/",
    "configs/bench/step2/model.toml",
    "configs/bench/step2/series.toml",
)
# E-079: hashed into a rebaselineable field but T-247 protected, so never rebaselineable:
# a change after the newest segment needs authorize-change (or a new campaign), not an entry.
HASHED_NOT_REBASELINEABLE = ("effortctl/policies/",)
# E-079: only these R23 fields may follow a recorded segment, and only the paths each hashes.
REBASELINEABLE = {
    "effortctl_sha256": ("effortctl/src/",),
    "bench_commands_sha256": ("docs/recon/bench-commands.env",),
    "configs_step2_sha256": ("configs/bench/step2/",),
}
SERVER_CONFIG = "configs/bench/step2/server/qwen4-64k.toml"
MODEL_CONFIG = "configs/bench/step2/model.toml"
REPO_ROOT = Path(__file__).resolve().parents[3]
STATUS_LOCK = threading.Lock()


def _now() -> datetime:
    return datetime.now(UTC)


def checkout_root() -> Path:
    """The checkout whose code and configs are running (a lane worktree while developing)."""
    return REPO_ROOT


def main_checkout(root: Path = REPO_ROOT) -> Path:
    """The main checkout: the parent of the common git dir (rule 4), else the given root."""
    try:
        p = subprocess.run(
            ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
            cwd=root,
            capture_output=True,
            text=True,
            errors="replace",
            timeout=30,
        )
        if p.returncode == 0 and p.stdout.strip():
            return Path(p.stdout.strip()).parent
    except (OSError, subprocess.SubprocessError):
        pass
    return Path(root)


def _mtime_now() -> datetime:
    return datetime.now(UTC)


# --------------------------------------------------------------------------- configs


def load_series(code_root: Path) -> dict:
    data = tomllib.loads((Path(code_root) / "configs/bench/step2/series.toml").read_text())
    return {key: value for key, value in data.items() if isinstance(value, dict)}


def load_limits(code_root: Path) -> dict:
    return tomllib.loads((Path(code_root) / "configs/bench/step2/limits.toml").read_text())


def load_budget(code_root: Path) -> dict:
    from .budget import load_budget as _load

    return _load(Path(code_root) / "configs/bench/step2/budget.toml")


def load_manifest(code_root: Path, name: str) -> dict:
    return json.loads((Path(code_root) / "data/bench/sets" / f"{name}.json").read_text())


def runs_root(data_root: Path) -> Path:
    return Path(data_root) / "data/bench/runs"


def ledger_path(data_root: Path) -> Path:
    return Path(data_root) / "data/bench/gpu-ledger-step2.jsonl"


def plan_path(data_root: Path, campaign: str) -> Path:
    return runs_root(data_root) / campaign / "plan.json"


def scope_path(data_root: Path) -> Path:
    return runs_root(data_root) / "s2-measured" / "scope.json"


def reduced_path(data_root: Path) -> Path:
    return runs_root(data_root) / "s2-measured" / "scope-reduced.json"


def read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


# --------------------------------------------------------------------------- plans


def arm_order(position: int, runs_per_arm: int = 2) -> list[list]:
    """R27: (a, b, b, a), a is B when random.Random(20261208 + p).randrange(2) is 0."""
    a = "B" if random.Random(SEED + position).randrange(2) == 0 else "E"
    b = "E" if a == "B" else "B"
    if runs_per_arm == 1:
        return [[a, 0], [b, 0]]
    return [[a, 0], [b, 0], [b, 1], [a, 1]]


def _campaign_set(campaign: str) -> str:
    return campaign[3:] if campaign.startswith("s2-") else campaign


def build_campaign_plan(campaign: str, code_root: Path, pilot_cap: float | None = None) -> dict:
    manifest = load_manifest(code_root, _campaign_set(campaign))
    blocks = []
    for position, task in enumerate(manifest.get("tasks", [])):
        pilot = pilot_cap is not None and position < 8
        blocks.append(
            {
                "task": task["id"],
                "position": position,
                "campaign": campaign,
                "pilot": pilot,
                "cap_minutes": pilot_cap if pilot else None,
                "arm_order": arm_order(position, 2),
                "image": task.get("image"),
                "image_id": task.get("image_id"),
            }
        )
    return {"schema": 1, "campaign": campaign, "runs_per_arm": 2, "blocks": blocks}


def build_dev_plan(series: str, cfg: dict, code_root: Path, limits: dict) -> dict:
    manifest = load_manifest(code_root, Path(cfg["set"]).stem)
    cap = float(limits[cfg["cap_limits_key"]])
    arm = cfg["arms"][0]
    blocks = []
    for position, task in enumerate(manifest.get("tasks", [])):
        blocks.append(
            {
                "task": task["id"],
                "position": position,
                "campaign": series,
                "pilot": False,
                "cap_minutes": cap,
                "arm_order": [[arm, 0]],
                "runs_per_arm": int(cfg["runs_per_arm"]),
                "kind": cfg["kind"],
                "image": task.get("image"),
                "image_id": task.get("image_id"),
            }
        )
    return {"schema": 1, "series": series, "blocks": blocks}


def write_plan(series: str, *, code_root: Path, data_root: Path) -> list[Path]:
    cfg = load_series(code_root).get(series)
    if cfg is None:
        raise KeyError(f"unknown series {series!r}")
    limits = load_limits(code_root)
    if "campaigns" in cfg:
        pilot_cap = float(limits[cfg["pilot_cap_limits_key"]])
        written = []
        for index, campaign in enumerate(cfg["campaigns"]):
            cap = pilot_cap if index == 0 else None
            plan = build_campaign_plan(campaign, code_root, cap)
            path = plan_path(data_root, campaign)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
            written.append(path)
        return written
    plan = build_dev_plan(series, cfg, code_root, limits)
    path = sessions.state_dir(data_root, series) / "plan.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
    return [path]


def read_plan(series: str, cfg: dict, *, code_root: Path, data_root: Path) -> dict:
    if "campaigns" in cfg:
        campaigns = []
        for campaign in cfg["campaigns"]:
            plan = read_json(plan_path(data_root, campaign))
            if plan:
                campaigns.append(plan)
        if not campaigns:
            return {}
        blocks = [b for plan in campaigns for b in plan.get("blocks", [])]
        return {"schema": 1, "series": series, "campaigns": campaigns, "blocks": blocks}
    plan = read_json(sessions.state_dir(data_root, series) / "plan.json")
    if plan:
        return plan
    return build_dev_plan(series, cfg, code_root, load_limits(code_root))


def ensure_plan(series: str, cfg: dict, *, code_root: Path, data_root: Path) -> dict:
    plan = read_plan(series, cfg, code_root=code_root, data_root=data_root)
    if plan:
        return plan
    if "campaigns" in cfg:
        raise RuntimeError(
            f"{series} has no campaign plans; run `step2 series plan {series}` first"
        )
    write_plan(series, code_root=code_root, data_root=data_root)
    return read_plan(series, cfg, code_root=code_root, data_root=data_root)


# --------------------------------------------------------------------------- records


def attempt_files(data_root: Path, campaign: str) -> list[Path]:
    directory = runs_root(data_root) / campaign
    if not directory.exists():
        return []
    return sorted(directory.glob("*__*__*__a*.json"))


def load_records(data_root: Path, campaigns: list[str]) -> list[dict]:
    out = []
    for campaign in campaigns:
        for path in attempt_files(data_root, campaign):
            try:
                rec = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                continue
            _reclassify_client_closed(rec, data_root)
            out.append(rec)
    return out


# E-078: the old proxy logged a failed downstream write as this 502; T-252's proxy sets
# client_disconnected instead. Aiohttp writes this exact text from the server-side stream
# writer only (an upstream request-body failure is re-worded "Can not write request body").
CLIENT_CLOSED_TEXT = "upstream error: Cannot write to closing transport"
_CLIENT_CLOSED_LOGS: dict[tuple[str, int], set[str]] = {}


def is_client_closed(entry: dict) -> bool:
    """A proxy-log entry for a request whose downstream client closed (E-078)."""
    if entry.get("client_disconnected") is True:
        return True
    body = entry.get("response_body")
    return (
        entry.get("upstream_status") == 502
        and isinstance(body, str)
        and body.startswith(CLIENT_CLOSED_TEXT)
    )


def _client_closed_ids(data_root: Path, rec: dict) -> set[str]:
    """The request ids of an attempt whose proxy log records a client disconnect."""
    campaign = rec.get("campaign")
    if not campaign:
        return set()
    name = f"{rec.get('task')}__{rec.get('arm')}__{rec.get('index')}__a{rec.get('attempt')}"
    paths = (
        Path(data_root) / "data/bench/transcripts" / campaign / f"{name}.proxy.jsonl.zst",
        Path(data_root) / "data/bench/cache/runs" / campaign / name / "proxy.jsonl",
    )
    path = next((p for p in paths if p.exists()), None)
    if path is None:
        return set()
    try:
        key = (str(path), path.stat().st_mtime_ns)
    except OSError:
        return set()
    if key in _CLIENT_CLOSED_LOGS:
        return _CLIENT_CLOSED_LOGS[key]
    ids: set[str] = set()
    try:
        if path.suffix == ".zst":
            proc = subprocess.Popen(
                ["zstd", "-dc", str(path)], stdout=subprocess.PIPE, text=True, errors="replace"
            )
            assert proc.stdout is not None
            try:
                for line in proc.stdout:
                    _collect_client_closed(line, ids)
                proc.wait()
            finally:
                proc.stdout.close()
                if proc.poll() is None:
                    proc.kill()
        else:
            with path.open(encoding="utf-8") as handle:
                for line in handle:
                    _collect_client_closed(line, ids)
    except (OSError, ValueError):
        return set()
    _CLIENT_CLOSED_LOGS[key] = ids
    return ids


def _collect_client_closed(line: str, ids: set[str]) -> None:
    try:
        entry = json.loads(line)
    except ValueError:
        return
    if isinstance(entry, dict) and entry.get("request_id") and is_client_closed(entry):
        ids.add(entry["request_id"])


def _reclassify_client_closed(rec: dict, data_root: Path) -> None:
    """Apply E-078 to a record built before the fix, from the attempt's own proxy log."""
    requests = rec.get("requests") or []
    if not any(q.get("status_class") == "infrastructure" for q in requests):
        return
    ids = _client_closed_ids(data_root, rec)
    for request in requests:
        if request.get("request_id") in ids:
            request["status_class"] = "client-closed"


def is_infra_attempt(rec: dict) -> bool:
    """R27: an infrastructure error is the record's outcome or any 5xx on a main request."""
    if rec.get("outcome") == "infrastructure-error":
        return True
    for request in rec.get("requests", []):
        if (
            request.get("kind") in ("main", "compaction")
            and request.get("status_class") == "infrastructure"
        ):
            return True
    return False


def effective_attempt(attempts: list[dict]) -> dict | None:
    """E-078: the run that counts is the unit's first attempt that is not an infra error."""
    for attempt in attempts:
        if not is_infra_attempt(attempt):
            return attempt
    return None


def derive_settlement(
    blocks: list[dict], units: dict, tierb_r: int | None
) -> tuple[set, set, int, tuple | None]:
    """E-078: settled/excluded units and not-counted attempts from the records alone."""
    settled: set[tuple] = set()
    excluded: set[tuple] = set()
    not_counted = 0
    next_unit: tuple | None = None
    for block in blocks:
        for arm, index in units_of(block, tierb_r):
            unit = (block["task"], arm, index)
            attempts = units.get(unit, [])
            if effective_attempt(attempts) is not None:
                settled.add(unit)
                not_counted += len(attempts) - 1
            elif len(attempts) >= 2:
                excluded.add(unit)
            elif next_unit is None:
                next_unit = unit
    return settled, excluded, not_counted, next_unit


def derive_line(
    series: str, *, code_root: Path | None = None, data_root: Path | None = None
) -> str:
    """The read-only ``step2 series derive`` line (E-078)."""
    code_root = Path(code_root or checkout_root())
    data_root = Path(data_root or main_checkout(code_root))
    cfg = load_series(code_root)[series]
    plan = read_plan(series, cfg, code_root=code_root, data_root=data_root)
    blocks = _session_blocks(series, cfg, plan, data_root)
    tierb_r = scope_tierb_runs(data_root, cfg) if "campaigns" in cfg else None
    units = units_map(load_records(data_root, campaigns_of(cfg, series)))
    settled, excluded, not_counted, next_unit = derive_settlement(blocks, units, tierb_r)
    next_text = "/".join(str(part) for part in next_unit) if next_unit else "-"
    return (
        f"DERIVED settled={len(settled)} excluded={len(excluded)} "
        f"not_counted={not_counted} next={next_text}"
    )


def has_configuration_error(rec: dict) -> bool:
    return any(
        r.get("kind") in ("main", "compaction") and r.get("status_class") == "configuration_error"
        for r in rec.get("requests", [])
    )


def unit_settled(attempts: list[dict], excluded_units: list, unit: tuple) -> bool:
    if effective_attempt(attempts) is not None:
        return True
    if len(attempts) >= 2:
        return True
    return list(unit) in excluded_units


def units_of(block: dict, tierb_runs_per_arm: int | None = None) -> list[list]:
    units = [list(u) for u in block.get("arm_order") or []]
    if block.get("campaign") == "s2-tierb" and tierb_runs_per_arm is not None:
        return units[: 2 * int(tierb_runs_per_arm)]
    return units


def units_map(records: list[dict]) -> dict[tuple, list[dict]]:
    units: dict[tuple, list[dict]] = {}
    for rec in records:
        units.setdefault((rec["task"], rec["arm"], rec["index"]), []).append(rec)
    return units


def block_complete(block: dict, units: dict, excluded_units: list, tierb_r: int | None) -> bool:
    for arm, index in units_of(block, tierb_r):
        unit = (block["task"], arm, index)
        if not unit_settled(units.get(unit, []), excluded_units, unit):
            return False
    return True


# --------------------------------------------------------------------------- scope


def scope_tierb_runs(data_root: Path, cfg: dict) -> int:
    scope = read_json(scope_path(data_root))
    if scope and scope.get("tierb_runs_per_arm") is not None:
        return int(scope["tierb_runs_per_arm"])
    return int(cfg.get("tierb_runs_per_arm_default", 2))


def in_scope_blocks(series: str, cfg: dict, plan: dict, data_root: Path) -> list[dict]:
    reduced = read_json(reduced_path(data_root))
    if reduced:
        wanted = reduced.get("blocks") or {}
        out = []
        for block in plan.get("blocks", []):
            ids = wanted.get(block["campaign"], [])
            if block["task"] in ids:
                out.append(block)
        return out
    if "campaigns" in cfg:
        scope = read_json(scope_path(data_root))
        if not scope:
            pilot_n = int(cfg.get("pilot_blocks", 8))
            first = candidate_campaign(cfg, 0)
            milestone = [b for b in plan.get("blocks", []) if b["campaign"] == first]
            return milestone[:pilot_n]
        return list(plan.get("blocks", []))
    return list(plan.get("blocks", []))


def candidate_campaign(cfg: dict, index: int) -> str:
    return cfg["campaigns"][index]


def scope_count(series: str, cfg: dict, plan: dict, data_root: Path) -> int:
    reduced = read_json(reduced_path(data_root))
    if reduced:
        return sum(len(ids) for ids in (reduced.get("blocks") or {}).values())
    if "campaigns" in cfg:
        scope = read_json(scope_path(data_root))
        if not scope:
            return int(cfg.get("pilot_blocks", 8))
        if plan.get("blocks"):
            return len(plan["blocks"])
        total = len(load_manifest_probe(cfg, 0, data_root))
        total += len(load_manifest_probe(cfg, 1, data_root)) if len(cfg["campaigns"]) > 1 else 0
        return total
    return len(plan.get("blocks", [])) or 10


def load_manifest_probe(cfg: dict, index: int, data_root: Path) -> list:
    """Best-effort task count for the status line before T-220 writes the plans."""
    try:
        campaign = cfg["campaigns"][index]
        name = _campaign_set(campaign)
        path = Path(data_root) / "data/bench/sets" / f"{name}.json"
        return json.loads(path.read_text(encoding="utf-8")).get("tasks", [])
    except (OSError, KeyError, IndexError, json.JSONDecodeError):
        return []


# --------------------------------------------------------------------------- status


def ledger_hours(data_root: Path, counted_kinds: list[str]) -> tuple[float, float]:
    from .. import ledger

    path = ledger_path(data_root)
    if not path.exists():
        return 0.0, 0.0
    total = ledger.total_seconds(path)
    counted = ledger.total_seconds(path, counted=True, counted_kinds=list(counted_kinds))
    return counted / 3600.0, max(0.0, (total - counted) / 3600.0)


def campaigns_of(cfg: dict, series: str) -> list[str]:
    return list(cfg["campaigns"]) if "campaigns" in cfg else [series]


def status_line(
    series: str, *, code_root: Path | None = None, data_root: Path | None = None
) -> str:
    """One line, exactly the D35/S1 format; raises KeyError for an unknown series."""
    code_root = Path(code_root or checkout_root())
    data_root = Path(data_root or main_checkout(code_root))
    cfg = load_series(code_root)[series]
    plan = read_plan(series, cfg, code_root=code_root, data_root=data_root)
    blocks = in_scope_blocks(series, cfg, plan, data_root)
    tierb_r = scope_tierb_runs(data_root, cfg) if "campaigns" in cfg else None
    records = load_records(data_root, campaigns_of(cfg, series))
    units = units_map(records)
    status = read_json(sessions.status_path(data_root, series))
    excluded_units = status.get("excluded_units", [])
    done = sum(block_complete(b, units, excluded_units, tierb_r) for b in blocks)
    excluded = 0
    for block in blocks:
        for arm, index in units_of(block, tierb_r):
            unit = (block["task"], arm, index)
            attempts = units.get(unit, [])
            if effective_attempt(attempts) is None and unit_settled(attempts, excluded_units, unit):
                excluded += 1
    state = status.get("status", "NOT-STARTED")
    reason = status.get("reason") or "none"
    if state in ("NOT-STARTED", "RUNNING"):
        reason = "none"
    counted, uncounted = ledger_hours(data_root, load_budget(code_root)["counted"])
    segments = segments_of(status)
    suffix = f" segments={len(segments) + 1}" if segments else ""
    entries = identity_entries(status)
    identity = ""
    if entries:
        identity = " identity=" + ";".join(
            f"{entry['index']}:{entry['decision']}:"
            + ",".join(f"{field}={value}" for field, value in (entry.get("values") or {}).items())
            for entry in entries
        )
    return (
        f"STEP2 {series} {state} blocks={done}/{scope_count(series, cfg, plan, data_root)} "
        f"runs={len(records)} excluded={excluded} counted_hours={counted:.2f} "
        f"uncounted_hours={uncounted:.2f} reason={reason}{identity}{suffix}"
    )


# --------------------------------------------------------------------------- R24 and R23


def _git(root: Path, args: list[str]) -> str:
    p = subprocess.run(
        ["git", *args], cwd=root, capture_output=True, text=True, errors="replace", timeout=60
    )
    return p.stdout.strip() if p.returncode == 0 else ""


def _frozen(path: str) -> bool:
    return any(path == f or path.startswith(f) for f in FROZEN)


def _protected(path: str) -> bool:
    return any(path == p or path.startswith(p) for p in PROTECTED)


def segments_of(status: dict) -> list[dict]:
    """The authorized segments; segment 0 is the first session's own baseline."""
    return list(status.get("segments") or [])


def r24_baseline(status: dict) -> str | None:
    """R24 compares with the newest segment's to-commit, else the first session's commit."""
    segments = segments_of(status)
    return segments[-1].get("to_commit") if segments else status.get("first_commit")


def authorize_change(
    series: str,
    decision: str,
    *,
    code_root: Path | None = None,
    data_root: Path | None = None,
    git=None,
) -> dict:
    """T-247: append an R24 segment under a recorded decision (E-070)."""
    code_root = Path(code_root or checkout_root())
    data_root = Path(data_root or main_checkout(code_root))
    git = git or (lambda args: _git(data_root, args))
    if series not in load_series(code_root):
        raise KeyError(f"unknown series {series!r}")
    if not DECISION_RE.match(decision or ""):
        raise ValueError(f"decision id {decision!r} must have the form E-NNN")
    status = sessions.read_status(data_root, series)
    baseline = r24_baseline(status)
    if not baseline:
        raise ValueError(f"{series} has had no first session")
    decisions_path = Path(code_root) / "docs/decisions.md"
    try:
        decisions = decisions_path.read_text(encoding="utf-8")
    except OSError:
        decisions = ""
    if not re.search(rf"(?m)^## DECISION {re.escape(decision)}\b", decisions):
        raise ValueError(f"{decision} is not a recorded decision in docs/decisions.md")
    if git(["status", "--porcelain"]).strip():
        raise ValueError("the tree is not clean")
    changed = [line.strip() for line in git(["diff", "--name-only", baseline, "HEAD"]).splitlines()]
    frozen_changed = [path for path in changed if path and _frozen(path)]
    protected = [path for path in frozen_changed if _protected(path)]
    if protected:
        raise ValueError(
            "protected frozen paths changed since the baseline: "
            + ", ".join(protected)
            + "; such a change needs a new campaign, not a segment"
        )
    head = git(["rev-parse", "HEAD"]).strip()
    if not head:
        raise ValueError("cannot read HEAD")
    segments = segments_of(status)
    index = int(segments[-1]["index"]) + 1 if segments else 1
    segment = {
        "index": index,
        "from_commit": baseline,
        "to_commit": head,
        "decision": decision,
        "paths": frozen_changed,
        "at_utc": _now().isoformat(timespec="seconds"),
    }
    sessions.write_status(data_root, series, segments=[*segments, segment])
    return segment


def identity_entries(status: dict) -> list[dict]:
    """E-079: the decision-gated R23 entries in the series state, oldest first."""
    return list(status.get("identity_entries") or [])


def rebaselineable_fields(segments: list[dict]) -> list[str]:
    """The R23 fields whose hashed path a recorded segment changed."""
    changed = [path for segment in segments for path in segment.get("paths") or []]
    return [
        field
        for field, prefixes in REBASELINEABLE.items()
        if any(_rebaseline_path(path, prefixes) for path in changed)
    ]


def _rebaseline_path(path: str, prefixes=()) -> bool:
    """Whether a path is hashed by one of the rebaselineable R23 fields."""
    prefixes = prefixes or [
        prefix
        for group in (*REBASELINEABLE.values(), HASHED_NOT_REBASELINEABLE)
        for prefix in group
    ]
    return any(path == prefix or path.startswith(prefix) for prefix in prefixes)


def expected_identity(baseline: dict, status: dict) -> dict:
    """Each field's newest identity entry, else the baseline value (E-079, R23)."""
    expected = dict(baseline)
    for entry in identity_entries(status):
        expected.update(entry.get("values") or {})
    return expected


def rebaseline_identity(
    series: str,
    decision: str,
    *,
    code_root: Path | None = None,
    data_root: Path | None = None,
    dry_run: bool = False,
    git=None,
    current: dict | None = None,
) -> str:
    """E-079: record the current code hashes for the paths a recorded segment changed."""
    code_root = Path(code_root or checkout_root())
    data_root = Path(data_root or main_checkout(code_root))
    git = git or (lambda args: _git(data_root, args))
    if series not in load_series(code_root):
        raise KeyError(f"unknown series {series!r}")
    if not DECISION_RE.match(decision or ""):
        raise ValueError(f"decision id {decision!r} must have the form E-NNN")
    status = sessions.read_status(data_root, series)
    segments = segments_of(status)
    if not segments:
        raise ValueError(f"{series} has no authorized segment")
    decisions_path = Path(code_root) / "docs/decisions.md"
    try:
        decisions = decisions_path.read_text(encoding="utf-8")
    except OSError:
        decisions = ""
    if not re.search(rf"(?m)^## DECISION {re.escape(decision)}\b", decisions):
        raise ValueError(f"{decision} is not a recorded decision in docs/decisions.md")
    if git(["status", "--porcelain"]).strip():
        raise ValueError("the tree is not clean")
    since = r24_baseline(status)
    if since:
        changed_since = git(["diff", "--name-only", since, "HEAD"]).splitlines()
        unrecorded = [path for path in changed_since if path and _rebaseline_path(path)]
        if unrecorded:
            raise ValueError(
                "a path hashed by a rebaselineable field changed after the newest segment: "
                + ", ".join(unrecorded)
                + "; run authorize-change first"
            )
    fields = rebaselineable_fields(segments)
    if not fields:
        raise ValueError("no recorded segment changed a rebaselineable path")
    baseline_path = data_root / "data/bench/env/step2-baseline.json"
    if not baseline_path.exists():
        raise ValueError("data/bench/env/step2-baseline.json is missing")
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    current = current or collect_identity(data_root, full=True)
    others = [
        diff
        for diff in identity_diffs(expected_identity(baseline, status), current, full=True)
        if diff not in fields
    ]
    if others:
        raise ValueError("R23 differs outside the recorded segments: " + ", ".join(others))
    line = f"IDENTITY-REBASELINE {series} {decision} fields={','.join(fields)}"
    if dry_run:
        return line
    entries = identity_entries(status)
    index = int(entries[-1]["index"]) + 1 if entries else 1
    entry = {
        "index": index,
        "decision": decision,
        "fields": fields,
        "values": {field: current.get(field) for field in fields},
        "at_utc": _now().isoformat(timespec="seconds"),
    }
    sessions.write_status(data_root, series, identity_entries=[*entries, entry])
    return line


def r24_reason(root: Path, baseline: str | None, *, git=None) -> str | None:
    """R24: no uncommitted and no committed change under the frozen paths since the baseline."""
    git = git or (lambda args: _git(root, args))
    for line in git(["status", "--porcelain"]).splitlines():
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if _frozen(path):
            return f"R24 uncommitted change under frozen path: {path}"
    if baseline:
        for path in git(["diff", "--name-only", baseline, "HEAD"]).splitlines():
            if _frozen(path):
                return f"R24 committed change since the baseline commit: {path}"
    return None


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as handle:
        while chunk := handle.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def _sha256_tree(root: Path) -> str:
    h = hashlib.sha256()
    for path in sorted(p for p in Path(root).rglob("*") if p.is_file()):
        h.update(str(path.relative_to(root)).encode() + b"\0")
        h.update(_sha256_file(path).encode() + b"\n")
    return h.hexdigest()


def _run_text(argv: list[str]) -> str | None:
    try:
        p = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=120)
    except (OSError, subprocess.SubprocessError):
        return None
    return (p.stdout or p.stderr).strip() if p.returncode == 0 or p.stdout else None


def _libcudart(binary: Path) -> Path | None:
    out = _run_text(["ldd", str(binary)])
    if not out:
        return None
    match = re.search(r"libggml-cuda\.so\S*\s+=>\s+(\S+)", out)
    if not match:
        return None
    out = _run_text(["ldd", match[1]])
    if not out:
        return None
    match = re.search(r"libcudart\.so\S*\s+=>\s+(\S+)", out)
    return Path(match[1]).resolve() if match else None


def _model_entries(root: Path, model_cfg: dict, *, full: bool) -> list[dict]:
    entries = list(model_cfg.get("files", []))
    out = []
    for entry in entries:
        path = Path(root) / entry["path"]
        record = {"path": entry["path"], "sha256": None}
        try:
            st = path.stat()
            record.update({"bytes": st.st_size, "mtime_ns": st.st_mtime_ns, "inode": st.st_ino})
            if full:
                record["sha256"] = _sha256_file(path)
        except OSError:
            record.update({"bytes": None, "mtime_ns": None, "inode": None})
        out.append(record)
    return out


def _banner_cuda_version(text: str) -> str | None:
    # Newer drivers print "CUDA UMD Version:", older ones "CUDA Version:" (E-075).
    match = re.search(r"CUDA (?:UMD )?Version:\s*([0-9.]+)", text)
    return match[1] if match else None


def collect_identity(root: Path, *, full: bool = True, run=None) -> dict:
    """Every R23 value, from the files as they are now (T-220 writes the baseline)."""
    root = Path(root)
    run = run or _run_text
    server = tomllib.loads((root / SERVER_CONFIG).read_text(encoding="utf-8"))
    model_cfg = tomllib.loads((root / MODEL_CONFIG).read_text(encoding="utf-8"))
    harness = tomllib.loads((root / "configs/harness.toml").read_text(encoding="utf-8"))
    binary = Path(server.get("binary") or "")
    nvidia = run(["nvidia-smi"]) or ""
    nvcc = run(["nvcc", "--version"]) or ""
    nvcc_release = re.search(r"release\s+([0-9.]+)", nvcc)
    docker = run(["docker", "version", "--format", "{{.Server.Version}}"]) or ""
    cudart = _libcudart(binary) if binary.exists() else None
    try:
        lockfile = root / harness["install"]["lockfile"]
        lock_sha = _sha256_file(lockfile)
    except (OSError, KeyError):
        lock_sha = None
    return {
        "captured_utc": _now().isoformat(timespec="seconds"),
        "kernel": platform.release(),
        "nvidia_driver": (
            run(["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"]) or None
        ),
        "driver_cuda_version": _banner_cuda_version(nvidia),
        "nvcc_version": nvcc_release[1] if nvcc_release else None,
        "docker_version": docker or None,
        "libcudart_sha256": _sha256_file(cudart) if cudart and cudart.exists() else None,
        "libcudart_path": str(cudart) if cudart else None,
        "llama_server_sha256": _sha256_file(binary) if binary.exists() else None,
        "llama_server_path": str(binary),
        "model_files": _model_entries(root, model_cfg, full=full),
        "dsh_lockfile_sha256": lock_sha,
        "dsh_tree_sha256": _sha256_tree(root / "third_party/node")
        if (root / "third_party/node").exists()
        else None,
        "node_runtime_sha256": _sha256_file(root / "third_party/node-runtime/bin/node")
        if (root / "third_party/node-runtime/bin/node").exists()
        else None,
        "effortctl_sha256": _sha256_tree(root / "effortctl/src")
        + _sha256_tree(root / "effortctl/policies")
        if (root / "effortctl/src").exists()
        else None,
        "bench_commands_sha256": _sha256_file(root / "docs/recon/bench-commands.env")
        if (root / "docs/recon/bench-commands.env").exists()
        else None,
        "configs_step2_sha256": _sha256_tree(root / "configs/bench/step2")
        if (root / "configs/bench/step2").exists()
        else None,
    }


SCALAR_IDENTITY = (
    "kernel",
    "nvidia_driver",
    "driver_cuda_version",
    "nvcc_version",
    "docker_version",
    "libcudart_sha256",
    "llama_server_sha256",
    "dsh_lockfile_sha256",
    "dsh_tree_sha256",
    "node_runtime_sha256",
    "effortctl_sha256",
    "bench_commands_sha256",
    "configs_step2_sha256",
)


def identity_diffs(baseline: dict, current: dict, *, full: bool) -> list[str]:
    diffs = [key for key in SCALAR_IDENTITY if baseline.get(key) != current.get(key)]
    old = {e["path"]: e for e in baseline.get("model_files", [])}
    new = {e["path"]: e for e in current.get("model_files", [])}
    if set(old) != set(new):
        diffs.append("model_files")
        return diffs
    for path, entry in new.items():
        if full:
            if old[path].get("sha256") != entry.get("sha256"):
                diffs.append(f"model {path}")
        elif any(old[path].get(key) != entry.get(key) for key in ("bytes", "mtime_ns", "inode")):
            diffs.append(f"model {path} (size, mtime, inode)")
    return diffs


def identity_check(
    root: Path, *, full: bool, baseline_path: Path | None = None, run=None
) -> tuple[bool, str]:
    """R23 comparison; an absent baseline is recorded for dev series and refused for measured."""
    baseline_path = Path(baseline_path or Path(root) / "data/bench/env/step2-baseline.json")
    if not baseline_path.exists():
        return True, "absent"
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    current = collect_identity(root, full=full, run=run)
    diffs = identity_diffs(baseline, current, full=full)
    return (not diffs), ("match" if not diffs else "differs: " + ", ".join(diffs))


# --------------------------------------------------------------------------- set-scope


def _cap_candidates(code_root: Path) -> list[float]:
    return [float(c) for c in load_limits(code_root)["cap_candidates"]]


def set_scope(
    series: str,
    *,
    cap_minutes: float | None = None,
    tierb_runs_per_arm: int | None = None,
    rule: str | None = None,
    decision: str | None = None,
    reduce_to_done: bool = False,
    code_root: Path | None = None,
    data_root: Path | None = None,
) -> dict:
    """S1: the single write of scope.json, or scope-reduced.json under a decision."""
    code_root = Path(code_root or checkout_root())
    data_root = Path(data_root or main_checkout(code_root))
    if series != "s2-measured":
        raise ValueError("set-scope is defined for s2-measured only")
    if reduce_to_done:
        return _reduce_to_done(decision, code_root=code_root, data_root=data_root)
    if read_json(scope_path(data_root)):
        raise ValueError("scope.json already exists (written once)")
    if cap_minutes is None or float(cap_minutes) not in _cap_candidates(code_root):
        raise ValueError(f"cap {cap_minutes!r} is not one of the cap candidates")
    if tierb_runs_per_arm is None or int(tierb_runs_per_arm) not in (1, 2):
        raise ValueError("tierb-runs-per-arm must be 1 or 2")
    if bool(rule) == bool(decision):
        raise ValueError("give exactly one of --rule R26 or --decision E-NNN")
    if decision is not None and not DECISION_RE.match(decision):
        raise ValueError(f"decision id {decision!r} must have the form E-NNN")
    if rule is not None:
        if rule != "R26":
            raise ValueError(f"unknown rule {rule!r}")
        pilot = read_json(Path(data_root) / "data/bench/analysis/s2-pilot.json")
        if pilot.get("verdict") != "SET":
            raise ValueError("R26: s2-pilot.json does not say SET")
        if float(pilot.get("cap_minutes") or -1) != float(cap_minutes):
            raise ValueError("R26: the pilot's cap_minutes differs")
        if int(pilot.get("tierb_runs_per_arm") or 0) != int(tierb_runs_per_arm):
            raise ValueError("R26: the pilot's tierb_runs_per_arm differs")
    scope = {
        "campaign": "s2-measured",
        "cap_minutes": float(cap_minutes),
        "tierb_runs_per_arm": int(tierb_runs_per_arm),
        "rule": rule,
        "decision": decision,
        "set_utc": _now().isoformat(timespec="seconds"),
    }
    path = scope_path(data_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(scope, indent=1) + "\n", encoding="utf-8")
    status = read_json(sessions.status_path(data_root, series))
    if status.get("status") == "INTERIM":
        sessions.write_status(data_root, series, status="STOPPED")
    return scope


def _reduce_to_done(decision: str | None, *, code_root: Path, data_root: Path) -> dict:
    if decision is None or not DECISION_RE.match(decision):
        raise ValueError("--reduce-to-done needs --decision E-NNN")
    status = read_json(sessions.status_path(data_root, "s2-measured"))
    if status.get("status") not in ("BUDGET", "STOPPED"):
        raise ValueError("--reduce-to-done is allowed only when the status is BUDGET or STOPPED")
    cfg = load_series(code_root)["s2-measured"]
    plan = read_plan("s2-measured", cfg, code_root=code_root, data_root=data_root)
    blocks = in_scope_blocks("s2-measured", cfg, plan, data_root)
    tierb_r = scope_tierb_runs(data_root, cfg)
    records = load_records(data_root, campaigns_of(cfg, "s2-measured"))
    units = units_map(records)
    excluded = [list(u) for u in status.get("excluded_units", [])]
    complete: dict[str, list[str]] = {campaign: [] for campaign in cfg["campaigns"]}
    for block in blocks:
        if block_complete(block, units, excluded, tierb_r):
            complete.setdefault(block["campaign"], []).append(block["task"])
            continue
        done = [
            (arm, index)
            for arm, index in units_of(block, tierb_r)
            if unit_settled(
                units.get((block["task"], arm, index), []),
                excluded,
                (block["task"], arm, index),
            )
        ]
        if not done:
            continue
        for arm, index in units_of(block, tierb_r):
            unit = [block["task"], arm, index]
            if (
                not unit_settled(units.get(tuple(unit), []), excluded, tuple(unit))
                and unit not in excluded
            ):
                excluded.append(unit)
    reduced = {
        "campaign": "s2-measured",
        "decision": decision,
        "blocks": complete,
        "set_utc": _now().isoformat(timespec="seconds"),
    }
    path = reduced_path(data_root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(reduced, indent=1) + "\n", encoding="utf-8")
    sessions.write_status(
        data_root,
        "s2-measured",
        status="COMPLETE",
        reason="complete",
        excluded_units=excluded,
        excluded_decision=decision,
    )
    return reduced


# --------------------------------------------------------------------------- verify


def verify(series: str, *, code_root: Path | None = None, data_root: Path | None = None):
    code_root = Path(code_root or checkout_root())
    data_root = Path(data_root or main_checkout(code_root))
    cfg = load_series(code_root)[series]
    status = read_json(sessions.status_path(data_root, series))
    if status.get("status") != "COMPLETE":
        return 1, [f"STEP2 {series} status is not COMPLETE"]
    plan = read_plan(series, cfg, code_root=code_root, data_root=data_root)
    blocks = in_scope_blocks(series, cfg, plan, data_root)
    tierb_r = scope_tierb_runs(data_root, cfg) if "campaigns" in cfg else None
    records = load_records(data_root, campaigns_of(cfg, series))
    units = units_map(records)
    excluded = status.get("excluded_units", [])
    from .record import check_record

    problems = []
    for block in blocks:
        for arm, index in units_of(block, tierb_r):
            unit = (block["task"], arm, index)
            attempts = units.get(unit, [])
            effective = effective_attempt(attempts)
            if effective is not None:
                for error in check_record(effective):
                    problems.append(f"{block['task']}/{arm}/{index}: {error}")
            elif not unit_settled(attempts, excluded, unit):
                problems.append(f"{block['task']}/{arm}/{index}: no valid record or R17 exclusion")
    return (1 if problems else 0), problems


# --------------------------------------------------------------------------- session run


@dataclass
class Deps:
    data_root: Path = REPO_ROOT
    code_root: Path = REPO_ROOT
    clock: object = _now
    sleep: object = time.sleep
    executor: object = None
    process_problems: object = None
    preflight: object = None
    identity: object = None
    git: object = None
    link_sampler: object = None
    sunshine: object = None
    watchdog_factory: object = None
    heartbeat_interval_s: float = 30.0
    quiet_mean: float | None = None
    uv: str | None = None
    log_path: str | None = None
    series: str | None = None
    limits: dict = field(default_factory=dict)
    budget: dict = field(default_factory=dict)

    def __post_init__(self):
        if not self.limits:
            self.limits = load_limits(self.code_root)
        if not self.budget:
            self.budget = load_budget(self.code_root)
        if self.identity is None:
            self.identity = lambda full: compare_identity(
                self.data_root, full=full, series=self.series
            )
        if self.git is None:
            self.git = lambda args: _git(self.data_root, args)
        if self.sunshine is None:
            self.sunshine = sessions.sunshine_facts
        if self.process_problems is None:
            self.process_problems = _real_process_problems
        if self.preflight is None:
            self.preflight = _real_preflight


def _ancestor_pids() -> set[int]:
    """This process and every ancestor up to PID 1, read from /proc/<pid>/stat."""
    pids = set()
    pid = os.getpid()
    while pid > 0 and pid not in pids:
        pids.add(pid)
        try:
            stat = Path(f"/proc/{pid}/stat").read_text(encoding="utf-8")
            pid = int(stat.rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return pids


def _real_process_problems() -> list[str]:
    """No other session, admission job, llama-server or proxy may be running."""
    out = []
    own = _ancestor_pids()
    for pattern, label, exact in (
        ("smallbench step2 series run", "another session", False),
        ("smallbench admit run", "an admission job", False),
        ("llama-server", "a llama-server", True),
        ("effortctl serve", "an effortctl proxy", False),
    ):
        p = subprocess.run(
            ["pgrep", "-x" if exact else "-f", pattern],
            capture_output=True,
            text=True,
            errors="replace",
        )
        pids = {int(raw) for raw in p.stdout.split() if raw.isdigit()} - own
        if pids:
            out.append(label)
    return out


def _real_preflight() -> None:
    """T-209's shared GPU pre-flight: idle link, storage, leftover, locks and the Tier B wait."""
    from . import preflight as preflight_mod

    with preflight_mod.preflight():
        pass


def compare_identity(
    root: Path, *, full: bool, series: str | None = None
) -> tuple[bool, str, dict]:
    """R23 once: collect the current values, then compare with the expected identity."""
    current = collect_identity(root, full=full)
    baseline_path = Path(root) / "data/bench/env/step2-baseline.json"
    if not baseline_path.exists():
        return True, "absent", current
    baseline = json.loads(baseline_path.read_text(encoding="utf-8"))
    if series:
        baseline = expected_identity(baseline, sessions.read_status(Path(root), series))
    diffs = identity_diffs(baseline, current, full=full)
    return (not diffs), ("match" if not diffs else "differs: " + ", ".join(diffs)), current


class _Stop(Exception):
    def __init__(self, status: str, reason: str, *, branch=None, unit=None, attempt=None):
        super().__init__(reason)
        self.status = status
        self.reason = reason
        self.branch = branch or reason
        self.unit = unit
        self.attempt = attempt


def _stop_line(series: str, status: str, reason: str, branch: str, unit, attempt) -> str:
    """One session-log line per stop, so a recurrence names its branch (T-245, E-067)."""
    unit_text = "/".join(str(part) for part in unit) if unit else "-"
    return (
        f"SESSION-STOP series={series} status={status} reason={reason} branch={branch} "
        f"unit={unit_text} attempt={attempt if attempt is not None else '-'}"
    )


def _write_status(deps: Deps, series: str, **fields) -> dict:
    with STATUS_LOCK:
        return sessions.write_status(deps.data_root, series, **fields)


def _session_gpu_seconds(deps: Deps, since: datetime) -> float:

    path = ledger_path(deps.data_root)
    if not path.exists():
        return 0.0
    since_iso = since.isoformat(timespec="seconds")
    ends = {}
    records = []
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue
        records.append(rec)
        if rec.get("op") == "end":
            ends[rec["id"]] = rec["seconds"]
    total = 0.0
    for rec in records:
        if rec.get("op") != "start" or rec.get("time", "") < since_iso:
            continue
        total += ends.get(rec["id"], float(rec.get("reserve_minutes") or 0) * 60.0)
    return total


def _counted_hours(deps: Deps) -> float:
    from .. import ledger

    path = ledger_path(deps.data_root)
    if not path.exists():
        return 0.0
    return ledger.total_seconds(path, counted=True, counted_kinds=deps.budget["counted"]) / 3600.0


def _stop_reason(deps: Deps, series: str) -> str | None:
    return sessions.read_stop(deps.data_root, series)


def _block_units(block: dict, tierb_r: int | None) -> list[list]:
    return units_of(block, tierb_r)


def _run_watchdog(deps: Deps, ctx: dict, cap_minutes: float):
    if deps.watchdog_factory is not None:
        return deps.watchdog_factory(ctx, cap_minutes)
    from . import watchdog

    probe = watchdog.AttemptProbe(
        attempt_dir=ctx["attempt_dir"],
        server_run_dir=ctx["server_run_dir"],
        proxy_port=ctx["proxy_port"],
        cap_minutes=cap_minutes,
    )
    return watchdog.Watchdog(
        probe.snapshot,
        abort=lambda trigger: watchdog.abort_proxy(
            proxy_port=ctx["proxy_port"], server_run_dir=ctx["server_run_dir"]
        ),
        cap_minutes=cap_minutes,
        no_progress_minutes=float(deps.limits["watchdog_no_progress_minutes"]),
        grace_minutes=float(deps.limits["watchdog_grace_minutes"]),
    )


def _start_link_sampler(deps: Deps, series: str):
    if deps.link_sampler is not None:
        sampler = deps.link_sampler
    else:
        path = sessions.state_dir(deps.data_root, series) / "link.csv"
        sampler = sessions.LinkSampler(path, query=sessions.link_query)
    sampler.start()
    path = getattr(sampler, "path", None)
    for _ in range(60):
        try:
            if path is not None and Path(path).exists() and Path(path).stat().st_size:
                break
        except OSError:
            pass
        deps.sleep(0.5)
    return sampler


def _link_path(sampler, deps: Deps, series: str) -> Path:
    path = getattr(sampler, "path", None)
    if path is not None:
        return Path(path)
    return sessions.state_dir(deps.data_root, series) / "link.csv"


def _check_link(deps: Deps, sampler, series: str) -> None:
    samples = sessions.read_link_samples(_link_path(sampler, deps, series))
    if sessions.link_violations(samples):
        raise _Stop("ESCALATE", "escalate-link")


def _unaccounted_cap_ok(deps: Deps, kind: str, cap: float, overhead: float) -> bool:
    from .. import ledger
    from .budget import check_uncounted

    path = ledger_path(deps.data_root)
    used = ledger.total_seconds(path, kind=kind) if path.exists() else 0.0
    ok, _ = check_uncounted(kind, used, cap + overhead, deps.budget)
    return ok


def _rerun_fits(deps: Deps, cap: float, overhead: float, remaining: int) -> bool:
    hard = float(deps.budget["hard_cap_hours"])
    total = _counted_hours(deps) + (1 + remaining) * (cap + overhead) / 60.0
    return total <= hard


def _block_fits(deps: Deps, cap: float, overhead: float, attempts: int) -> bool:
    hard = float(deps.budget["hard_cap_hours"])
    return _counted_hours(deps) + attempts * (cap + overhead) / 60.0 <= hard


def _projection(deps: Deps, cfg: dict, plan: dict, blocks: list[dict], cap: float, overhead: float):
    """R25: the projection and pause threshold after the pilot; (projection, threshold)."""
    if read_json(scope_path(deps.data_root)) == {}:
        return None, None
    pilot = read_json(Path(deps.data_root) / "data/bench/analysis/s2-pilot.json")
    tierb_r = scope_tierb_runs(deps.data_root, cfg)
    records = load_records(deps.data_root, cfg["campaigns"])
    units = units_map(records)
    excluded = read_json(sessions.status_path(deps.data_root, "s2-measured")).get(
        "excluded_units", []
    )
    post = [
        b
        for b in blocks
        if b["campaign"] == cfg["campaigns"][0]
        and not b.get("pilot")
        and block_complete(b, units, excluded, tierb_r)
    ]
    block_hours = None
    if len(post) >= 3:
        hours = []
        for block in post:
            seconds = 0.0
            for arm, index in _block_units(block, tierb_r):
                for attempt in units.get((block["task"], arm, index), []):
                    if attempt.get("server_seconds") is not None:
                        seconds += float(attempt["server_seconds"])
            hours.append(seconds / 3600.0)
        block_hours = sum(hours) / len(hours)
    else:
        per_cap = (pilot or {}).get("per_cap", {})
        entry = per_cap.get(str(int(cap))) if cap.is_integer() else per_cap.get(str(cap))
        if entry is None:
            for key, value in per_cap.items():
                if float(key) == float(cap):
                    entry = value
                    break
        if entry and entry.get("block_hours") is not None:
            block_hours = float(entry["block_hours"])
    if block_hours is None:
        return None, None
    remaining_a = sum(
        1
        for b in blocks
        if b["campaign"] == cfg["campaigns"][0] and not block_complete(b, units, excluded, tierb_r)
    )
    remaining_b = sum(
        1
        for b in blocks
        if b["campaign"] == cfg["campaigns"][1] and not block_complete(b, units, excluded, tierb_r)
    )
    projection = (
        _counted_hours(deps)
        + remaining_a * block_hours
        + remaining_b * block_hours * (tierb_r / 2.0)
    )
    threshold = float(deps.budget["hard_cap_hours"]) - (4.0 * (cap + overhead) / 60.0 - block_hours)
    return projection, threshold


def _record_after(runs_dir: Path, task: str, arm: str, index: int, attempt: int) -> dict:
    from .record import attempt_name

    path = Path(runs_dir) / f"{attempt_name(task, arm, index, attempt)}.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def _infra_reason(rec: dict, rc: int) -> str:
    if rec.get("infra_kind"):
        return "escalate-" + str(rec["infra_kind"]).replace("-", "_")
    return "escalate-preflight" if rc == 3 else "infra-errors"


def _executor_for(deps: Deps, cfg: dict):
    if deps.executor is not None:
        return deps.executor

    def execute(campaign, task, arm, index, cap, position, kind):
        from . import run as step2_run

        run_deps = step2_run.Deps(
            root=deps.data_root,
            limits=deps.limits,
            ledger_path=ledger_path(deps.data_root),
            runs_dir=runs_root(deps.data_root),
            arms={},
        )
        if "campaigns" not in cfg:
            from . import loader

            run_deps.load_task = lambda c, t: loader.load_campaign_task("dev", t, deps.code_root)
        return step2_run.run_unit(
            campaign,
            task,
            arm,
            index,
            cap_minutes=cap,
            block_position=position,
            kind=kind,
            deps=run_deps,
        )

    return execute


def _sort_blocks(blocks: list[dict]) -> list[dict]:
    return sorted(blocks, key=lambda b: (b.get("campaign"), b["position"]))


def _session_blocks(series: str, cfg: dict, plan: dict, data_root: Path) -> list[dict]:
    blocks = in_scope_blocks(series, cfg, plan, data_root)
    if "campaigns" in cfg:
        campaign_order = {name: i for i, name in enumerate(cfg["campaigns"])}
        blocks = sorted(blocks, key=lambda b: (campaign_order.get(b["campaign"], 9), b["position"]))
    return blocks


def _block_cap(series: str, cfg: dict, block: dict, scope: dict, deps: Deps) -> float:
    if block.get("cap_minutes") is not None:
        return float(block["cap_minutes"])
    if scope.get("cap_minutes") is not None:
        return float(scope["cap_minutes"])
    return float(deps.limits[cfg["cap_limits_key"]])


def _block_kind(block: dict, cfg: dict) -> str:
    if "campaigns" in cfg:
        index = cfg["campaigns"].index(block["campaign"])
        if block.get("pilot"):
            return cfg["pilot_kind"]
        return cfg["kinds"][index]
    return block.get("kind") or cfg["kind"]


def run_session(series: str, deps: Deps | None = None, *, uv: str | None = None) -> int:
    """The R27 session loop; returns 0 except ESCALATE (3)."""
    deps = deps or Deps()
    deps.series = series
    if uv:
        deps.uv = uv
    cfg = load_series(deps.code_root)[series]
    plan = ensure_plan(series, cfg, code_root=deps.code_root, data_root=deps.data_root)
    if deps.process_problems is not None:
        problems = deps.process_problems()
        if problems:
            print("REFUSE " + ", ".join(problems) + " is running")
            return 2
    if deps.preflight is not None:
        try:
            deps.preflight()
        except Exception as e:  # the shared pre-flight refuses with its own message
            print(f"REFUSE {e}")
            return 2
    start = deps.clock()
    stamp = sessions.session_stamp(start)
    sessions.clear_stop(deps.data_root, series)
    try:
        with (
            sessions.runner_lock(deps.data_root, series),
            sessions.gpu_lock(deps.data_root),
        ):
            return _session(series, cfg, plan, deps, start, stamp)
    except RuntimeError as e:
        print(f"REFUSE {e}")
        return 2


def _settle_line(series: str, unit: tuple, old: str, new: str) -> str:
    return (
        f"SESSION-SETTLE series={series} unit={'/'.join(str(part) for part in unit)} "
        f"from={old} to={new} decision=E-078"
    )


def _derive_session_excluded(
    series: str, cfg: dict, plan: dict, deps: Deps, previous: list
) -> list[list]:
    """E-078: settled and excluded units from the records; one session-log line per change."""
    blocks = _session_blocks(series, cfg, plan, deps.data_root)
    tierb_r = scope_tierb_runs(deps.data_root, cfg) if "campaigns" in cfg else None
    units = units_map(load_records(deps.data_root, campaigns_of(cfg, series)))
    settled, derived, _not_counted, _next = derive_settlement(blocks, units, tierb_r)
    for unit in previous:
        if tuple(unit) in settled:
            print(_settle_line(series, tuple(unit), "excluded", "settled"), flush=True)
    # A stored exclusion survives only while the records still show no effective attempt
    # (a budget exclusion); a record-derived exclusion is added even if it was not stored.
    keep = {tuple(u) for u in previous if effective_attempt(units.get(tuple(u), [])) is None}
    keep |= derived
    for unit in sorted(keep):
        if list(unit) not in previous:
            print(_settle_line(series, unit, "open", "excluded"), flush=True)
    return [list(unit) for unit in sorted(keep)]


def _session(series: str, cfg: dict, plan: dict, deps: Deps, start: datetime, stamp: str) -> int:
    stored = sessions.read_status(deps.data_root, series)
    first_commit = stored.get("first_commit")
    if not first_commit:
        first_commit = _git(deps.data_root, ["rev-parse", "HEAD"])
    previous_excluded = [list(u) for u in stored.get("excluded_units", [])]
    excluded = _derive_session_excluded(series, cfg, plan, deps, previous_excluded)
    _write_status(
        deps,
        series,
        status="RUNNING",
        reason="none",
        started_utc=start.isoformat(timespec="seconds"),
        session=stamp,
        first_commit=first_commit,
        excluded_units=excluded,
    )
    sessions.heartbeat(deps.data_root, series)
    sampler = _start_link_sampler(deps, series)
    heartbeat_stop = threading.Event()

    def heartbeat_loop():
        while not heartbeat_stop.wait(deps.heartbeat_interval_s):
            with contextlib.suppress(Exception):
                sessions.heartbeat(deps.data_root, series)
                _write_status(deps, series, sunshine=deps.sunshine())

    thread = threading.Thread(target=heartbeat_loop, daemon=True)
    thread.start()
    final_status, final_reason = "STOPPED", "none"
    stop_branch, stop_unit, stop_attempt = "none", None, None
    error_text = None
    link_unverified = False
    short_session = False
    try:
        ok, detail, current = deps.identity(True)
        sunshine = deps.sunshine()
        sessions.write_snapshot(
            deps.data_root,
            series,
            stamp,
            {
                "start_utc": start.isoformat(timespec="seconds"),
                "commit": first_commit,
                "executor_model": _executor_model(deps),
                "uv": deps.uv,
                "log": deps.log_path,
                "quiet": {"mean": deps.quiet_mean, "window_s": 60},
                "sunshine": sunshine,
                "memory": sessions.memory_facts(),
                "identity_source": "step2-baseline.json"
                + ("+identity entries" if identity_entries(stored) else ""),
                "identity_check": detail,
                "identity": current,
            },
        )
        _write_status(deps, series, sunshine=sunshine, identity_check=detail)
        if detail == "absent" and "campaigns" in cfg:
            raise _Stop("ESCALATE", "escalate-identity")
        if not ok:
            raise _Stop("ESCALATE", "escalate-identity")
        _session_loop(series, cfg, plan, deps, first_commit, excluded, sampler)
        raise _Stop("STOPPED", "none", branch="loop-return")
    except _Stop as stop:
        final_status, final_reason = stop.status, stop.reason
        stop_branch, stop_unit, stop_attempt = stop.branch, stop.unit, stop.attempt
        _write_status(
            deps, series, status=final_status, reason=final_reason, excluded_units=excluded
        )
    except Exception as exc:
        final_status, final_reason = "ESCALATE", "unexpected-error"
        stop_branch = "unexpected-error"
        current = sessions.read_status(deps.data_root, series).get("current") or {}
        if current:
            stop_unit = (current.get("task"), current.get("arm"), current.get("index"))
            stop_attempt = current.get("attempt")
        error_text = f"{type(exc).__name__}: {exc}"
        print(f"UNEXPECTED-ERROR series={series} error={error_text}", flush=True)
        traceback.print_exc()
        _write_status(
            deps, series, status=final_status, reason=final_reason, excluded_units=excluded
        )
    finally:
        heartbeat_stop.set()
        thread.join(timeout=5)
        link_samples = sessions.read_link_samples(_link_path(sampler, deps, series))
        counted = sum(1 for sample in link_samples if sample["counted"])
        gpu_seconds = _session_gpu_seconds(deps, start)
        if sessions.link_violations(link_samples):
            if final_status != "ESCALATE":
                final_status, final_reason = "ESCALATE", "escalate-link"
                stop_branch = "link-violations"
        elif gpu_seconds >= 900 and counted < 20 and final_status != "ESCALATE":
            final_status, final_reason = "ESCALATE", "escalate-link"
            stop_branch = "link-unverified"
            link_unverified = True
        elif gpu_seconds < 900 and counted < 20:
            link_unverified = True
            short_session = True
        with contextlib.suppress(Exception):
            sampler.stop()
        print(
            _stop_line(series, final_status, final_reason, stop_branch, stop_unit, stop_attempt),
            flush=True,
        )
        _write_status(
            deps,
            series,
            status=final_status,
            reason=final_reason,
            excluded_units=excluded,
            link_unverified=link_unverified,
            short_session=short_session,
            ended_utc=deps.clock().isoformat(timespec="seconds"),
        )
        _write_summary(series, deps, stamp, final_status, final_reason, counted, error=error_text)
    return 3 if final_status == "ESCALATE" else 0


def _executor_model(deps: Deps) -> str:
    try:
        return (Path(deps.data_root) / "docs/recon/executor-model.txt").read_text().strip()
    except OSError:
        return ""


def _write_summary(series, deps, stamp, status, reason, counted, *, error=None):
    try:
        line = status_line(series, code_root=deps.code_root, data_root=deps.data_root)
    except (KeyError, OSError, ValueError):
        line = f"STEP2 {series} {status} reason={reason}"
    text = (
        f"{line}\n"
        f"session: {stamp}\n"
        f"ended: {deps.clock().isoformat(timespec='seconds')}\n"
        f"reason: {reason}\n"
        + (f"error: {error}\n" if error else "")
        + f"counted_link_samples: {counted}\n"
    )
    sessions.write_summary(deps.data_root, series, stamp, text)


def _session_loop(series, cfg, plan, deps, first_commit, excluded, sampler):
    blocks = _session_blocks(series, cfg, plan, deps.data_root)
    scope = read_json(scope_path(deps.data_root)) if "campaigns" in cfg else {}
    tierb_r = scope_tierb_runs(deps.data_root, cfg) if "campaigns" in cfg else None
    execute = _executor_for(deps, cfg)
    overhead = float(deps.limits["overhead_minutes"])
    consecutive_infra = 0
    measurements = "campaigns" in cfg
    pilot_max = float(deps.budget["pilot_max_hours"])
    pilot_blocks = int(cfg.get("pilot_blocks", 0))

    for block in blocks:
        records = load_records(deps.data_root, campaigns_of(cfg, series))
        units = units_map(records)
        if block_complete(block, units, excluded, tierb_r):
            continue
        if _stop_reason(deps, series) in ("block", "run"):
            raise _Stop("STOPPED", "stop-request")
        cap = _block_cap(series, cfg, block, scope, deps)
        kind = _block_kind(block, cfg)
        units_now = _block_units(block, tierb_r)
        remaining = sum(
            1
            for arm, index in units_now
            if not unit_settled(
                units.get((block["task"], arm, index), []),
                excluded,
                (block["task"], arm, index),
            )
        )
        if measurements and not scope:
            if _pilot_done(plan, cfg, units, excluded, pilot_blocks):
                raise _Stop("INTERIM", "interim")
            if _counted_hours(deps) + remaining * (cap + overhead) / 60.0 > pilot_max:
                raise _Stop("INTERIM", "interim")
        if measurements and not _block_fits(deps, cap, overhead, remaining):
            raise _Stop("BUDGET", "budget")
        if measurements and scope:
            projection, threshold = _projection(deps, cfg, plan, blocks, cap, overhead)
            if projection is not None and threshold is not None:
                _write_status(
                    deps,
                    series,
                    projection={
                        "projected_total_hours": projection,
                        "pause_threshold_hours": threshold,
                    },
                )
                if projection > threshold:
                    raise _Stop("BUDGET", "budget")
        ok, _detail, _current = deps.identity(False)
        if not ok:
            raise _Stop("ESCALATE", "escalate-identity")
        reason = r24_reason(
            deps.data_root,
            r24_baseline(sessions.read_status(deps.data_root, series)) or first_commit,
            git=deps.git,
        )
        if reason:
            raise _Stop("ESCALATE", "escalate-frozen")
        _check_link(deps, sampler, series)

        for turn, (arm, index) in enumerate(units_now):
            unit = (block["task"], arm, index)
            while True:
                attempts = units_map(load_records(deps.data_root, campaigns_of(cfg, series))).get(
                    unit, []
                )
                if unit_settled(attempts, excluded, unit):
                    break
                if kind not in deps.budget["counted"] and not _unaccounted_cap_ok(
                    deps, kind, cap, overhead
                ):
                    raise _Stop("ESCALATE", "escalate-uncounted-cap")
                rc, rec, trigger = _run_once(
                    deps,
                    series,
                    execute,
                    block,
                    arm,
                    index,
                    cap,
                    kind,
                )
                if rc == 3:
                    if rec and has_configuration_error(rec):
                        raise _Stop("ESCALATE", "escalate-config")
                    raise _Stop("ESCALATE", _infra_reason(rec, rc))
                if rc == 2:
                    # run_unit refused (bad arm/task config, leftover attempt or a non-escalating
                    # pre-flight); the unit has no record, so never move on to COMPLETE.
                    raise _Stop("ESCALATE", "escalate-config")
                if rec and has_configuration_error(rec):
                    raise _Stop("ESCALATE", "escalate-config")
                if trigger in ("no-progress", "agent-cap", "storage"):
                    raise _Stop(
                        "STOPPED",
                        f"watchdog-{trigger}",
                        branch=f"watchdog-{trigger}",
                        unit=unit,
                        attempt=(rec or {}).get("attempt"),
                    )
                infra = rc == 4 or bool(rec and is_infra_attempt(rec))
                if trigger in ("server-died", "proxy-died", "server-error"):
                    infra = True
                if infra:
                    consecutive_infra += 1
                    attempts = units_map(
                        load_records(deps.data_root, campaigns_of(cfg, series))
                    ).get(unit, [])
                    if len(attempts) >= 2:
                        _exclude(excluded, unit)
                        _write_status(deps, series, excluded_units=excluded)
                        raise _Stop(
                            "STOPPED",
                            "infra-errors",
                            branch="infra-excluded",
                            unit=unit,
                            attempt=len(attempts),
                        )
                    if consecutive_infra >= 3:
                        raise _Stop(
                            "STOPPED",
                            "infra-errors",
                            branch="infra-consecutive",
                            unit=unit,
                            attempt=len(attempts),
                        )
                    later = sum(
                        1
                        for other_arm, other_index in units_now[turn + 1 :]
                        if not unit_settled(
                            units_map(load_records(deps.data_root, campaigns_of(cfg, series))).get(
                                (block["task"], other_arm, other_index), []
                            ),
                            excluded,
                            (block["task"], other_arm, other_index),
                        )
                    )
                    if measurements and not _rerun_fits(deps, cap, overhead, later):
                        _exclude(excluded, unit)
                        _write_status(deps, series, excluded_units=excluded)
                        break
                    continue  # R17's single automatic re-run
                consecutive_infra = 0
                if _stop_reason(deps, series) == "run":
                    _write_status(
                        deps,
                        series,
                        block_interrupted={
                            "campaign": block["campaign"],
                            "task": block["task"],
                        },
                    )
                    raise _Stop(
                        "STOPPED",
                        "stop-request",
                        branch="stop-request-run",
                        unit=unit,
                        attempt=(rec or {}).get("attempt"),
                    )
                break
        if _stop_reason(deps, series) == "block":
            raise _Stop("STOPPED", "stop-request")
    records = load_records(deps.data_root, campaigns_of(cfg, series))
    units = units_map(records)
    if measurements and not scope and _pilot_done(plan, cfg, units, excluded, pilot_blocks):
        raise _Stop("INTERIM", "interim")
    if all(block_complete(block, units, excluded, tierb_r) for block in blocks):
        raise _Stop("COMPLETE", "complete")
    raise _incomplete_blocks_stop(blocks, units, excluded, tierb_r)


def _incomplete_blocks_stop(blocks, units, excluded, tierb_r) -> _Stop:
    """The block loop ended with work left: a distinct, logged stop, not an R17 stop."""
    incomplete = next(
        (
            (block["task"], arm, index, len(units.get((block["task"], arm, index), [])))
            for block in blocks
            for arm, index in units_of(block, tierb_r)
            if not unit_settled(
                units.get((block["task"], arm, index), []),
                excluded,
                (block["task"], arm, index),
            )
        ),
        None,
    )
    return _Stop(
        "STOPPED",
        "incomplete-blocks",
        branch="incomplete-blocks",
        unit=incomplete[:3] if incomplete else None,
        attempt=incomplete[3] if incomplete else None,
    )


def _run_once(deps, series, execute, block, arm, index, cap, kind):
    attempt_no = _next_attempt(deps, block["campaign"], block["task"], arm, index)
    attempt_dir = (
        Path(deps.data_root)
        / "data/bench/cache/runs"
        / block["campaign"]
        / f"{block['task']}__{arm}__{index}__a{attempt_no}"
    )
    server_port = _server_port(deps)
    from .record import server_run_name

    server_run_dir = (
        Path(deps.data_root)
        / "data/logs"
        / server_run_name(block["campaign"], block["task"], arm, index, attempt_no)
    )
    ctx = {
        "campaign": block["campaign"],
        "task": block["task"],
        "arm": arm,
        "index": index,
        "attempt": attempt_no,
        "attempt_dir": attempt_dir,
        "server_run_dir": server_run_dir,
        "proxy_port": server_port + 1,
        "cap_minutes": cap,
    }
    _write_status(
        deps,
        series,
        current={
            "campaign": block["campaign"],
            "task": block["task"],
            "index": index,
            "arm": arm,
            "attempt": attempt_no,
            "cap_minutes": cap,
            "started_utc": deps.clock().isoformat(timespec="seconds"),
            "attempt_dir": str(attempt_dir),
            "server_run_dir": str(server_run_dir),
            "server_port": server_port,
            "log": deps.log_path,
        },
    )
    wd = _run_watchdog(deps, ctx, cap)
    wd.start()
    try:
        rc = execute(block["campaign"], block["task"], arm, index, cap, block["position"], kind)
    finally:
        wd.stop()
    rec = _record_after(
        runs_root(deps.data_root) / block["campaign"],
        block["task"],
        arm,
        index,
        attempt_no,
    )
    return rc, rec, getattr(wd, "trigger", None)


def _pilot_done(plan, cfg, units, excluded, pilot_blocks) -> bool:
    milestone = [b for b in plan.get("blocks", []) if b["campaign"] == cfg["campaigns"][0]]
    pilot = milestone[:pilot_blocks]
    return bool(pilot) and all(block_complete(b, units, excluded, None) for b in pilot)


def _exclude(excluded: list, unit: tuple) -> None:
    if list(unit) not in excluded:
        excluded.append(list(unit))


def _next_attempt(deps: Deps, campaign: str, task: str, arm: str, index: int) -> int:
    from .record import next_attempt

    try:
        return next_attempt(runs_root(deps.data_root) / campaign, task, arm, index)
    except FileExistsError:
        return 2


def _server_port(deps: Deps) -> int:
    try:
        cfg = tomllib.loads((Path(deps.data_root) / SERVER_CONFIG).read_text(encoding="utf-8"))
        return int(cfg["port"])
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return 8080


# --------------------------------------------------------------------------- reset-stale


def reset_stale(
    series: str,
    *,
    code_root: Path | None = None,
    data_root: Path | None = None,
    processes=None,
    gpu_free=None,
) -> dict:
    """R27 crash recovery: only with no runner, server, proxy or container and a free GPU lock."""
    code_root = Path(code_root or checkout_root())
    data_root = Path(data_root or main_checkout(code_root))
    processes = processes or _running_processes
    gpu_free = gpu_free or (lambda: sessions.gpu_lock_free(data_root))
    if sessions.runner_alive(data_root, series):
        raise RuntimeError("the runner is still alive")
    running = processes()
    if running:
        raise RuntimeError("still running: " + ", ".join(running))
    if not gpu_free():
        raise RuntimeError("the GPU lock is held")
    status = sessions.read_status(data_root, series)
    if status.get("status") != "RUNNING":
        word = status.get("status") or "NOT-STARTED"
        raise RuntimeError(f"status is {word}, not STOPPED-by-crash RUNNING (STALE)")
    current = status.get("current") or {}
    if current.get("attempt_dir"):
        attempt = Path(current["attempt_dir"])
        if attempt.exists():
            stamp = sessions.session_stamp(_now())
            aside = attempt.with_name(f"{attempt.name}.interrupted-{stamp}")
            with contextlib.suppress(OSError):
                attempt.rename(aside)
    _write_reset(data_root, series, current)
    return {"series": series, "status": "STOPPED", "reason": "interrupted", "current": current}


def _write_reset(data_root: Path, series: str, current: dict) -> None:
    sessions.write_status(
        data_root,
        series,
        status="STOPPED",
        reason="interrupted",
        interrupted=current or None,
        current=None,
    )


def _running_processes() -> list[str]:
    out = []
    for pattern, label in (
        ("smallbench step2 series run", "a series session"),
        ("smallbench admit run", "an admission job"),
        ("llama-server", "a llama-server"),
        ("effortctl serve", "an effortctl proxy"),
    ):
        args = ["pgrep", "-x" if pattern == "llama-server" else "-f", pattern]
        p = subprocess.run(args, capture_output=True, text=True, errors="replace")
        if p.stdout.strip():
            out.append(label)
    try:
        p = subprocess.run(
            ["docker", "ps", "-q", "--filter", "label=smallbench.tierb-job"],
            capture_output=True,
            text=True,
            errors="replace",
        )
        if p.stdout.strip():
            out.append("a smallbench container")
    except OSError:
        pass
    return out


# --------------------------------------------------------------------------- main entry


def _main(argv: list[str]) -> int:
    """Minimal-PATH entry: python3 -m smallbench.step2.series status SERIES."""
    if len(argv) < 2:
        print("usage: python3 -m smallbench.step2.series status|reset-stale SERIES")
        return 2
    command, series = argv[0], argv[1]
    try:
        if command == "status":
            print(status_line(series))
            return 0
        if command == "reset-stale":
            result = reset_stale(series)
            print(f"RESET {series} status={result['status']} reason={result['reason']}")
            return 0
    except (KeyError, RuntimeError, OSError, ValueError) as e:
        print(f"{command}: {e}")
        return 1
    print(f"unknown command {command!r}")
    return 2


if __name__ == "__main__":
    import sys

    raise SystemExit(_main(sys.argv[1:]))
