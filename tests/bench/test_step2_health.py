"""T-210 S5: scripts/step2-health.py with constructed situations (no GPU)."""

from __future__ import annotations

import importlib.util
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[2]
HEALTH = REPO / "scripts/step2-health.py"
NOW = time.time()

FIXED_BUDGET = """\
hard_cap_hours = 80.0
soft_target_hours = 65.0
pilot_max_hours = 20.0
counted = ["pilot", "milestone", "tierb"]

[uncounted]
recon = 4.0
scouting = 4.0
gate = 1.0
probe = 6.0
devsmoke = 9.0
policy = 9.0
setup = 0.5
quant = 30.0
"""


def load_module():
    spec = importlib.util.spec_from_file_location("step2_health", HEALTH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def make_root(tmp_path: Path, series: str = "s2-devsmoke") -> Path:
    root = tmp_path
    config = root / "configs/bench/step2/budget.toml"
    config.parent.mkdir(parents=True, exist_ok=True)
    config.write_text(FIXED_BUDGET)
    server = root / "configs/bench/step2/server/qwen4-64k.toml"
    server.parent.mkdir(parents=True, exist_ok=True)
    server.write_text((REPO / "configs/bench/step2/server/qwen4-64k.toml").read_text())
    state = root / "data/bench/cache/step2-series" / series
    state.mkdir(parents=True, exist_ok=True)
    (state / "heartbeat").write_text("now\n")
    (root / "data/bench/env/step2-sessions").mkdir(parents=True, exist_ok=True)
    return root


def write_status(root: Path, series: str, **fields) -> None:
    path = root / "data/bench/cache/step2-series" / series / "status.json"
    path.write_text(json.dumps({"series": series, **fields}))
    (path.parent / "heartbeat").write_text("now\n")


def fake_bin(tmp_path: Path, used: int = 1000, total: int = 16000, pmon: str = "") -> Path:
    directory = tmp_path / "fakebin"
    directory.mkdir()
    script = directory / "nvidia-smi"
    script.write_text(
        "#!/bin/sh\n"
        'case "$*" in\n'
        f'  *query-gpu*) echo "{used}, {total}" ;;\n'
        f'  *pmon*) echo "{pmon}" ;;\n'
        "  *) echo 'CUDA Version: 13.0' ;;\n"
        "esac\n"
    )
    script.chmod(0o755)
    return directory


def run_health(root: Path, *, series: str | None = None, path: str | None = None):
    argv = [sys.executable, str(HEALTH), "--root", str(root)]
    if series:
        argv += ["--series", series]
    env = {**os.environ, "PATH": path} if path else {**os.environ}
    return subprocess.run(argv, capture_output=True, text=True, env=env)


def last_line(stdout: str) -> str:
    return stdout.strip().splitlines()[-1]


def test_last_line_format_and_no_series(tmp_path):
    root = make_root(tmp_path)
    shutil.rmtree(root / "data/bench/cache/step2-series")
    result = run_health(root)
    assert result.returncode == 0
    assert last_line(result.stdout) == "HEALTH STOPPED no-series"


def test_stopped_stale(tmp_path):
    root = make_root(tmp_path)
    write_status(root, "s2-devsmoke", status="RUNNING", reason="none")
    (root / "data/bench/cache/step2-series/s2-devsmoke/runner.pid").write_text("999999\n")
    result = run_health(root)
    assert last_line(result.stdout) == "HEALTH STOPPED STALE"


def test_stopped_interim(tmp_path):
    root = make_root(tmp_path)
    write_status(root, "s2-devsmoke", status="INTERIM", reason="interim")
    result = run_health(root)
    assert last_line(result.stdout) == "HEALTH STOPPED INTERIM:interim"


def test_stalled(tmp_path):
    root = make_root(tmp_path)
    write_status(root, "s2-devsmoke", status="RUNNING", reason="none")
    state = root / "data/bench/cache/step2-series/s2-devsmoke"
    (state / "runner.pid").write_text(f"{os.getpid()}\n")
    old = NOW - 600
    os.utime(state / "heartbeat", (old, old))
    result = run_health(root)
    assert last_line(result.stdout) == "HEALTH STALLED heartbeat"


def test_ok(tmp_path):
    root = make_root(tmp_path)
    write_status(root, "s2-devsmoke", status="RUNNING", reason="none")
    state = root / "data/bench/cache/step2-series/s2-devsmoke"
    (state / "runner.pid").write_text(f"{os.getpid()}\n")
    result = run_health(root, path=f"{fake_bin(tmp_path)}:/usr/bin:/bin")
    assert last_line(result.stdout) == "HEALTH OK", result.stdout


def test_warning_log_error(tmp_path):
    root = make_root(tmp_path)
    log = tmp_path / "session.log"
    log.write_text("RECORD ok\nTraceback (most recent call last):\n")
    write_status(root, "s2-devsmoke", status="RUNNING", reason="none", current={"log": str(log)})
    state = root / "data/bench/cache/step2-series/s2-devsmoke"
    (state / "runner.pid").write_text(f"{os.getpid()}\n")
    result = run_health(root, path=f"{fake_bin(tmp_path)}:/usr/bin:/bin")
    assert last_line(result.stdout) == "HEALTH WARNING log-error", result.stdout


def test_warning_low_vram(tmp_path):
    root = make_root(tmp_path)
    attempt = tmp_path / "attempt"
    attempt.mkdir()
    (attempt / "telemetry.csv").write_text("t_epoch,gpu_mem_used_mib\n1,15900\n2,15800\n")
    write_status(
        root, "s2-devsmoke", status="RUNNING", reason="none", current={"attempt_dir": str(attempt)}
    )
    state = root / "data/bench/cache/step2-series/s2-devsmoke"
    (state / "runner.pid").write_text(f"{os.getpid()}\n")
    result = run_health(root, path=f"{fake_bin(tmp_path, used=15900, total=16000)}:/usr/bin:/bin")
    assert last_line(result.stdout) == "HEALTH WARNING low-vram", result.stdout


def test_warning_slow_tokens(tmp_path):
    root = make_root(tmp_path)
    run_dir = tmp_path / "run"
    run_dir.mkdir()
    (run_dir / "server.log").write_text(
        "eval time = 1000.00 ms / 10 tokens ( 10.00 ms per token )\n"
    )
    (root / "docs/recon/step2").mkdir(parents=True)
    (root / "docs/recon/step2/speed-gate.md").write_text("SPEED median_tps=40.0 n=5\n")
    write_status(
        root,
        "s2-devsmoke",
        status="RUNNING",
        reason="none",
        current={"server_run_dir": str(run_dir), "server_port": 1},
    )
    state = root / "data/bench/cache/step2-series/s2-devsmoke"
    (state / "runner.pid").write_text(f"{os.getpid()}\n")
    result = run_health(root, path=f"{fake_bin(tmp_path)}:/usr/bin:/bin")
    assert last_line(result.stdout) == "HEALTH WARNING slow-tokens", result.stdout


def test_warning_rules_directly():
    module = load_module()
    base = {
        "space": {"root": 100.0, "data": 100.0},
        "swap_growth_kib": 0,
        "recorded_majflt_rate": 1.0,
        "majflt_rate": 0.0,
        "min_free_vram_mib": 1000.0,
        "gpu": {"on_gpu": False},
        "log_errors": [],
        "log_error_age_s": None,
        "speed_median": 60.0,
        "server": {"tps": 60.0},
    }
    assert module.warning_reason(base) is None
    assert module.warning_reason({**base, "space": {"root": 10.0, "data": 100.0}}) == "free-space"
    assert module.warning_reason({**base, "swap_growth_kib": 2 * 1024 * 1024}) == "swap-growth"
    assert module.warning_reason({**base, "majflt_rate": 11.0}) == "pagefault-rate"
    assert module.warning_reason({**base, "min_free_vram_mib": 100.0}) == "low-vram"
    assert module.warning_reason({**base, "gpu": {"on_gpu": True}}) == "sunshine-gpu"
    assert (
        module.warning_reason({**base, "log_errors": ["error"], "log_error_age_s": 10})
        == "log-error"
    )
    assert module.warning_reason({**base, "server": {"tps": 10.0}}) == "slow-tokens"


def test_health_never_reveals_the_arm_or_mode(tmp_path):
    root = make_root(tmp_path)
    log = tmp_path / "session.log"
    log.write_text(
        "error: passthrough policy mode, arm B and arm E\n"
        "RECORD task-7__E__0__a1 outcome=infrastructure-error kind=proxy escalate=False\n"
        "RECORD task-7__B__0__a1 outcome=infrastructure-error kind=proxy escalate=False\n"
    )
    write_status(root, "s2-devsmoke", status="RUNNING", reason="none", current={"log": str(log)})
    state = root / "data/bench/cache/step2-series/s2-devsmoke"
    (state / "runner.pid").write_text(f"{os.getpid()}\n")
    result = run_health(root, path=f"{fake_bin(tmp_path)}:/usr/bin:/bin")
    lowered = result.stdout.lower()
    for word in ("passthrough", "policy", "arm b", "arm e", "__e__", "__b__"):
        assert word not in lowered.split(), result.stdout
    assert "arm <redacted>" in lowered or "<redacted>" in lowered


def test_redact_strips_the_record_attempt_name():
    module = load_module()
    line = "RECORD task-7__E__0__a1 outcome=infrastructure-error kind=proxy escalate=False"
    redacted = module.redact(line)
    assert "__E__" not in redacted and "__B__" not in redacted
    assert "task-7" in redacted and "outcome=infrastructure-error" in redacted


def test_pagefault_rate_uses_the_last_five_minutes(tmp_path):
    module = load_module()
    attempt = tmp_path / "attempt"
    attempt.mkdir()
    rows = ["t_epoch,t_rel_s,gpu_mem_used_mib,majflt", "0,0,100,0", "1,1,100,9000"]
    # An early burst, then a steady one major fault per second over the last 300 s.
    rows += [f"{t},{t},100,{9001 + t}" for t in range(2, 306)]
    (attempt / "telemetry.csv").write_text("\n".join(rows) + "\n")
    rate = module.pagefault_rate({"attempt_dir": str(attempt)})
    assert rate == pytest.approx(1.0, rel=0.01)
    # The lifetime average would be about 30/s; the 5-minute window is what S4 asks for.


def test_health_runs_with_minimal_path(tmp_path):
    root = make_root(tmp_path)
    shutil.rmtree(root / "data/bench/cache/step2-series")
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp")}
    result = subprocess.run(
        ["/usr/bin/python3", str(HEALTH), "--root", str(root)],
        capture_output=True,
        text=True,
        env=env,
    )
    assert result.returncode == 0, result.stderr
    assert last_line(result.stdout) == "HEALTH STOPPED no-series"


def test_hours_and_projection_lines(tmp_path):
    root = make_root(tmp_path)
    ledger = root / "data/bench/gpu-ledger-step2.jsonl"
    lines = [
        {"time": "2026-12-09T10:00:00+00:00", "kind": "milestone", "op": "add", "seconds": 3600.0},
        {"time": "2026-12-09T10:00:00+00:00", "kind": "probe", "op": "add", "seconds": 1800.0},
    ]
    ledger.write_text("\n".join(json.dumps(line) for line in lines) + "\n")
    write_status(
        root,
        "s2-devsmoke",
        status="RUNNING",
        reason="none",
        projection={"projected_total_hours": 42.5, "pause_threshold_hours": 70.0},
    )
    state = root / "data/bench/cache/step2-series/s2-devsmoke"
    (state / "runner.pid").write_text(f"{os.getpid()}\n")
    result = run_health(root, path=f"{fake_bin(tmp_path)}:/usr/bin:/bin", series="s2-devsmoke")
    assert "HOURS counted=1.00/80.00 uncounted=0.50 remaining=79.00" in result.stdout
    assert "UNCOUNTED probe used=0.50 remaining=5.50 cap=6.00" in result.stdout
    assert "ETA projected_total_hours=42.50 pause_threshold_hours=70.00" in result.stdout


def test_memory_line_reports_mib():
    module = load_module()
    report = {
        "series": None,
        "status": {},
        "runner_alive": False,
        "heartbeat_age_s": None,
        "current": {},
        "server": {},
        "gpu": {"present": False, "compute_process": False},
        "min_free_vram_mib": None,
        "space": {"root": 1.0, "data": 1.0, "containerd": 1.0},
        "memory": {
            "MemTotal": 2 * 1024 * 1024,
            "MemAvailable": 1024 * 1024,
            "SwapTotal": 4 * 1024 * 1024,
            "SwapFree": 3 * 1024 * 1024,
        },
        "swap_growth_kib": None,
        "majflt_rate": None,
        "recorded_majflt_rate": None,
        "speed_median": None,
        "log_errors": [],
        "log_error_age_s": None,
        "hours": {},
        "projection": {},
    }
    lines = module.format_report(report)
    assert "MEMORY ram_used_mib=1024 swap_used_mib=1024 swap_growth_mib=none" in lines


def test_no_series_still_reports_space_and_gpu(tmp_path, monkeypatch):
    module = load_module()
    root = make_root(tmp_path)
    shutil.rmtree(root / "data/bench/cache/step2-series")
    monkeypatch.setattr(module, "disk_free_gb", lambda path: 42.0)
    monkeypatch.setattr(
        module,
        "gpu_facts",
        lambda: {"present": True, "compute_process": False, "on_gpu": False},
    )
    report = module.collect(root, None)
    assert report["series"] is None
    assert report["space"] == {"root": 42.0, "data": 42.0, "containerd": 42.0}
    lines = module.format_report(report)
    assert "SPACE root_gb=42.0 data_gb=42.0 containerd_gb=42.0" in lines
    gpu_line = next(line for line in lines if line.startswith("GPU "))
    assert "card_present=none" not in gpu_line
