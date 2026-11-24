"""Campaign bookkeeping (T-111 S1): plan, scope, status and verify.

Conventions shared with report.py (T-110): scope.json carries cap_minutes and n_tasks;
status.json carries a status field. A unit's effective result is read from its attempt
files exactly as D14 says (stats.effective_attempt): the one attempt that is not an
infrastructure error, else the unit is excluded. The attempt records themselves are
append-only (record.write_record); plan/scope/status are the campaign's mutable
bookkeeping, written only by these tools.
"""

from __future__ import annotations

import json
import random
import re
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from .. import ledger, stats
from ..run import record

REPO_ROOT = Path(__file__).resolve().parents[3]
SEED = 20261116
STATUSES = ("NOT-STARTED", "RUNNING", "STOPPED", "INTERIM", "COMPLETE", "ESCALATE", "BUDGET")
DECISION_RE = re.compile(r"^E-\d{3}$")


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def runs_dir(root: Path, name: str) -> Path:
    return root / "data" / "bench" / "runs" / name


def load_limits(root: Path = REPO_ROOT) -> dict:
    return tomllib.loads((root / "configs/bench/limits.toml").read_text())


def load_budget(root: Path = REPO_ROOT) -> dict:
    return tomllib.loads((root / "configs/bench/budget.toml").read_text())


def arm_order(position: int) -> list:
    """D14: 2 runs per arm in the order (a, b, b, a); (a, b) is (S, T) or (T, S) by a coin
    with seed 20261116 plus the task's position. The two a's are arm a's index 0 then 1."""
    a = "S" if random.Random(SEED + position).random() < 0.5 else "T"
    b = "T" if a == "S" else "S"
    return [[a, 0], [b, 0], [b, 1], [a, 1]]


def write_plan(name, *, root=REPO_ROOT, task_images=None):
    """One block per task in campaign order; the first pilot_tasks blocks are marked pilot
    with the pilot cap. Image names come from the task loader."""
    manifest_path = root / "data" / "bench" / "sets" / (name + ".json")
    if not manifest_path.exists():
        raise ValueError(str(manifest_path) + " missing - run sets write first (T-113)")
    tasks = json.loads(manifest_path.read_text(encoding="utf-8"))["tasks"]
    limits, budget = load_limits(root), load_budget(root)
    if task_images is None:
        from ..tasks.loader import load_tasks

        task_images = dict((t.id, t.image) for t in load_tasks())
    pilot_tasks, pilot_cap = budget["pilot_tasks"], limits["pilot_cap_minutes"]
    blocks = []
    for pos, t in enumerate(tasks):
        if t["id"] not in task_images:
            raise ValueError("no image name for task " + t["id"])
        blocks.append(
            dict(
                task=t["id"],
                position=pos,
                pilot=pos < pilot_tasks,
                cap_minutes=pilot_cap if pos < pilot_tasks else None,
                arm_order=arm_order(pos),
                image=task_images[t["id"]],
                image_id=t["image_id"],
            )
        )
    plan = dict(schema=1, campaign=name, pilot_tasks=pilot_tasks, blocks=blocks)
    rd = runs_dir(root, name)
    rd.mkdir(parents=True, exist_ok=True)
    (rd / "plan.json").write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
    return plan


def read_plan(root: Path, name: str):
    p = runs_dir(root, name) / "plan.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def read_scope(root: Path, name: str):
    p = runs_dir(root, name) / "scope.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def read_status(root: Path, name: str):
    p = runs_dir(root, name) / "status.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def write_status(root: Path, name: str, **fields):
    """Merge fields into status.json (the campaign's mutable state) atomically."""
    rd = runs_dir(root, name)
    rd.mkdir(parents=True, exist_ok=True)
    cur = read_status(root, name) or dict(schema=1, campaign=name)
    cur.update(fields)
    cur["updated_utc"] = _now()
    p = rd / "status.json"
    tmp = p.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(cur, indent=1) + "\n", encoding="utf-8")
    tmp.replace(p)
    return cur


def load_records(root: Path, name: str) -> list:
    rd = runs_dir(root, name)
    if not rd.exists():
        return []
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(rd.glob("*__*__*__a*.json"))]


def units_map(records: list) -> dict:
    units = {}
    for r in records:
        units.setdefault((r["task"], r["arm"], r["index"]), []).append(r)
    return units


def unit_settled(attempts: list, excluded_units: list, unit: tuple) -> bool:
    """A unit is finished when it has an effective result, or two attempts (R17's single
    re-run used), or its re-run was refused by R16 and recorded as excluded."""
    if stats.effective_attempt(attempts) is not None:
        return True
    if len(attempts) >= 2:
        return True
    return [unit[0], unit[1], unit[2]] in excluded_units


def block_complete(block: dict, units: dict, excluded_units: list) -> bool:
    for arm, index in block["arm_order"]:
        u = (block["task"], arm, index)
        if not unit_settled(units.get(u, []), excluded_units, u):
            return False
    return True


def scope_blocks(plan, scope, budget: dict) -> list:
    if plan is None:
        return []
    n = scope["n_tasks"] if scope else budget["pilot_tasks"]
    return plan["blocks"][:n]


def status_line(name: str, *, root: Path = REPO_ROOT, ledger_path=None) -> str:
    plan, scope, st = read_plan(root, name), read_scope(root, name), read_status(root, name)
    budget = load_budget(root)
    records = load_records(root, name)
    units = units_map(records)
    excluded_units = (st or {}).get("excluded_units", [])
    blocks = scope_blocks(plan, scope, budget)
    scope_n = len(blocks)
    done = sum(block_complete(b, units, excluded_units) for b in blocks)
    excluded = 0
    for b in blocks:
        for arm, index in b["arm_order"]:
            u = (b["task"], arm, index)
            att = units.get(u, [])
            if stats.effective_attempt(att) is None and unit_settled(att, excluded_units, u):
                excluded += 1
    status = (st or {}).get("status", "NOT-STARTED")
    hours = ledger.total_seconds(ledger_path if ledger_path is not None else ledger.LEDGER_PATH)
    return (
        "CAMPAIGN "
        + name
        + " "
        + status
        + " tasks="
        + str(done)
        + "/"
        + str(scope_n)
        + " runs="
        + str(len(records))
        + " excluded="
        + str(excluded)
        + " gpu_hours="
        + format(hours / 3600.0, ".2f")
    )


def set_scope(name, n_tasks, cap_minutes, decision, over_soft_approved, *, root=REPO_ROOT):
    """Write scope.json after the D13/R16 refusals; move INTERIM to STOPPED."""
    limits, budget = load_limits(root), load_budget(root)
    if cap_minutes not in limits["cap_candidates"]:
        raise ValueError("cap " + str(cap_minutes) + " not one of cap_candidates")
    if not DECISION_RE.match(decision):
        raise ValueError("decision id " + repr(decision) + " must have the form E-NNN")
    plan = read_plan(root, name)
    if plan is None:
        raise ValueError("campaign " + name + " has no plan; run campaign plan first")
    milestone_size = len(plan["blocks"])
    st = read_status(root, name) or {}
    units = units_map(load_records(root, name))
    excluded_units = st.get("excluded_units", [])
    completed_pilot = sum(
        block_complete(b, units, excluded_units) for b in plan["blocks"][: budget["pilot_tasks"]]
    )
    if n_tasks < completed_pilot:
        raise ValueError("n_tasks below the completed pilot blocks")
    if n_tasks > milestone_size:
        raise ValueError("n_tasks above the milestone size")

    approved_projection = None
    pilot_path = root / "data" / "bench" / "analysis" / "pilot.json"
    if pilot_path.exists():
        pilot = json.loads(pilot_path.read_text(encoding="utf-8"))
        opt = next((o for o in pilot["options"] if o["cap_minutes"] == cap_minutes), None)
        if opt is not None and opt.get("projected_block_hours") is not None:
            approved_projection = (
                pilot["ledger_hours"]
                + (n_tasks - pilot["completed_blocks"]) * opt["projected_block_hours"]
            )
            if approved_projection > budget["soft_target_hours"] and not over_soft_approved:
                raise ValueError("projection exceeds the soft target; pass --over-soft-approved")
    scope = dict(
        schema=1,
        campaign=name,
        cap_minutes=cap_minutes,
        n_tasks=n_tasks,
        decision=decision,
        over_soft_approved=bool(over_soft_approved),
        approved_projection_hours=approved_projection,
        decided_utc=_now(),
    )
    rd = runs_dir(root, name)
    rd.mkdir(parents=True, exist_ok=True)
    (rd / "scope.json").write_text(json.dumps(scope, indent=1) + "\n", encoding="utf-8")
    if st.get("status") == "INTERIM":
        write_status(root, name, status="STOPPED")
    return scope


def verify(name: str, *, root: Path = REPO_ROOT):
    """Fast, read-only: 0 only if COMPLETE and every in-scope unit has a valid record or an
    R17 exclusion."""
    st = read_status(root, name)
    if st is None or st.get("status") != "COMPLETE":
        return 1, ["campaign " + name + " status is not COMPLETE"]
    plan, scope = read_plan(root, name), read_scope(root, name)
    if plan is None:
        return 1, ["campaign " + name + " has no plan"]
    units = units_map(load_records(root, name))
    excluded_units = st.get("excluded_units", [])
    problems = []
    for b in scope_blocks(plan, scope, load_budget(root)):
        for arm, index in b["arm_order"]:
            u = (b["task"], arm, index)
            att = units.get(u, [])
            eff = stats.effective_attempt(att)
            if eff is not None:
                errs = record.check_record(eff)
                if errs:
                    problems.append(b["task"] + "/" + arm + "/" + str(index) + ": invalid record")
            elif not unit_settled(att, excluded_units, u):
                problems.append(
                    b["task"] + "/" + arm + "/" + str(index) + ": no valid record or R17 exclusion"
                )
    return (1 if problems else 0), problems
