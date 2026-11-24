"""The campaign night run loop (T-111 S2): whole blocks in plan order under R16.

Before each block and each re-run it applies R16's hard-cap and deadline checks; during
the pilot D13's stopping rule (8 complete blocks, or the strict 15-hour worst-case limit)
sets INTERIM; after the pilot the 50-hour projection (or an approved over-soft projection
plus 5) sets BUDGET. An infrastructure error is re-run once inside the same block (R17),
else the unit is excluded. The block image is loaded from the archive and the next one
prefetched between blocks, never during a run. A night snapshot carries every R13 value,
the commit, the executor model line and the start/end times. The executor, clock, ledger
and image manager are injectable so the loop is tested without a GPU.
"""

from __future__ import annotations

import contextlib
import json
import math
import os
import signal
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path

from .. import ledger
from ..images import DockerError, ImageManager
from ..run import record, unit
from . import book

REPO_ROOT = Path(__file__).resolve().parents[3]


def _now() -> datetime:
    return datetime.now(UTC)


def _real_executor(root, ledger_path, baseline):
    from ..run import env

    def ex(campaign, task, arm, index, cap, position):
        bl = baseline or env.load_baseline()
        ud = unit.Deps(
            root=root,
            baseline=bl,
            ledger_path=ledger_path,
            runs_dir=root / "data/bench/runs",
            transcripts_dir=root / "data/bench/transcripts",
        )
        return unit.run_unit(
            campaign, task, arm, index, cap_minutes=cap, block_position=position, deps=ud
        )

    return ex


@dataclass
class Deps:
    root: Path = REPO_ROOT
    executor: object = None
    clock: object = None
    ledger_path: Path = None
    ledger_hours: object = None
    mgr: object = None
    link_file: Path = None
    sampler_pid_file: Path = None
    commit: object = None
    model_line: object = None
    baseline: dict = field(default_factory=dict)

    def __post_init__(self):
        if self.ledger_path is None:
            self.ledger_path = self.root / "data/bench/gpu-ledger.jsonl"
        if self.clock is None:
            self.clock = _now
        if self.ledger_hours is None:
            self.ledger_hours = lambda: ledger.total_seconds(self.ledger_path) / 3600.0
        if self.commit is None:
            self.commit = unit.git_commit
        if self.model_line is None:
            self.model_line = unit.executor_model
        if self.executor is None:
            self.executor = _real_executor(self.root, self.ledger_path, self.baseline)
        if self.mgr is None:
            self.mgr = ImageManager(root=self.root)


# --------------------------------------------------------------------------- pure helpers


def budget_ok(ledger_hours, now, deadline, n_attempts, cap, overhead, hard_cap) -> bool:
    """R16: ledger + n x (cap + O) <= hard cap, and n x (cap + O) fits before the deadline."""
    reserve_min = n_attempts * (cap + overhead)
    if ledger_hours + reserve_min / 60.0 > hard_cap:
        return False
    return now + timedelta(minutes=reserve_min) <= deadline


def block_actual_hours(block, units) -> float:
    secs = 0.0
    for arm, index in block["arm_order"]:
        for a in units.get((block["task"], arm, index), []):
            if a.get("server_seconds") is not None:
                secs += float(a["server_seconds"])
    return secs / 3600.0


def expected_block_hours(plan, scope, units, excluded_units, budget, pilot_json):
    """R16: D13's projected block hours until 3 post-pilot blocks exist, then their mean
    actual hours. None when neither is available (the projection check is then skipped)."""
    pilot_tasks = budget["pilot_tasks"]
    post = [
        b
        for b in plan["blocks"][pilot_tasks : scope["n_tasks"]]
        if book.block_complete(b, units, excluded_units)
    ]
    if len(post) >= 3:
        hs = [block_actual_hours(b, units) for b in post]
        return math.fsum(hs) / len(hs)
    if pilot_json:
        opt = next(
            (o for o in pilot_json["options"] if o["cap_minutes"] == scope["cap_minutes"]), None
        )
        if opt is not None and opt.get("projected_block_hours") is not None:
            return opt["projected_block_hours"]
    return None


def read_link_samples(link_file):
    """The night sampler writes '<iso>\\t<nvidia csv>' lines; parse them as R12 samples."""
    if link_file is None or not Path(link_file).exists():
        return []
    out = []
    for line in Path(link_file).read_text(encoding="utf-8").splitlines():
        if "\t" not in line:
            continue
        when, raw = line.split("\t", 1)
        s = unit.parse_link_sample(raw, when)
        if s is not None:
            out.append(s)
    return out


class _NightStop(Exception):
    def __init__(self, status, reason):
        super().__init__(reason)
        self.status = status
        self.reason = reason


def _read_pilot_json(root):
    p = root / "data/bench/analysis/pilot.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def _check_link(deps):
    if unit.link_violations(read_link_samples(deps.link_file)):
        raise _NightStop("ESCALATE", "link-violation")


def _run_block(name, block, bcap, overhead, hard_cap, deadline, deps, excluded_units):
    """Run the block's unsettled units in D14 order; re-run an infrastructure error once
    (R17) if R16's re-run check allows, else exclude the unit."""
    root = deps.root
    task = block["task"]
    order = block["arm_order"]
    for pos, (arm, index) in enumerate(order):
        u = (task, arm, index)
        units = book.units_map(book.load_records(root, name))
        if book.unit_settled(units.get(u, []), excluded_units, u):
            continue
        rc = deps.executor(name, task, arm, index, bcap, pos)
        if rc == 3:
            raise _NightStop("ESCALATE", "attempt-escalate")
        if rc == 75:
            raise _NightStop("STOPPED", "lock-busy")
        if rc == 4:
            units = book.units_map(book.load_records(root, name))
            remaining = sum(
                not book.unit_settled(units.get((task, a, i), []), excluded_units, (task, a, i))
                for a, i in order[pos + 1 :]
            )
            can_rerun = budget_ok(
                deps.ledger_hours(), deps.clock(), deadline, 1 + remaining, bcap, overhead, hard_cap
            )
            try:
                record.next_attempt(book.runs_dir(root, name), task, arm, index)
            except FileExistsError:
                can_rerun = False
            if can_rerun:
                rc2 = deps.executor(name, task, arm, index, bcap, pos)
                if rc2 == 3:
                    raise _NightStop("ESCALATE", "attempt-escalate")
                if rc2 == 75:
                    raise _NightStop("STOPPED", "lock-busy")
                if rc2 not in (0, 4):
                    raise _NightStop("STOPPED", "executor-error-" + str(rc2))
            else:
                excluded_units.append([task, arm, index])
                book.write_status(root, name, excluded_units=excluded_units)
        elif rc != 0:
            raise _NightStop("STOPPED", "executor-error-" + str(rc))
        _check_link(deps)


def run_campaign(name, hours, *, deps) -> int:
    root = deps.root
    plan = book.read_plan(root, name)
    if plan is None:
        raise ValueError("campaign " + name + " has no plan; run campaign plan first")
    scope = book.read_scope(root, name)
    st = book.read_status(root, name) or {}
    status = st.get("status", "NOT-STARTED")
    budget, limits = book.load_budget(root), book.load_limits(root)
    if status == "INTERIM" and scope is None:
        print("campaign run: INTERIM without a scope decision; set-scope first", flush=True)
        return 2
    if status in ("ESCALATE", "BUDGET"):
        print("campaign run: " + status + " needs an approved decision", flush=True)
        return 2
    if status == "RUNNING":
        print("campaign run: already RUNNING", flush=True)
        return 2
    if status == "COMPLETE":
        print("campaign run: already COMPLETE", flush=True)
        return 0

    pilot_tasks = budget["pilot_tasks"]
    pilot_cap = limits["pilot_cap_minutes"]
    overhead = limits["overhead_minutes"]
    hard_cap = budget["hard_cap_hours"]
    pilot_max = budget["pilot_max_hours"]
    pause = budget["pause_projection_hours"]
    scope_n = scope["n_tasks"] if scope else pilot_tasks
    blocks = plan["blocks"][:scope_n]
    deadline = deps.clock() + timedelta(hours=hours)
    first_commit = st.get("first_commit") or deps.commit(root)
    excluded_units = [list(x) for x in st.get("excluded_units", [])]
    book.write_status(
        root, name, status="RUNNING", first_commit=first_commit, excluded_units=excluded_units
    )
    night_start = deps.clock()
    pilot_json = _read_pilot_json(root)
    final_status, stop_reason, link_unverified = "STOPPED", None, False

    try:
        for bi, block in enumerate(blocks):
            units = book.units_map(book.load_records(root, name))
            if book.block_complete(block, units, excluded_units):
                continue
            bcap = (
                block["cap_minutes"]
                if block["pilot"]
                else (scope["cap_minutes"] if scope else pilot_cap)
            )
            now, lh = deps.clock(), deps.ledger_hours()
            remaining_block = sum(
                not book.unit_settled(
                    units.get((block["task"], a, i), []), excluded_units, (block["task"], a, i)
                )
                for a, i in block["arm_order"]
            )
            if not budget_ok(lh, now, deadline, remaining_block, bcap, overhead, hard_cap):
                raise _NightStop("STOPPED", "hard-cap-or-deadline")
            if scope is None:
                completed_pilot = sum(
                    book.block_complete(b, units, excluded_units)
                    for b in plan["blocks"][:pilot_tasks]
                )
                if completed_pilot >= pilot_tasks:
                    raise _NightStop("INTERIM", "pilot-complete")
                if lh + 4 * (pilot_cap + overhead) / 60.0 > pilot_max:
                    raise _NightStop("INTERIM", "pilot-15h")
            else:
                completed = sum(book.block_complete(b, units, excluded_units) for b in blocks)
                ebh = expected_block_hours(plan, scope, units, excluded_units, budget, pilot_json)
                if ebh is not None:
                    proj = lh + (scope_n - completed) * ebh
                    if scope.get("over_soft_approved") and scope.get("approved_projection_hours"):
                        threshold = scope["approved_projection_hours"] + 5.0
                    else:
                        threshold = pause
                    if proj > threshold:
                        raise _NightStop("BUDGET", "projection")
            _check_link(deps)
            # a failed block load is not fatal: the executor retries per unit (R17)
            with contextlib.suppress(DockerError):
                deps.mgr.ensure(block["image"], block["image_id"])
            _run_block(name, block, bcap, overhead, hard_cap, deadline, deps, excluded_units)
            if bi + 1 < len(blocks):
                nb = blocks[bi + 1]
                nu = book.units_map(book.load_records(root, name))
                if not book.block_complete(nb, nu, excluded_units):
                    with contextlib.suppress(DockerError):
                        deps.mgr.ensure(nb["image"], nb["image_id"])
        units = book.units_map(book.load_records(root, name))
        all_done = all(book.block_complete(b, units, excluded_units) for b in blocks)
        if scope is None:
            completed_pilot = sum(
                book.block_complete(b, units, excluded_units) for b in plan["blocks"][:pilot_tasks]
            )
            final_status = "INTERIM" if completed_pilot >= pilot_tasks else "STOPPED"
            stop_reason = "pilot-complete" if final_status == "INTERIM" else "deadline"
        else:
            final_status = "COMPLETE" if all_done else "STOPPED"
            stop_reason = "scope-complete" if all_done else "deadline"
    except _NightStop as e:
        final_status, stop_reason = e.status, e.reason

    samples = read_link_samples(deps.link_file)
    counted = sum(1 for s in samples if s["counted"])
    if deps.link_file is not None and counted < 20:
        link_unverified = True
        if final_status != "ESCALATE":
            final_status, stop_reason = "ESCALATE", "link-unverified"
    _stop_sampler(deps)
    book.write_status(
        root,
        name,
        status=final_status,
        excluded_units=excluded_units,
        first_commit=first_commit,
        stop_reason=stop_reason,
        link_unverified=link_unverified,
    )
    _write_snapshot(
        deps,
        name,
        first_commit,
        night_start,
        deps.clock(),
        final_status,
        stop_reason,
        counted,
        link_unverified,
        hours,
    )
    print("CAMPAIGN " + name + " " + final_status + " reason=" + str(stop_reason), flush=True)
    return 3 if final_status == "ESCALATE" else 0


def _stop_sampler(deps):
    if deps.link_file is not None:
        Path(deps.link_file).with_suffix(".stop").write_text("")
    if deps.sampler_pid_file is not None and Path(deps.sampler_pid_file).exists():
        try:
            pid = int(Path(deps.sampler_pid_file).read_text().strip())
            os.kill(pid, signal.SIGTERM)
        except (OSError, ValueError):
            pass


def _write_snapshot(
    deps, name, commit, start, end, status, reason, counted, link_unverified, hours
):
    nd = deps.root / "data/bench/env/nights"
    nd.mkdir(parents=True, exist_ok=True)
    stamp = start.strftime("%Y%m%dT%H%M%SZ")
    snap = dict(
        schema=1,
        campaign=name,
        commit=commit,
        executor_model=deps.model_line(deps.root),
        baseline=deps.baseline,
        start_utc=start.isoformat(timespec="seconds"),
        end_utc=end.isoformat(timespec="seconds"),
        hours=hours,
        status=status,
        stop_reason=reason,
        counted_link_samples=counted,
        link_unverified=link_unverified,
    )
    (nd / (name + "-" + stamp + ".json")).write_text(json.dumps(snap, indent=1) + "\n")


def main(name, hours, link_file, sampler_pid_file) -> int:
    from ..run import env

    baseline = {}
    try:
        baseline = env.load_baseline()
    except OSError:
        baseline = {}
    deps = Deps(
        root=REPO_ROOT, link_file=link_file, sampler_pid_file=sampler_pid_file, baseline=baseline
    )
    return run_campaign(name, hours, deps=deps)
