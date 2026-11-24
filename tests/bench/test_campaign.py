"""T-111 S4: the campaign with a fake executor and a fake clock.

No GPU, no Docker: plan/arm order, resume, whole blocks, the deadline and R16 hard-cap
checks, the single R17 re-run and its budget refusal, the D13 pilot stopping rule, the
R16 projection (BUDGET), set-scope's refusals, effective results, every status value, the
R12 link rules (violation, ramp exception, pstate counting, the 20-sample minimum) and the
night preflight refusals (dirty frozen path, changed driver, unmounted /mnt/hdd).
"""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from smallbench import ledger, stats
from smallbench.campaign import book, preflight, run
from smallbench.run import record

REAL = Path(__file__).resolve().parents[2]
NAME = "milestone"


def good_record(**kw):
    ts = dict(
        (k, "2026-11-24T12:00:0" + str(i) + "+00:00") for i, k in enumerate(record.TIMESTAMPS)
    )
    rec = dict(
        schema=1,
        campaign=NAME,
        task="t0",
        arm="T",
        index=0,
        attempt=1,
        block_position=None,
        cap_minutes=20,
        overhead_minutes=6,
        timestamps=ts,
        agent_seconds=60.0,
        outcome="resolved",
        infra_kind=None,
        escalate=False,
        limit_hit=None,
        requests=[],
        request_totals={},
        max_context_tokens=100,
        props=dict(n_ctx_slot=65536, total_slots=1),
        telemetry={},
        link_samples=[],
        commit="c" * 40,
        executor_model="m",
        patch_sha256="a" * 64,
        ledger_id="id",
        server_seconds=100.0,
        image_id="sha256:x",
        dsh_exit_code=0,
        eval=dict(resolved=True),
        run_dir="/tmp/x",
        recorded_utc="2026-11-24T12:01:00+00:00",
    )
    rec.update(kw)
    return rec


def infra_record(**kw):
    rec = good_record(
        outcome="infrastructure-error",
        infra_kind="container",
        agent_seconds=None,
        timestamps=dict((k, None) for k in record.TIMESTAMPS),
        props=None,
        eval=None,
    )
    rec.update(kw)
    return rec


def write_rec(root, rec):
    record.write_record(book.runs_dir(root, NAME), rec)


def seed_ledger(root, hours):
    ledger.add("seed", hours * 3600.0, NAME, path=root / "ledger.jsonl")


class FakeMgr:
    def __init__(self):
        self.calls = []

    def ensure(self, name, expected_id=None):
        self.calls.append((name, expected_id))
        return dict(name=name, image_id=expected_id)


class FakeExec:
    """Writes a full record and a ledger line, advances the fake clock; behavior is
    (exit_code, outcome) per (task, arm, index, attempt)."""

    def __init__(self, root, ledger_path, clock, minutes=10, behavior=None):
        self.root = root
        self.ledger_path = ledger_path
        self.clock = clock
        self.minutes = minutes
        self.behavior = behavior
        self.calls = []

    def __call__(self, campaign, task, arm, index, cap, pos):
        rd = book.runs_dir(self.root, campaign)
        n = record.next_attempt(rd, task, arm, index)
        self.calls.append((task, arm, index, n, cap))
        code, outcome = self.behavior(task, arm, index, n) if self.behavior else (0, "resolved")
        if outcome == "infrastructure-error":
            rec = infra_record(
                task=task,
                arm=arm,
                index=index,
                attempt=n,
                cap_minutes=cap,
                block_position=pos,
                server_seconds=self.minutes * 60.0,
            )
        else:
            rec = good_record(
                task=task,
                arm=arm,
                index=index,
                attempt=n,
                cap_minutes=cap,
                block_position=pos,
                outcome=outcome,
                server_seconds=self.minutes * 60.0,
                agent_seconds=max(0.0, (self.minutes - 1) * 60.0),
            )
        write_rec(self.root, rec)
        ledger.add("run", self.minutes * 60.0, campaign, path=self.ledger_path)
        self.clock[0] += timedelta(minutes=self.minutes)
        return code


def make_run(root, minutes=10, behavior=None, link_file=None, start=None):
    lp = root / "ledger.jsonl"
    clock = [start or datetime(2026, 11, 24, tzinfo=UTC)]
    ex = FakeExec(root, lp, clock, minutes, behavior)
    deps = run.Deps(
        root=root,
        executor=ex,
        clock=lambda: clock[0],
        ledger_path=lp,
        mgr=FakeMgr(),
        link_file=link_file,
        commit=lambda r: "c" * 40,
        model_line=lambda r: "m",
    )
    return deps, ex, clock, lp


@pytest.fixture
def root(tmp_path):
    (tmp_path / "configs/bench").mkdir(parents=True)
    for f in ("limits.toml", "budget.toml"):
        shutil.copy(REAL / "configs/bench" / f, tmp_path / "configs/bench" / f)
    tasks = [
        dict(
            id="t" + str(i),
            repository="r/" + str(i % 4),
            image_id="sha256:" + str(i),
            licence="MIT",
        )
        for i in range(12)
    ]
    (tmp_path / "data/bench/sets").mkdir(parents=True)
    (tmp_path / "data/bench/sets/milestone.json").write_text(json.dumps(dict(tasks=tasks)))
    book.write_plan(
        NAME, root=tmp_path, task_images=dict(("t" + str(i), "img" + str(i)) for i in range(12))
    )
    return tmp_path


def status(root, lp=None):
    return book.status_line(NAME, root=root, ledger_path=lp or root / "ledger.jsonl")


def set_scope(root, n=12, cap=20, decision="E-021", over=False):
    return book.set_scope(NAME, n, cap, decision, over, root=root)


# --------------------------------------------------------------------- plan and arm order


def test_plan_order_pilot_cap_and_arm_order(root):
    plan = book.read_plan(root, NAME)
    assert [b["task"] for b in plan["blocks"]] == ["t" + str(i) for i in range(12)]
    assert [b["pilot"] for b in plan["blocks"]] == [True] * 8 + [False] * 4
    assert all(b["cap_minutes"] == 45 for b in plan["blocks"][:8])
    assert all(b["cap_minutes"] is None for b in plan["blocks"][8:])
    for b in plan["blocks"]:
        order = b["arm_order"]
        assert order == book.arm_order(b["position"])
        arms = [a for a, _ in order]
        assert arms[0] == arms[3] and arms[1] == arms[2] and arms[0] != arms[1]  # (a,b,b,a)
        assert sorted(arms) == ["S", "S", "T", "T"]
        assert [i for _, i in order] == [0, 0, 1, 1]
    assert book.arm_order(0) != book.arm_order(1)  # the coin varies with position
    assert book.arm_order(0) == book.arm_order(0)  # deterministic


def test_budget_ok_hard_cap_and_deadline():
    t0 = datetime(2026, 11, 24, tzinfo=UTC)
    assert run.budget_ok(0.0, t0, t0 + timedelta(hours=4), 4, 45, 6, 60.0)
    assert not run.budget_ok(58.0, t0, t0 + timedelta(hours=4), 4, 45, 6, 60.0)  # hard cap
    assert not run.budget_ok(0.0, t0, t0 + timedelta(hours=3), 4, 45, 6, 60.0)  # deadline
    assert run.budget_ok(59.0, t0, t0 + timedelta(hours=4), 1, 20, 6, 60.0)  # one attempt fits


# --------------------------------------------------------------------- status line


def test_status_unknown_campaign(root):
    line = book.status_line("nosuch", root=root, ledger_path=root / "ledger.jsonl")
    assert line == "CAMPAIGN nosuch NOT-STARTED tasks=0/0 runs=0 excluded=0 gpu_hours=0.00"


def test_every_status_value(root):
    for s in book.STATUSES:
        book.write_status(root, NAME, status=s)
        assert ("CAMPAIGN " + NAME + " " + s + " ") in status(root)
    book.write_status(root, NAME, status="RUNNING")
    assert status(root).startswith("CAMPAIGN milestone RUNNING tasks=0/8")


def test_status_counts_done_runs_excluded(root):
    deps, ex, clock, lp = make_run(root)
    run.run_campaign(NAME, 14, deps=deps)  # pilot -> INTERIM, 8 blocks, 32 runs
    line = status(root, lp)
    assert "INTERIM tasks=8/8 runs=32 excluded=0" in line
    assert "gpu_hours=5.33" in line


# --------------------------------------------------------------------- resume / whole blocks


def test_resume_skips_finished_units(root):
    plan = book.read_plan(root, NAME)
    for arm, index in plan["blocks"][0]["arm_order"]:
        write_rec(root, good_record(task="t0", arm=arm, index=index))
    deps, ex, clock, lp = make_run(root)
    run.run_campaign(NAME, 14, deps=deps)
    assert all(c[0] != "t0" for c in ex.calls)  # block 0 was already complete
    assert len(ex.calls) == 28  # the other 7 pilot blocks
    assert "INTERIM tasks=8/8" in status(root, lp)


def test_whole_blocks_only_and_deadline(root):
    deps, ex, clock, lp = make_run(root, minutes=10)
    rc = run.run_campaign(NAME, 4, deps=deps)  # one block fits, the next passes the deadline
    assert rc == 0
    assert "STOPPED tasks=1/8" in status(root, lp)
    rd = book.runs_dir(root, NAME)
    assert len(list(rd.glob("t0__*.json"))) == 4  # block 0 ran whole
    assert list(rd.glob("t1__*.json")) == []  # block 1 never started (no split block)
    assert book.read_status(root, NAME)["stop_reason"] == "hard-cap-or-deadline"


def test_complete_block_is_not_split_across_nights(root):
    deps, ex, clock, lp = make_run(root, minutes=10)
    run.run_campaign(NAME, 4, deps=deps)  # night 1: block 0 only
    deps2, ex2, clock2, lp2 = make_run(root, minutes=10, start=clock[0])
    run.run_campaign(NAME, 14, deps=deps2)  # night 2 resumes
    assert all(c[0] != "t0" for c in ex2.calls)
    assert "INTERIM tasks=8/8" in status(root, lp)


def complete_pilot(root, n=8):
    plan = book.read_plan(root, NAME)
    for b in plan["blocks"][:n]:
        for arm, index in b["arm_order"]:
            write_rec(root, good_record(task=b["task"], arm=arm, index=index, cap_minutes=45))


def write_pilot_json(root, block_hours, ledger_hours=10.0, completed=8):
    p = root / "data/bench/analysis/pilot.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    opt = dict(cap_minutes=20, projected_block_hours=block_hours)
    p.write_text(
        json.dumps(dict(ledger_hours=ledger_hours, completed_blocks=completed, options=[opt]))
    )


# --------------------------------------------------------------------- R17 re-run


def test_single_rerun_then_effective_result(root):
    def b(task, arm, index, n):
        return (4, "infrastructure-error") if n == 1 else (0, "resolved")

    deps, ex, clock, lp = make_run(root, behavior=b)
    run.run_campaign(NAME, 14, deps=deps)
    rd = book.runs_dir(root, NAME)
    assert (rd / "t0__S__0__a1.json").exists() and (rd / "t0__S__0__a2.json").exists()
    attempts = [json.loads(p.read_text()) for p in sorted(rd.glob("t0__S__0__a*.json"))]
    assert stats.effective_attempt(attempts)["outcome"] == "resolved"
    assert sum(1 for c in ex.calls if c[:3] == ("t0", "S", 0)) == 2  # one re-run only
    assert "INTERIM tasks=8/8" in status(root, lp)


def test_rerun_past_hard_cap_excludes_the_unit(root):
    complete_pilot(root)
    set_scope(root, n=12, cap=20)
    seed_ledger(root, 58.0)

    fa, fi = book.read_plan(root, NAME)["blocks"][8]["arm_order"][0]  # first unit of block 8

    def b(task, arm, index, n):
        return (
            (4, "infrastructure-error")
            if (task, arm, index, n) == ("t8", fa, fi, 1)
            else (0, "resolved")
        )

    deps, ex, clock, lp = make_run(root, minutes=20, behavior=b)
    run.run_campaign(NAME, 14, deps=deps)
    st = book.read_status(root, NAME)
    assert ["t8", fa, fi] in st["excluded_units"]  # re-run refused by R16 -> excluded
    rd = book.runs_dir(root, NAME)
    assert len(list(rd.glob("t8__" + fa + "__" + str(fi) + "__a*.json"))) == 1  # no re-run
    assert "excluded=1" in status(root, lp)
    assert book.block_complete(
        book.read_plan(root, NAME)["blocks"][8],
        book.units_map(book.load_records(root, NAME)),
        st["excluded_units"],
    )


def test_two_infrastructure_attempts_exclude_without_budget_refusal(root):
    def b(task, arm, index, n):
        return (4, "infrastructure-error")

    deps, ex, clock, lp = make_run(root, behavior=b)
    run.run_campaign(NAME, 14, deps=deps)
    rd = book.runs_dir(root, NAME)
    assert len(list(rd.glob("t0__S__0__a*.json"))) == 2
    assert "excluded=32" in status(root, lp)  # every pilot unit excluded (2 infra attempts)
    assert "INTERIM tasks=8/8" in status(root, lp)


# --------------------------------------------------------------------- ledger / pilot / hard cap


def test_open_ledger_start_counted_as_reservation(root):
    lp = root / "ledger.jsonl"
    ledger.start("spike", 51.0, NAME, path=lp)  # no end line
    assert ledger.total_seconds(lp) / 3600.0 == pytest.approx(51.0 / 60.0)
    deps, ex, clock, lp2 = make_run(root)
    assert deps.ledger_hours() == pytest.approx(51.0 / 60.0)


def test_interim_after_8_complete_blocks(root):
    deps, ex, clock, lp = make_run(root)
    run.run_campaign(NAME, 14, deps=deps)
    st = book.read_status(root, NAME)
    assert st["status"] == "INTERIM" and st["stop_reason"] == "pilot-complete"
    assert "tasks=8/8" in status(root, lp)


def test_interim_before_block_that_could_pass_15_hours(root):
    seed_ledger(root, 12.0)  # 12 + 4 x (45+6)/60 = 15.4 > 15
    deps, ex, clock, lp = make_run(root)
    run.run_campaign(NAME, 14, deps=deps)
    st = book.read_status(root, NAME)
    assert st["status"] == "INTERIM" and st["stop_reason"] == "pilot-15h"
    assert ex.calls == [] and "tasks=0/8" in status(root, lp)


def test_hard_cap_stops_the_campaign(root):
    complete_pilot(root)
    set_scope(root, n=12, cap=20)
    seed_ledger(root, 59.0)  # 59 + 4 x 26/60 > 60
    deps, ex, clock, lp = make_run(root, minutes=20)
    run.run_campaign(NAME, 14, deps=deps)
    st = book.read_status(root, NAME)
    assert st["status"] == "STOPPED" and st["stop_reason"] == "hard-cap-or-deadline"
    assert ex.calls == [] and "tasks=8/12 runs=32" in status(root, lp)


# --------------------------------------------------------------------- BUDGET projection


def test_budget_when_projection_passes_50(root):
    complete_pilot(root)
    set_scope(root, n=12, cap=20)
    write_pilot_json(root, block_hours=2.0)
    seed_ledger(root, 45.0)  # 45 + (12-8) x 2 = 53 > 50
    deps, ex, clock, lp = make_run(root, minutes=20)
    run.run_campaign(NAME, 14, deps=deps)
    st = book.read_status(root, NAME)
    assert st["status"] == "BUDGET" and st["stop_reason"] == "projection"
    assert list(book.runs_dir(root, NAME).glob("t8__*.json")) == []


def test_budget_over_soft_approved_uses_approved_plus_5(root):
    complete_pilot(root)
    set_scope(root, n=12, cap=20, over=True)
    book.write_status(root, NAME, status="STOPPED")
    scope = book.read_scope(root, NAME)
    scope["approved_projection_hours"] = 53.0
    (book.runs_dir(root, NAME) / "scope.json").write_text(json.dumps(scope))
    write_pilot_json(root, block_hours=2.0)
    seed_ledger(root, 45.0)  # projection 53 <= 53+5 -> runs
    deps, ex, clock, lp = make_run(root, minutes=20)
    run.run_campaign(NAME, 14, deps=deps)
    assert book.read_status(root, NAME)["status"] != "BUDGET"
    assert list(book.runs_dir(root, NAME).glob("t8__*.json"))  # block 8 ran


def test_budget_over_soft_approved_passes_approved_plus_5(root):
    complete_pilot(root)
    set_scope(root, n=12, cap=20, over=True)
    scope = book.read_scope(root, NAME)
    scope["approved_projection_hours"] = 53.0
    (book.runs_dir(root, NAME) / "scope.json").write_text(json.dumps(scope))
    write_pilot_json(root, block_hours=2.0)
    seed_ledger(root, 51.0)  # projection 59 > 53+5 -> BUDGET
    deps, ex, clock, lp = make_run(root, minutes=20)
    run.run_campaign(NAME, 14, deps=deps)
    assert book.read_status(root, NAME)["status"] == "BUDGET"


# --------------------------------------------------------------------- set-scope


def test_set_scope_refusals(root):
    with pytest.raises(ValueError):
        set_scope(root, cap=25)  # not a cap candidate
    with pytest.raises(ValueError):
        set_scope(root, decision="BAD")  # not E-NNN
    with pytest.raises(ValueError):
        set_scope(root, n=50)  # above the milestone size
    complete_pilot(root, 8)
    with pytest.raises(ValueError):
        set_scope(root, n=5)  # below the 8 completed pilot blocks


def test_set_scope_over_soft_target_needs_approval(root):
    write_pilot_json(root, block_hours=10.0, ledger_hours=10.0, completed=8)
    # projection for cap 20, N 12 = 10 + (12-8) x 10 = 50 > 45
    with pytest.raises(ValueError):
        set_scope(root, n=12, cap=20, over=False)
    scope = set_scope(root, n=12, cap=20, over=True)
    assert scope["over_soft_approved"] is True
    assert scope["approved_projection_hours"] == pytest.approx(50.0)
    assert scope["cap_minutes"] == 20 and scope["n_tasks"] == 12


def test_set_scope_moves_interim_to_stopped(root):
    deps, ex, clock, lp = make_run(root)
    run.run_campaign(NAME, 14, deps=deps)
    assert book.read_status(root, NAME)["status"] == "INTERIM"
    set_scope(root, n=12, cap=20)
    assert book.read_status(root, NAME)["status"] == "STOPPED"
    assert book.read_scope(root, NAME)["decision"] == "E-021"


def test_run_refuses_interim_without_scope(root):
    deps, ex, clock, lp = make_run(root)
    run.run_campaign(NAME, 14, deps=deps)  # -> INTERIM
    deps2, ex2, clock2, lp2 = make_run(root, start=clock[0])
    assert run.run_campaign(NAME, 14, deps=deps2) == 2
    assert ex2.calls == []


# --------------------------------------------------------------------- effective results


def test_effective_results_with_two_attempts(root):
    infra = infra_record(task="t0", arm="S", index=0, attempt=1)
    valid = good_record(task="t0", arm="S", index=0, attempt=2)
    assert stats.effective_attempt([infra, valid])["outcome"] == "resolved"
    assert book.unit_settled([infra, valid], [], ("t0", "S", 0))
    assert stats.effective_attempt([infra, infra_record(attempt=2)]) is None
    assert book.unit_settled([infra, infra_record(attempt=2)], [], ("t0", "S", 0))  # 2 attempts
    assert not book.unit_settled([infra], [], ("t0", "S", 0))  # one infra: still running
    assert book.unit_settled([infra], [["t0", "S", 0]], ("t0", "S", 0))  # budget-excluded


# --------------------------------------------------------------------- R12 link


def write_link(root, rows):
    p = root / "link.csv"
    lines = []
    for i, (g, w, pw, ps) in enumerate(rows):
        raw = str(g) + ", " + str(w) + ", " + format(pw, ".2f") + " W, " + ps
        lines.append("2026-11-24T12:00:" + format(i, "02d") + "+00:00\t" + raw)
    p.write_text("\n".join(lines) + "\n")
    return p


def test_link_violation_escalates(root):
    lf = write_link(root, [(3, 8, 70.0, "P1")])  # counted, not 4,8, no ramp before it
    deps, ex, clock, lp = make_run(root, link_file=lf)
    rc = run.run_campaign(NAME, 14, deps=deps)
    assert rc == 3
    st = book.read_status(root, NAME)
    assert st["status"] == "ESCALATE" and st["stop_reason"] == "link-violation"
    assert ex.calls == []  # nothing started after the violation


def test_link_ramp_exception_and_pstate_counting(root):
    rows = [(1, 8, 10.0, "P8")]  # uncounted idle
    rows += [(3, 8, 70.0, "P1")]  # counted violation directly after idle: the ramp, exempt
    rows += [(4, 8, 70.0, "P1")] * 23  # 23 good counted samples -> 24 counted total
    lf = write_link(root, rows)
    samples = run.read_link_samples(lf)
    assert unit_link_violations(samples) == []
    assert sum(1 for s in samples if s["counted"]) == 24
    deps, ex, clock, lp = make_run(root, link_file=lf)
    run.run_campaign(NAME, 14, deps=deps)
    assert book.read_status(root, NAME)["status"] == "INTERIM"  # not ESCALATE


def test_pstate_counts_even_at_low_power(root):
    from smallbench.run.unit import parse_link_sample

    assert parse_link_sample("4, 8, 10.00 W, P0", "t")["counted"]  # P0 counts
    assert parse_link_sample("1, 8, 10.00 W, P1", "t")["counted"]  # P1 counts, gen 1
    assert not parse_link_sample("1, 8, 10.00 W, P8", "t")["counted"]


def test_link_unverified_below_20_counted_samples(root):
    lf = write_link(root, [(4, 8, 70.0, "P1")] * 5)  # only 5 counted samples
    deps, ex, clock, lp = make_run(root, link_file=lf)
    rc = run.run_campaign(NAME, 14, deps=deps)
    assert rc == 3
    st = book.read_status(root, NAME)
    assert st["status"] == "ESCALATE" and st["stop_reason"] == "link-unverified"
    assert st["link_unverified"] is True
    assert len(ex.calls) == 32  # the night's records are kept


def unit_link_violations(samples):
    from smallbench.run.unit import link_violations

    return link_violations(samples)


# --------------------------------------------------------------------- preflight (S3)


def write_baseline(root, **over):
    b = dict((k, "x") for k in preflight.R13_KEYS)
    b.update(over)
    p = root / "data/bench/env/baseline.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(b))
    return b


def pf_deps(root, **kw):
    write_baseline(root)
    defaults = dict(
        pgrep=lambda pattern, exact=False: False,
        mounted=lambda: True,
        docker_ok=lambda: True,
        git=lambda args: "",
        current_identity=lambda: dict((k, "x") for k in preflight.R13_KEYS),
        quiet=lambda: 0,
        commit=lambda r: "c" * 40,
    )
    defaults.update(kw)
    return preflight.Deps(root=root, **defaults)


def test_preflight_ok_and_records_first_commit(root):
    ok, reason = preflight.check(NAME, pf_deps(root))
    assert ok and reason == "ok"
    assert book.read_status(root, NAME)["first_commit"] == "c" * 40


def test_preflight_refuses_other_jobs(root):
    ok, reason = preflight.check(
        NAME, pf_deps(root, pgrep=lambda p, exact=False: p == "smallbench campaign run")
    )
    assert not ok and "another benchmark night" in reason
    ok, reason = preflight.check(
        NAME, pf_deps(root, pgrep=lambda p, exact=False: p == "smallbench admit run")
    )
    assert not ok and "admission job" in reason
    ok, reason = preflight.check(
        NAME, pf_deps(root, pgrep=lambda p, exact=False: exact and p == "llama-server")
    )
    assert not ok and "llama-server" in reason


def test_preflight_refuses_unmounted_and_docker(root):
    ok, reason = preflight.check(NAME, pf_deps(root, mounted=lambda: False))
    assert not ok and "/mnt/hdd" in reason
    ok, reason = preflight.check(NAME, pf_deps(root, docker_ok=lambda: False))
    assert not ok and "Docker daemon" in reason


def test_preflight_refuses_dirty_frozen_path(root):
    deps = pf_deps(root, git=lambda args: " M src/smallbench/x.py" if args[0] == "status" else "")
    ok, reason = preflight.check(NAME, deps)
    assert not ok and "R14" in reason and "src/smallbench/x.py" in reason


def test_preflight_allows_dirty_data_but_refuses_committed_code(root):
    deps = pf_deps(root, git=lambda args: " M data/bench/x.json" if args[0] == "status" else "")
    assert preflight.check(NAME, deps)[0]  # data may change
    book.write_status(root, NAME, first_commit="old")
    deps = pf_deps(root, git=lambda args: "src/x.py" if args[0] == "diff" else "")
    ok, reason = preflight.check(NAME, deps)
    assert not ok and "R14" in reason and "since the first night" in reason


def test_preflight_changed_driver_escalates(root):
    cur = dict((k, "x") for k in preflight.R13_KEYS)
    cur["nvidia_driver"] = "y"
    deps = pf_deps(root, current_identity=lambda: cur)
    ok, reason = preflight.check(NAME, deps)
    assert not ok and "R13" in reason and "nvidia_driver" in reason
    assert book.read_status(root, NAME)["status"] == "ESCALATE"


def test_preflight_refuses_not_quiet(root):
    ok, reason = preflight.check(NAME, pf_deps(root, quiet=lambda: 1))
    assert not ok and "not quiet" in reason


def test_preflight_check_order(root):
    deps = pf_deps(root, pgrep=lambda p, exact=False: True, mounted=lambda: False)
    ok, reason = preflight.check(NAME, deps)
    assert not ok and "another benchmark night" in reason  # the first check wins


def test_preflight_refuses_escalate_status(root):
    book.write_status(root, NAME, status="ESCALATE")
    ok, reason = preflight.check(NAME, pf_deps(root))
    assert not ok and "approved decision" in reason


# --------------------------------------------------------------------- verify


def test_verify_complete(root):
    complete_pilot(root, 8)
    set_scope(root, n=8, cap=20)
    book.write_status(root, NAME, status="COMPLETE")
    code, problems = book.verify(NAME, root=root)
    assert code == 0 and problems == []


def test_verify_not_complete(root):
    complete_pilot(root, 8)
    set_scope(root, n=8, cap=20)
    book.write_status(root, NAME, status="STOPPED")
    assert book.verify(NAME, root=root)[0] == 1


def test_verify_missing_unit(root):
    complete_pilot(root, 8)
    set_scope(root, n=8, cap=20)
    book.write_status(root, NAME, status="COMPLETE")
    (book.runs_dir(root, NAME) / "t0__S__0__a1.json").unlink()
    code, problems = book.verify(NAME, root=root)
    assert code == 1 and problems


def test_verify_excluded_unit_is_ok(root):
    complete_pilot(root, 8)
    set_scope(root, n=8, cap=20)
    rd = book.runs_dir(root, NAME)
    (rd / "t0__S__0__a1.json").unlink()
    write_rec(root, infra_record(task="t0", arm="S", index=0, attempt=1))
    write_rec(root, infra_record(task="t0", arm="S", index=0, attempt=2))
    book.write_status(root, NAME, status="COMPLETE")
    assert book.verify(NAME, root=root)[0] == 0
