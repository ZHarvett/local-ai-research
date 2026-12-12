"""T-247 S3: R24 segments — authorize-change, the start check, records, status and report."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

from smallbench.step2 import cli_series, record, report, series, sessions

REPO = Path(__file__).resolve().parents[2]
PROTECTED_PATHS = (
    "effortctl/policies/v2.toml",
    "configs/bench/step2/arms.toml",
    "configs/bench/step2/server/qwen4-64k.toml",
    "configs/bench/step2/model.toml",
    "configs/bench/step2/series.toml",
)
MILESTONE = [f"t{i}" for i in range(6)]


def _write(root: Path, rel: str, text: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def _git(root: Path, *args: str) -> str:
    done = subprocess.run(
        ["git", "-C", str(root), *args], capture_output=True, text=True, check=False
    )
    assert done.returncode == 0, done.stderr
    return done.stdout


def _commit(root: Path, message: str) -> str:
    _git(root, "add", "-A")
    _git(
        root,
        "-c",
        "user.name=test",
        "-c",
        "user.email=test@example.invalid",
        "commit",
        "-q",
        "-m",
        message,
    )
    return _git(root, "rev-parse", "HEAD").strip()


def _base(tmp_path: Path) -> tuple[Path, str]:
    """A temporary git repository with the Step 2 configs and a recorded E-070."""
    root = tmp_path / "repo"
    shutil.copytree(REPO / "configs/bench/step2", root / "configs/bench/step2")
    shutil.copy(REPO / "configs/harness.toml", root / "configs/harness.toml")
    _write(root, ".gitignore", "data/bench/cache/\ndata/logs/\n")
    _write(
        root,
        "data/bench/sets/dev.json",
        json.dumps({"tasks": [{"id": f"dev-{i}"} for i in range(10)]}) + "\n",
    )
    _write(
        root,
        "docs/decisions.md",
        "# Decisions\n\n## DECISION E-070 (2026-12-12T20:39:59Z)\n\nDECISION E-070\n",
    )
    _write(root, "docs/notes.md", "notes\n")
    _write(root, "src/smallbench/step2/series.py", "# runner\n")
    _write(root, "src/smallbench/step2/record.py", "# record\n")
    _write(root, "effortctl/policies/v2.toml", '[classes.first]\nlevel = "high"\n')
    _git(root, "init", "-q", "-b", "main")
    return root, _commit(root, "baseline")


@pytest.fixture()
def repo(tmp_path: Path) -> tuple[Path, str]:
    root, baseline = _base(tmp_path)
    sessions.write_status(
        root, "s2-devsmoke", status="STOPPED", reason="stop-request", first_commit=baseline
    )
    return root, baseline


def _authorize(root: Path, decision: str = "E-070"):
    return series.authorize_change("s2-devsmoke", decision, code_root=root, data_root=root)


def _change_and_commit(root: Path, rel: str) -> str:
    path = root / rel
    if path.exists():
        path.write_text(path.read_text(encoding="utf-8") + "# change\n", encoding="utf-8")
    else:
        _write(root, rel, "change\n")
    return _commit(root, f"change {rel}")


# --------------------------------------------------------------------------- refusals


def test_refuses_without_a_first_session(tmp_path: Path):
    root, _ = _base(tmp_path)
    with pytest.raises(ValueError, match="first session"):
        _authorize(root)


def test_refuses_an_unrecorded_decision(repo: tuple[Path, str]):
    root, _ = repo
    with pytest.raises(ValueError, match="recorded decision"):
        _authorize(root, "E-999")


def test_refuses_a_dirty_tree(repo: tuple[Path, str]):
    root, _ = repo
    _write(root, "docs/notes.md", "uncommitted\n")
    with pytest.raises(ValueError, match="not clean"):
        _authorize(root)


@pytest.mark.parametrize("rel", PROTECTED_PATHS)
def test_protected_path_needs_a_new_campaign(repo: tuple[Path, str], rel: str):
    root, _ = repo
    _change_and_commit(root, rel)
    with pytest.raises(ValueError, match="new campaign"):
        _authorize(root)


# --------------------------------------------------------------------------- the segment


def test_runner_only_change_is_authorized_and_r24_accepts_the_start(
    repo: tuple[Path, str], monkeypatch, capsys
):
    root, baseline = repo
    to_commit = _change_and_commit(root, "src/smallbench/step2/series.py")

    args = SimpleNamespace(series="s2-devsmoke", decision="E-070")
    monkeypatch.setattr(cli_series, "_roots", lambda: (root, root))
    assert cli_series._authorize_change(args) == 0
    assert capsys.readouterr().out.strip() == (
        f"R24-SEGMENT s2-devsmoke 1 {baseline}..{to_commit} E-070 src/smallbench/step2/series.py"
    )

    status = sessions.read_status(root, "s2-devsmoke")
    segment = status["segments"][-1]
    assert segment["index"] == 1
    assert segment["from_commit"] == baseline and segment["to_commit"] == to_commit
    assert segment["decision"] == "E-070"
    assert segment["paths"] == ["src/smallbench/step2/series.py"]
    assert series.r24_baseline(status) == to_commit
    assert series.r24_reason(root, series.r24_baseline(status)) is None

    # A later frozen change without an approved segment is refused again.
    _change_and_commit(root, "src/smallbench/step2/record.py")
    assert series.r24_reason(root, to_commit)


def test_runner_only_change_does_not_need_a_new_campaign_for_docs(repo: tuple[Path, str]):
    root, _ = repo
    _change_and_commit(root, "docs/notes.md")
    segment = _authorize(root)
    assert segment["paths"] == []


# --------------------------------------------------------------------------- records


def valid_record(campaign: str, task: str, arm: str, index: int, attempt: int) -> dict:
    stamps = [f"2026-12-09T10:00:{n:02d}+00:00" for n in range(1, 7)]
    return {
        "schema": record.SCHEMA,
        "campaign": campaign,
        "task": task,
        "arm": arm,
        "index": index,
        "attempt": attempt,
        "block_position": 0,
        "cap_minutes": 20,
        "overhead_minutes": 6,
        "timestamps": dict(zip(record.TIMESTAMPS, stamps, strict=True)),
        "agent_seconds": 600.0,
        "outcome": "resolved",
        "infra_kind": None,
        "escalate": False,
        "limit_hit": None,
        "proxy_mode": "passthrough",
        "policy": None,
        "policy_sha256": None,
        "arms": {},
        "mtp": None,
        "model_sha256": None,
        "server_sha256": None,
        "chat_template_sha256": None,
        "server_health_seconds": 1.0,
        "requests": [
            {"request_id": "r1", "kind": "main", "status_class": "ok", "prompt_n": 10, "cache_n": 0}
        ],
        "dsh_usages": [],
        "request_totals": {},
        "max_context_tokens": 10,
        "turn_end_reason": None,
        "compaction_events": 0,
        "compaction_completed": 0,
        "props": {"n_ctx_slot": 65536},
        "telemetry": {},
        "cpu_outside_run": {},
        "link_samples": [],
        "commit": "abc",
        "executor_model": "test-model",
        "patch_sha256": None,
        "patch_bytes": 0,
        "proxy_log_sha256": None,
        "ledger_id": None,
        "ledger_kind": "milestone",
        "server_seconds": 60.0,
        "image_id": None,
        "dsh_exit_code": 0,
        "eval": {"resolved": True},
        "run_dir": None,
        "recorded_utc": "2026-12-09T10:00:10+00:00",
    }


def test_run_records_carry_their_segment_and_check_record_accepts_both(repo: tuple[Path, str]):
    root, _ = repo
    _change_and_commit(root, "src/smallbench/step2/series.py")
    _authorize(root)

    runs = root / "data/bench/runs/s2-devsmoke"
    rec = valid_record("s2-devsmoke", "dev-0", "B", 0, 1)
    record.write_record(runs, rec)
    stored = json.loads((runs / "dev-0__B__0__a1.json").read_text(encoding="utf-8"))
    assert stored["segment"] == 1
    assert record.check_record(stored) == []

    old = valid_record("s2-devsmoke", "dev-1", "B", 0, 1)
    (runs / "dev-1__B__0__a1.json").write_text(json.dumps(old), encoding="utf-8")
    assert "segment" not in old
    assert record.check_record(old) == []


def test_status_lists_the_number_of_segments(repo: tuple[Path, str]):
    root, _ = repo
    _change_and_commit(root, "src/smallbench/step2/series.py")
    _authorize(root)
    line = series.status_line("s2-devsmoke", code_root=root, data_root=root)
    assert line.endswith("segments=2")


# --------------------------------------------------------------------------- the report


def _request(task: str, arm: str, index: int, tag: str) -> dict:
    return {
        "request_id": f"{task}-{arm}-{index}-{tag}",
        "kind": "main",
        "turn_class": "first",
        "prompt_n": 100,
        "cache_n": 0,
        "predicted_n": 50,
        "prompt_ms": 1000.0,
        "predicted_ms": 2000.0,
        "t_first_reasoning_delta": 0.5,
        "t_first_non_reasoning_delta": 1.5,
        "t_last_delta": 2.0,
        "effort": "high",
        "budget": None,
        "status_class": "ok",
        "reasoning_tokens": 100,
    }


def _report_record(task: str, arm: str, index: int) -> dict:
    return {
        "task": task,
        "arm": arm,
        "index": index,
        "attempt": 1,
        "outcome": "resolved",
        "cap_minutes": 20,
        "limit_hit": None,
        "agent_seconds": 600.0,
        "server_seconds": 660.0,
        "props": {"n_ctx_slot": 65536},
        "turn_end_reason": {"kind": "completed"},
        "compaction_events": 0,
        "patch_bytes": 20,
        "eval": {"resolved": True},
        "cpu_outside_run": {"mean": 1.0, "p95": 2.0},
        "infra_kind": None,
        "requests": [_request(task, arm, index, "main")],
    }


def test_report_lists_segments_with_runs_and_blocks(tmp_path: Path):
    root, baseline = _base(tmp_path)
    to_commit = "b" * 40
    sessions.write_status(
        root,
        "s2-measured",
        status="COMPLETE",
        reason="complete",
        first_commit=baseline,
        segments=[
            {
                "index": 1,
                "from_commit": baseline,
                "to_commit": to_commit,
                "decision": "E-070",
                "paths": ["src/smallbench/step2/series.py"],
                "at_utc": "2026-12-12T20:40:00+00:00",
            }
        ],
    )
    _write(
        root,
        "data/bench/runs/s2-measured/scope.json",
        json.dumps(
            {
                "campaign": "s2-measured",
                "cap_minutes": 20,
                "tierb_runs_per_arm": 2,
                "rule": "R26",
                "decision": None,
                "set_utc": "2026-12-09T00:00:00+00:00",
            }
        ),
    )
    runs = root / "data/bench/runs/s2-milestone"
    runs.mkdir(parents=True, exist_ok=True)
    for position, task in enumerate(MILESTONE):
        for arm in ("B", "E"):
            for index in (0, 1):
                rec = _report_record(task, arm, index)
                if position >= len(MILESTONE) - 2:
                    rec["segment"] = 1
                name = f"{task}__{arm}__{index}__a1.json"
                (runs / name).write_text(json.dumps(rec), encoding="utf-8")

    analysis = report.analyze_campaign(
        "s2-milestone",
        root=root,
        data_root=root,
        aft_resamples=40,
        share_resamples=100,
        bootstrap_resamples=100,
    )
    assert [s["index"] for s in analysis["segments"]] == [0, 1]
    assert analysis["segments"][1]["decision"] == "E-070"
    assert analysis["segments"][0]["runs"] == {"B": 8, "E": 8}
    assert analysis["segments"][1]["runs"] == {"B": 4, "E": 4}
    assert analysis["segments"][0]["blocks"] == {"B": 4, "E": 4}
    assert analysis["segments"][1]["blocks"] == {"B": 2, "E": 2}

    text = (root / "reports/step2/s2-milestone.md").read_text(encoding="utf-8")
    assert "## Segments (R24)" in text
    assert "E-070" in text
    assert "src/smallbench/step2/series.py" in text
