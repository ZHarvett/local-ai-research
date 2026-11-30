"""T-110 S4: the R9/R10 report and the B1-B6 criteria checks."""

from __future__ import annotations

import json

import pytest

from smallbench import cli, criteria, report


def rec(
    task,
    arm,
    index,
    outcome="resolved",
    agent_s=600.0,
    *,
    attempt=1,
    cap=45,
    limit_hit=None,
    infra_kind=None,
    server_s=None,
    props=None,
    ctx=None,
):
    if outcome == "infrastructure-error":
        agent_s = None
    return {
        "task": task,
        "arm": arm,
        "index": index,
        "attempt": attempt,
        "outcome": outcome,
        "agent_seconds": agent_s,
        "cap_minutes": cap,
        "limit_hit": limit_hit,
        "infra_kind": infra_kind if outcome == "infrastructure-error" else None,
        "server_seconds": (agent_s + 120.0)
        if server_s is None and agent_s is not None
        else server_s,
        "props": {"n_ctx_slot": 65536, "total_slots": 1} if props is None else props,
        "requests": [],
        "usage_totals": {
            "steps": 1,
            "input_tokens": 100,
            "output_tokens": 50,
            "cache_read_tokens": 0,
        },
        "telemetry": {
            "peak_vram_mib": 15000,
            "majflt_growth": 0,
            "vmswap_growth_kib": 0,
            "pswpin_growth": 0,
        },
        "max_context_tokens": 10000 if ctx is None else ctx,
    }


def block(task, outcomes_times, **kw):
    units = [("S", 0), ("S", 1), ("T", 0), ("T", 1)]
    return [
        rec(task, a, i, o, t, **kw) for (a, i), (o, t) in zip(units, outcomes_times, strict=True)
    ]


def write_records(runs_dir, records):
    runs_dir.mkdir(parents=True, exist_ok=True)
    for r in records:
        name = f"{r['task']}__{r['arm']}__{r['index']}__a{r['attempt']}.json"
        (runs_dir / name).write_text(json.dumps(r), encoding="utf-8")


def make_campaign(
    root,
    *,
    records,
    milestone,
    dev=(),
    scope=None,
    status="COMPLETE",
    admission=None,
    ledger_hours=1.0,
    campaign="milestone",
):
    runs = root / "data" / "bench" / "runs" / campaign
    write_records(runs, records)
    (runs / "scope.json").write_text(
        json.dumps(scope or {"cap_minutes": 45, "n_tasks": len(milestone)})
    )
    (runs / "status.json").write_text(json.dumps({"status": status}))
    sets_dir = root / "data" / "bench" / "sets"
    sets_dir.mkdir(parents=True, exist_ok=True)
    for kind, ids in (("milestone", milestone), ("dev", dev)):
        tasks = [
            {"id": t, "repository": "o/n", "image_id": "sha256:x", "licence": "MIT"} for t in ids
        ]
        (sets_dir / f"{kind}.json").write_text(json.dumps({"tasks": tasks, "sha256": "x"}))
    adm = root / "data" / "bench" / "admission"
    adm.mkdir(parents=True, exist_ok=True)
    if admission is None:
        admission = [
            {
                "task": t,
                "set": "milestone",
                "verdict": "admitted",
                "checks": {c: {"pass": True} for c in "abcdefg"},
            }
            for t in milestone
        ] + [
            {
                "task": t,
                "set": "dev",
                "verdict": "admitted",
                "checks": {c: {"pass": True} for c in "abcdefg"},
            }
            for t in dev
        ]
    with (adm / "records.jsonl").open("w") as f:
        for r in admission:
            f.write(json.dumps(r) + "\n")
    ledger = root / "data" / "bench" / "gpu-ledger.jsonl"
    ledger.write_text(
        json.dumps({"kind": "add", "what": "test", "seconds": ledger_hours * 3600.0}) + "\n"
    )
    return runs


def test_rescore_applies_decided_cap():
    records = [rec("t0", "S", 0, "resolved", 2000.0), rec("t0", "S", 1, "resolved", 600.0)]
    tasks, excluded, infra, valid = report.build_tasks(records, 30)
    assert tasks["t0"]["S"][0] == {"resolved": False, "t": 1800.0}
    assert tasks["t0"]["S"][1] == {"resolved": True, "t": 600.0}
    assert excluded == [] and infra == []


def test_rescore_rejects_cap_above_run_cap():
    with pytest.raises(ValueError, match="R18"):
        report.build_tasks([rec("t0", "S", 0, "resolved", 600.0, cap=20)], 30)


def test_results_labelled_and_extras_exploratory(tmp_path):
    records = block("t0", [("resolved", 600.0)] * 2 + [("unresolved", 600.0)] * 2)
    make_campaign(tmp_path, records=records, milestone=["t0"])
    report.analyze_campaign("milestone", root=tmp_path)
    md = (tmp_path / "reports" / "bench" / "milestone.md").read_text()
    assert "## Results (R10)" in md
    assert "Primary" in md and "Secondary" in md
    assert "Exploratory extras (R9; not results)" in md
    assert "Per-arm summary (exploratory" in md
    assert "Context beside this table" in md
    assert "per-slot ctx=65536" in md
    assert "<!-- sources:" in md


def test_report_labels_agent_time_items(tmp_path):
    # E-035 rule 2(a)/(d): every agent-time heading and table carries the label, and the
    # Sensitivity table restates N (fail-closed fixture, cap 20).
    records = block("t0", [("resolved", 600.0)] * 4)
    make_campaign(
        tmp_path,
        records=records,
        milestone=["t0"],
        scope={"cap_minutes": 20, "n_tasks": 1},
    )
    report.analyze_campaign("milestone", root=tmp_path)
    md = (tmp_path / "reports" / "bench" / "milestone.md").read_text()
    assert (
        "### Secondary: agent-time ratio (exp of mean ln t difference; "
        "agent time, capped at 20 minutes)" in md
    )
    assert "The ln_t row is agent time, capped at 20 minutes; N = 1 included tasks." in md


def test_report_states_pooled_cap_share(tmp_path):
    # E-035 rule 2(b): after R18, 2 of 4 effective runs have no time left above the 20-min cap.
    records = block(
        "t0",
        [
            ("resolved", 600.0),
            ("unresolved", 1200.0),
            ("resolved", 1800.0),
            ("unresolved", 600.0),
        ],
    )
    make_campaign(
        tmp_path,
        records=records,
        milestone=["t0"],
        scope={"cap_minutes": 20, "n_tasks": 1},
    )
    a = report.analyze_campaign("milestone", root=tmp_path)
    assert a["cap_share"] == {"at_cap": 2, "n_runs": 4, "share": 0.5}
    md = (tmp_path / "reports" / "bench" / "milestone.md").read_text()
    assert "2 of 4 effective runs (50.0%)" in md
    assert "including pilot runs re-scored from the 45-minute pilot cap" in md


def test_new_tokens_per_turn_is_uncached_input_over_steps():
    # E-033 rule 4a: input 12, cache 40, output 3, steps 2 -> new 6.0, generated 1.5
    r = rec("t0", "S", 0)
    r["usage_totals"] = {
        "steps": 2,
        "input_tokens": 12,
        "output_tokens": 3,
        "cache_read_tokens": 40,
    }
    e = report.extras_by_arm([r])["S"]
    assert e["new_tokens_per_turn"] == 6.0
    assert e["generated_tokens_per_turn"] == 1.5


def test_new_tokens_per_turn_with_zero_cache_reads():
    # E-033 rule 4c: the existing cache-read-0 fixtures keep their values.
    e = report.extras_by_arm([rec("t0", "S", 0)])["S"]
    assert e["new_tokens_per_turn"] == 100.0
    assert e["generated_tokens_per_turn"] == 50.0


def test_cache_reuse_is_share_of_whole_prompt():
    # E-033 rule 4b: prompt_n and cache_n are disjoint, so the share divides by their sum.
    r = rec("t0", "S", 0)
    r["requests"] = [{"prompt_n": 30, "cache_n": 70}]
    assert report.extras_by_arm([r])["S"]["cache_reuse"] == 0.7


def test_excluded_units_and_infra_separate(tmp_path):
    records = block("t0", [("resolved", 600.0)] * 4)
    records += [
        rec(
            "t1", "S", 0, "infrastructure-error", infra_kind="container", attempt=1, server_s=300.0
        ),
        rec(
            "t1", "S", 0, "infrastructure-error", infra_kind="container", attempt=2, server_s=300.0
        ),
    ]
    make_campaign(tmp_path, records=records, milestone=["t0", "t1"])
    a = report.analyze_campaign("milestone", root=tmp_path)
    assert any(u["task"] == "t1" and u["reason"] == "container" for u in a["excluded_units"])
    assert a["infra_attempts"]["count"] == 2
    assert a["infra_attempts"]["server_seconds"] == pytest.approx(600.0)
    md = (tmp_path / "reports" / "bench" / "milestone.md").read_text()
    assert "Excluded units" in md and "container" in md
    assert "Infrastructure-error attempts" in md


def test_variance_gated_until_complete(tmp_path):
    records = block("t0", [("resolved", 600.0)] * 4)
    records += block("t1", [("resolved", 600.0)] * 2 + [("unresolved", 600.0)] * 2)
    make_campaign(tmp_path, records=records, milestone=["t0", "t1"], status="INTERIM")
    a = report.analyze_campaign("milestone", root=tmp_path)
    assert a["comparison"]["variance"]["gated"] is True
    md = (tmp_path / "reports" / "bench" / "milestone.md").read_text()
    assert "Not yet computed" in md
    make_campaign(tmp_path, records=records, milestone=["t0", "t1"], status="COMPLETE")
    a2 = report.analyze_campaign("milestone", root=tmp_path)
    assert "gated" not in a2["comparison"]["variance"]
    assert "outcome" in a2["comparison"]["variance"]


def test_ratio_not_defined_when_rs_zero(tmp_path):
    records = block("t0", [("unresolved", 600.0)] * 2 + [("resolved", 600.0)] * 2)
    make_campaign(tmp_path, records=records, milestone=["t0"])
    a = report.analyze_campaign("milestone", root=tmp_path)
    assert a["comparison"]["ratio"]["value"] is None
    md = (tmp_path / "reports" / "bench" / "milestone.md").read_text()
    assert "not defined" in md


def test_missing_scope_raises(tmp_path):
    runs = tmp_path / "data" / "bench" / "runs" / "milestone"
    write_records(runs, block("t0", [("resolved", 600.0)] * 4))
    with pytest.raises(ValueError, match="scope"):
        report.analyze_campaign("milestone", root=tmp_path)


def test_b1_pass(tmp_path):
    records = block("t0", [("resolved", 600.0)] * 4) + block("t1", [("resolved", 600.0)] * 4)
    make_campaign(tmp_path, records=records, milestone=["t0", "t1"])
    ok, reason = criteria.check("B1", "milestone", root=tmp_path)
    assert ok, reason


def test_b1_fail_incomplete_unit(tmp_path):
    records = block("t0", [("resolved", 600.0)] * 4)
    records += [rec("t1", "S", 0), rec("t1", "S", 1), rec("t1", "T", 0)]  # T1 unit absent
    make_campaign(tmp_path, records=records, milestone=["t0", "t1"])
    ok, reason = criteria.check("B1", "milestone", root=tmp_path)
    assert not ok and "effective result" in reason


def test_b1_fail_excluded_over_5pct(tmp_path):
    records = block("t0", [("resolved", 600.0)] * 4) + block("t1", [("resolved", 600.0)] * 4)
    records = [
        r for r in records if not (r["task"] == "t1" and r["arm"] == "S" and r["index"] == 0)
    ]
    records += [
        rec("t1", "S", 0, "infrastructure-error", infra_kind="container", attempt=1),
        rec("t1", "S", 0, "infrastructure-error", infra_kind="container", attempt=2),
    ]
    make_campaign(tmp_path, records=records, milestone=["t0", "t1"])
    ok, reason = criteria.check("B1", "milestone", root=tmp_path)
    assert not ok and "5%" in reason


def test_b2_pass(tmp_path):
    make_campaign(
        tmp_path, records=block("t0", [("resolved", 600.0)] * 4), milestone=["t0"], dev=["d0"]
    )
    ok, reason = criteria.check("B2", "milestone", root=tmp_path)
    assert ok, reason


def test_b2_fail_missing_admission(tmp_path):
    make_campaign(
        tmp_path, records=block("t0", [("resolved", 600.0)] * 4), milestone=["t0"], admission=[]
    )
    ok, reason = criteria.check("B2", "milestone", root=tmp_path)
    assert not ok


def test_b3_pass(tmp_path):
    make_campaign(tmp_path, records=block("t0", [("resolved", 600.0)] * 4), milestone=["t0"])
    ok, reason = criteria.check("B3", "milestone", root=tmp_path)
    assert ok, reason


def test_b3_fail_wrong_context(tmp_path):
    records = block("t0", [("resolved", 600.0)] * 4)
    records[0]["props"] = {"n_ctx_slot": 32768, "total_slots": 2}
    make_campaign(tmp_path, records=records, milestone=["t0"])
    ok, reason = criteria.check("B3", "milestone", root=tmp_path)
    assert not ok and "65536" in reason


def _analyzed(tmp_path, records, milestone, **kw):
    make_campaign(tmp_path, records=records, milestone=milestone, **kw)
    report.analyze_campaign("milestone", root=tmp_path)


def test_b4_fail_outside_window(tmp_path):
    records = block("t0", [("resolved", 600.0)] * 2 + [("unresolved", 600.0)] * 2)  # R_T = 0
    _analyzed(tmp_path, records, ["t0"])
    ok, reason = criteria.check("B4", "milestone", root=tmp_path)
    assert not ok and "outside" in reason


def test_b4_boundaries_inclusive(tmp_path):
    for n_res, expect in [(1, True), (4, True), (0, False), (5, False)]:
        records = []
        for j in range(5):
            t_res = "resolved" if j < n_res else "unresolved"
            records += block(f"t{j}", [("resolved", 600.0)] * 2 + [(t_res, 600.0)] * 2)
        make_campaign(tmp_path, records=records, milestone=[f"t{j}" for j in range(5)])
        report.analyze_campaign("milestone", root=tmp_path)
        ok, reason = criteria.check("B4", "milestone", root=tmp_path)
        assert ok is expect, (n_res, reason)


def test_b5_pass_when_complete(tmp_path):
    records = block("t0", [("resolved", 600.0)] * 4)
    records += block("t1", [("resolved", 600.0)] * 2 + [("unresolved", 600.0)] * 2)
    _analyzed(tmp_path, records, ["t0", "t1"], status="COMPLETE")
    ok, reason = criteria.check("B5", "milestone", root=tmp_path)
    assert ok, reason


def test_b5_fail_not_complete(tmp_path):
    records = block("t0", [("resolved", 600.0)] * 4)
    _analyzed(tmp_path, records, ["t0"], status="INTERIM")
    ok, reason = criteria.check("B5", "milestone", root=tmp_path)
    assert not ok and "COMPLETE" in reason


def test_b6_pass(tmp_path):
    make_campaign(
        tmp_path,
        records=block("t0", [("resolved", 600.0)] * 4),
        milestone=["t0"],
        ledger_hours=10.0,
    )
    ok, reason = criteria.check("B6", "milestone", root=tmp_path)
    assert ok, reason


def test_b6_fail_over_cap(tmp_path):
    make_campaign(
        tmp_path,
        records=block("t0", [("resolved", 600.0)] * 4),
        milestone=["t0"],
        ledger_hours=61.0,
    )
    ok, reason = criteria.check("B6", "milestone", root=tmp_path)
    assert not ok and "60" in reason


def test_unknown_criterion_raises():
    with pytest.raises(ValueError, match="B1-B6"):
        criteria.check("B9", "milestone")


def test_cli_check_line_and_exit(tmp_path, capsys, monkeypatch):
    make_campaign(
        tmp_path,
        records=block("t0", [("resolved", 600.0)] * 4),
        milestone=["t0"],
        ledger_hours=10.0,
    )
    monkeypatch.setattr(criteria, "REPO_ROOT", tmp_path)
    rc = cli.main(["criteria", "check", "B6", "--campaign", "milestone"])
    assert rc == 0
    assert capsys.readouterr().out.strip() == "B6 PASS"
    make_campaign(
        tmp_path,
        records=block("t0", [("resolved", 600.0)] * 4),
        milestone=["t0"],
        ledger_hours=61.0,
    )
    rc = cli.main(["criteria", "check", "B6", "--campaign", "milestone"])
    assert rc == 1
    assert capsys.readouterr().out.strip().startswith("B6 FAIL")
