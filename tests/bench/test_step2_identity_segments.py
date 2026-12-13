"""T-253 S2: decision-gated R23 identity entries follow a recorded segment (E-079)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from smallbench.step2 import cli_series, report, series, sessions

REPO = Path(__file__).resolve().parents[2]
DECISION = "E-079"


def _identity(**overrides) -> dict:
    out = {key: f"{key}-value" for key in series.SCALAR_IDENTITY}
    out["model_files"] = [
        {"path": "models/m.gguf", "sha256": "a" * 64, "bytes": 1, "mtime_ns": 1, "inode": 1}
    ]
    out.update(overrides)
    return out


def _clean(_args) -> str:
    return ""


def _base(tmp_path: Path) -> tuple[Path, dict]:
    root = tmp_path / "repo"
    (root / "configs/bench/step2").mkdir(parents=True)
    shutil.copy(REPO / "configs/bench/step2/series.toml", root / "configs/bench/step2/series.toml")
    baseline = _identity()
    path = root / "data/bench/env/step2-baseline.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps(baseline), encoding="utf-8")
    (root / "docs").mkdir()
    (root / "docs/decisions.md").write_text(
        "# Decisions\n\n## DECISION E-079 (2026-12-13T22:36:10Z)\n\nDECISION E-079\n",
        encoding="utf-8",
    )
    sessions.write_status(
        root,
        "s2-measured",
        status="STOPPED",
        first_commit="f" * 40,
        segments=[
            {
                "index": 1,
                "from_commit": "f" * 40,
                "to_commit": "1" * 40,
                "decision": DECISION,
                "paths": ["effortctl/src/effortctl/proxy.py", "src/smallbench/step2/series.py"],
                "at_utc": "2026-12-13T22:19:09+00:00",
            }
        ],
    )
    return root, baseline


def _rebaseline(root: Path, current: dict, *, decision=DECISION, dry_run=False, git=_clean):
    return series.rebaseline_identity(
        "s2-measured",
        decision,
        code_root=root,
        data_root=root,
        dry_run=dry_run,
        current=current,
        git=git,
    )


def test_existing_behavior_is_unchanged_when_no_entry_is_recorded(tmp_path: Path, monkeypatch):
    root, baseline = _base(tmp_path)
    monkeypatch.setattr(series, "collect_identity", lambda _root, full: dict(baseline))
    ok, detail, _ = series.compare_identity(root, full=True, series="s2-measured")
    assert (ok, detail) == (True, "match")


def test_refuses_without_a_segment(tmp_path: Path):
    root, _ = _base(tmp_path)
    sessions.write_status(root, "s2-measured", segments=[])
    with pytest.raises(ValueError, match="no authorized segment"):
        _rebaseline(root, _identity())


def test_refuses_an_unrecorded_decision(tmp_path: Path):
    root, _ = _base(tmp_path)
    with pytest.raises(ValueError, match="recorded decision"):
        _rebaseline(root, _identity(), decision="E-999")


def test_refuses_a_dirty_tree(tmp_path: Path):
    root, _ = _base(tmp_path)
    with pytest.raises(ValueError, match="not clean"):
        _rebaseline(root, _identity(), git=lambda _args: " M docs/notes.md\n")


def test_refuses_a_changed_system_field(tmp_path: Path):
    root, _ = _base(tmp_path)
    with pytest.raises(ValueError, match="kernel"):
        _rebaseline(root, _identity(kernel="9.9.9-other"))


def test_refuses_a_changed_model_hash(tmp_path: Path):
    root, _ = _base(tmp_path)
    changed = [{"path": "models/m.gguf", "sha256": "b" * 64, "bytes": 1, "mtime_ns": 1, "inode": 1}]
    with pytest.raises(ValueError, match="model models/m.gguf"):
        _rebaseline(root, _identity(model_files=changed))


def test_records_only_the_hash_of_a_changed_segment_path_and_the_start_passes(
    tmp_path: Path, monkeypatch
):
    root, baseline = _base(tmp_path)
    current = _identity(effortctl_sha256="new-effortctl")
    line = _rebaseline(root, current)
    assert line == "IDENTITY-REBASELINE s2-measured E-079 fields=effortctl_sha256"

    status = sessions.read_status(root, "s2-measured")
    entry = status["identity_entries"][-1]
    assert entry["index"] == 1
    assert entry["decision"] == DECISION
    assert entry["fields"] == ["effortctl_sha256"]
    assert entry["values"] == {"effortctl_sha256": "new-effortctl"}

    monkeypatch.setattr(series, "collect_identity", lambda _root, full: dict(current))
    ok, detail, _ = series.compare_identity(root, full=True, series="s2-measured")
    assert (ok, detail) == (True, "match")

    # The entry is what the comparison must use, so the raw baseline still differs.
    assert series.identity_diffs(baseline, current, full=True) == ["effortctl_sha256"]


def test_dry_run_prints_the_line_and_writes_nothing(tmp_path: Path):
    root, _ = _base(tmp_path)
    line = _rebaseline(root, _identity(effortctl_sha256="new-effortctl"), dry_run=True)
    assert line == "IDENTITY-REBASELINE s2-measured E-079 fields=effortctl_sha256"
    assert "identity_entries" not in sessions.read_status(root, "s2-measured")


def test_a_later_effortctl_change_without_a_new_entry_is_refused(tmp_path: Path, monkeypatch):
    root, _ = _base(tmp_path)
    _rebaseline(root, _identity(effortctl_sha256="new-effortctl"))

    newer = _identity(effortctl_sha256="newer-effortctl")
    monkeypatch.setattr(series, "collect_identity", lambda _root, full: dict(newer))
    ok, detail, _ = series.compare_identity(root, full=True, series="s2-measured")
    assert not ok
    assert "effortctl_sha256" in detail

    # The unrecorded change is also refused by the rebaseline itself: a rebaselineable
    # path changed after the newest segment, so authorize-change must run first.
    dirty_git = lambda args: (  # noqa: E731
        "effortctl/src/effortctl/proxy.py\n" if args[0] == "diff" else ""
    )
    with pytest.raises(ValueError, match="after the newest segment"):
        _rebaseline(root, newer, git=dirty_git)


def test_a_non_rebaselineable_frozen_change_does_not_block(tmp_path: Path):
    # T-253's own src/ change is committed before segment 2 exists; it hashes into no
    # rebaselineable field, so the dry-run must still pass (the card's acceptance item).
    root, _ = _base(tmp_path)
    other_frozen = lambda args: (  # noqa: E731
        "src/smallbench/step2/series.py\n" if args[0] == "diff" else ""
    )
    line = _rebaseline(root, _identity(effortctl_sha256="new"), git=other_frozen)
    assert line == "IDENTITY-REBASELINE s2-measured E-079 fields=effortctl_sha256"


def test_a_policies_change_after_the_newest_segment_is_refused(tmp_path: Path):
    # effortctl/policies hashes into effortctl_sha256 but is T-247 protected: a change
    # after the newest segment needs authorize-change, never an identity entry.
    root, _ = _base(tmp_path)
    policies = lambda args: (  # noqa: E731
        "effortctl/policies/v2.toml\n" if args[0] == "diff" else ""
    )
    with pytest.raises(ValueError, match="after the newest segment"):
        _rebaseline(root, _identity(effortctl_sha256="new"), git=policies)
    assert "identity_entries" not in sessions.read_status(root, "s2-measured")


def test_a_system_field_change_is_refused_before_and_after_an_entry(tmp_path: Path, monkeypatch):
    root, _ = _base(tmp_path)
    changed = _identity(kernel="9.9.9-other")
    with pytest.raises(ValueError, match="kernel"):
        _rebaseline(root, changed)
    assert "identity_entries" not in sessions.read_status(root, "s2-measured")

    _rebaseline(root, _identity(effortctl_sha256="new-effortctl"))
    with pytest.raises(ValueError, match="kernel"):
        _rebaseline(root, changed)

    monkeypatch.setattr(series, "collect_identity", lambda _root, full: dict(changed))
    ok, detail, _ = series.compare_identity(root, full=True, series="s2-measured")
    assert not ok
    assert "kernel" in detail


def test_status_and_report_list_the_entries(tmp_path: Path):
    root, _ = _base(tmp_path)
    _rebaseline(root, _identity(effortctl_sha256="new-effortctl"))

    line = series.status_line("s2-measured", code_root=root, data_root=root)
    assert "identity=1:E-079:effortctl_sha256=new-effortctl" in line
    assert line.endswith("segments=2")

    entries = report._identity_entries(root)
    assert entries[-1]["decision"] == DECISION
    assert entries[-1]["values"]["effortctl_sha256"] == "new-effortctl"


def test_cli_prints_the_line(tmp_path: Path, monkeypatch, capsys):
    root, _ = _base(tmp_path)
    monkeypatch.setattr(cli_series, "_roots", lambda: (root, root))
    monkeypatch.setattr(
        series, "collect_identity", lambda _root, full: _identity(effortctl_sha256="new-effortctl")
    )
    args = type("Args", (), {"series": "s2-measured", "decision": DECISION, "dry_run": True})()
    assert cli_series._rebaseline_identity(args) == 0
    assert capsys.readouterr().out.strip() == (
        "IDENTITY-REBASELINE s2-measured E-079 fields=effortctl_sha256"
    )
