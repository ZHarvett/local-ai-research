"""T-209 S5: the Step 2 ledger options and Step 1's unchanged behaviour."""

from __future__ import annotations

import json

from smallbench import ledger


def test_step1_behaviour_without_ledger_options(tmp_path):
    path = tmp_path / "ledger.jsonl"
    ledger.add("one use", 60.0, path=path)
    start_id = ledger.start("a run", 10.0, path=path)
    ledger.end(start_id, 120.0, path=path)
    lines = [json.loads(x) for x in path.read_text().splitlines()]
    assert [x["kind"] for x in lines] == ["add", "start", "end"]
    assert all("op" not in x for x in lines)
    assert ledger.total_seconds(path) == 180.0


def test_kinds_counted_total_and_caps(tmp_path, monkeypatch):
    path = tmp_path / "step2.jsonl"
    ledger.add("recon", 16.0, path=path, kind="recon")
    ledger.add("scouting", 147.0, path=path, kind="scouting")
    start_id = ledger.start("a pilot run", 51.0, path=path, kind="pilot")
    ledger.end(start_id, 3600.0, path=path)
    kinds = ledger.kinds_seconds(path)
    assert set(kinds) == {"recon", "scouting", "pilot"}
    assert kinds["pilot"] == 3600.0
    counted = ledger.total_seconds(
        path, counted=True, counted_kinds=["pilot", "milestone", "tierb"]
    )
    assert counted == 3600.0
    assert ledger.total_seconds(path, kind="recon") == 16.0
    lines = [json.loads(x) for x in path.read_text().splitlines()]
    assert all("kind" in x and "op" in x for x in lines)
    start = next(x for x in lines if x["op"] == "start")
    assert start["kind"] == "pilot" and start["reserve_minutes"] == 51.0


def test_open_start_counts_its_reservation(tmp_path):
    path = tmp_path / "step2.jsonl"
    ledger.start("open", 30.0, path=path, kind="probe")
    assert ledger.total_seconds(path, kind="probe") == 1800.0
    assert ledger.kinds_seconds(path)["probe"] == 1800.0


def test_kinds_command_output(tmp_path, capsys, monkeypatch):
    from smallbench.commands import ledger as ledger_cli
    from smallbench.step2 import budget as budget_mod

    path = tmp_path / "step2.jsonl"
    ledger.add("recon", 16.0, path=path, kind="recon")
    monkeypatch.setattr(
        budget_mod,
        "load_budget",
        lambda *a, **k: {"counted": ["pilot", "milestone", "tierb"], "uncounted": {"recon": 4.0}},
    )
    args = type("A", (), {"ledger": path, "counted": False, "kind": None})()
    assert ledger_cli._total(args) == 0
    assert capsys.readouterr().out.strip() == "GPU_HOURS 0.00"
    args = type("A", (), {"ledger": path})()
    assert ledger_cli._kinds(args) == 0
    assert capsys.readouterr().out.strip() == "KIND recon hours=0.00 cap=4.00"
