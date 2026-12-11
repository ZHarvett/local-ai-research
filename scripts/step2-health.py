#!/usr/bin/env python3
"""Step 2 session health check (T-210 S4): standard library only, read-only, safe at any time.

Prints whether the runner is alive and the heartbeat's age; the series, the current task and
run index and the attempt's elapsed time against the agent-time cap; llama-server's /health,
the time since its last
generated token and recent tokens per second; whether a GPU process is present and the
minimum free VRAM in the current run; free space on /, /mnt/data and the containerd store;
RAM and swap use and the server's major page-fault rate; the last error lines from the
session log; counted and uncounted GPU hours and the R25 projection. Its last line is one of
HEALTH OK, HEALTH WARNING <reason>, HEALTH STALLED <reason> or HEALTH STOPPED <reason>.

It never prints an arm letter or the proxy mode (R34).
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

REPO = Path(__file__).resolve().parents[1]
STATE_REL = Path("data/bench/cache/step2-series")
SESSIONS_REL = Path("data/bench/env/step2-sessions")
LEDGER_REL = Path("data/bench/gpu-ledger-step2.jsonl")
BUDGET_REL = Path("configs/bench/step2/budget.toml")
SERVER_REL = Path("configs/bench/step2/server/qwen4-64k.toml")
SWAP_GROWTH_MAX_KIB = 1024 * 1024
LOW_VRAM_MIB = 256.0
FAULT_WINDOW_S = 300.0
ERROR_RE = re.compile(r"(?i)\b(error|traceback|refuse|failed|cuda error|out of memory)\b")
REASON_RE = re.compile(r"^[A-Za-z0-9_:.-]+$")


def now() -> datetime:
    return datetime.now(UTC)


# --------------------------------------------------------------------------- state


def status_path(root: Path, series: str) -> Path:
    return root / STATE_REL / series / "status.json"


def read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def series_dirs(root: Path) -> list[Path]:
    directory = root / STATE_REL
    if not directory.exists():
        return []
    return [p for p in directory.iterdir() if p.is_dir()]


def runner_alive(root: Path, series: str) -> bool:
    try:
        pid = int((root / STATE_REL / series / "runner.pid").read_text().strip())
    except (OSError, ValueError):
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def heartbeat_age(root: Path, series: str) -> float | None:
    path = root / STATE_REL / series / "heartbeat"
    try:
        return now().timestamp() - path.stat().st_mtime
    except OSError:
        return None


def pick_series(root: Path, requested: str | None) -> str | None:
    if requested:
        return requested
    dirs = series_dirs(root)
    if not dirs:
        return None
    ranked = sorted(dirs, key=lambda p: p.stat().st_mtime, reverse=True)
    for directory in ranked:
        status = read_json(directory / "status.json")
        if status.get("status") == "RUNNING" and runner_alive(root, directory.name):
            return directory.name
    return ranked[0].name


# --------------------------------------------------------------------------- machine facts


def command(argv: list[str]) -> str | None:
    try:
        p = subprocess.run(argv, capture_output=True, text=True, timeout=15)
    except (OSError, subprocess.SubprocessError):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def meminfo() -> dict:
    out = {}
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            key, _, rest = line.partition(":")
            value = rest.strip().split()
            if value:
                out[key] = int(value[0])
    except (OSError, ValueError):
        pass
    return out


def disk_free_gb(path: str) -> float | None:
    try:
        return shutil.disk_usage(path).free / 1e9
    except OSError:
        return None


def gpu_facts() -> dict:
    raw = command(
        ["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"]
    )
    facts = {"present": None, "compute_process": None, "mem_used_mib": None, "mem_total_mib": None}
    if raw:
        parts = [p.strip() for p in raw.splitlines()[0].split(",")]
        try:
            facts.update(present=True, mem_used_mib=float(parts[0]), mem_total_mib=float(parts[1]))
        except (ValueError, IndexError):
            facts["present"] = True
    apps = command(
        ["nvidia-smi", "--query-compute-apps=pid,process_name", "--format=csv,noheader,nounits"]
    )
    facts["compute_process"] = None if apps is None else bool(apps)
    pmon = command(["nvidia-smi", "pmon", "-c", "1"]) or ""
    facts["on_gpu"] = any("sunshine" in line.lower() for line in pmon.splitlines())
    return facts


def telemetry_min_free_vram(attempt_dir: Path, mem_total: float | None) -> float | None:
    path = attempt_dir / "telemetry.csv"
    if not path.exists():
        return None
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    if not lines:
        return None
    header = lines[0].split(",")
    try:
        column = header.index("gpu_mem_used_mib")
    except ValueError:
        return None
    used = []
    for line in lines[1:]:
        fields = line.split(",")
        if len(fields) <= column or not fields[column]:
            continue
        try:
            used.append(float(fields[column]))
        except ValueError:
            continue
    if not used or mem_total is None:
        return None
    return max(0.0, mem_total - max(used))


def resolve_run_dir(root: Path, current: dict) -> Path | None:
    """The attempt's server log directory; a pre-T-234 run uses the old name.

    The script is standard-library only, so this mirrors record.server_run_name rather than
    importing it.
    """
    stored = current.get("server_run_dir")
    if stored and Path(stored).exists():
        return Path(stored)
    task, arm = current.get("task"), current.get("arm")
    index, attempt = current.get("index"), current.get("attempt")
    if task and arm and index is not None and attempt is not None:
        campaign = current.get("campaign")
        logs = root / "data/logs"
        new = logs / f"step2-{campaign}__{task}__{arm}__{index}__a{attempt}" if campaign else None
        if new is not None and new.exists():
            return new
        old = logs / f"step2-{task}__{arm}__{index}__a{attempt}"
        if old.exists():
            return old
        return new or (Path(stored) if stored else None)
    return Path(stored) if stored else None


def server_facts(root: Path, current: dict) -> dict:
    port = current.get("server_port")
    facts = {"health": "unknown", "last_token_age_s": None, "tps": None}
    if port:
        try:
            with urlopen(f"http://127.0.0.1:{int(port)}/health", timeout=2) as response:
                facts["health"] = "ok" if response.status == 200 else "down"
        except (URLError, OSError, ValueError):
            facts["health"] = "down"
    run_dir = resolve_run_dir(root, current)
    if run_dir:
        candidates = [
            Path(run_dir) / "server.log",
            Path(current.get("attempt_dir") or "") / "proxy.jsonl",
        ]
        ages = []
        for path in candidates:
            try:
                ages.append(now().timestamp() - path.stat().st_mtime)
            except OSError:
                continue
        facts["last_token_age_s"] = min(ages) if ages else None
        facts["tps"] = recent_tps(Path(run_dir) / "server.log")
    return facts


def recent_tps(log: Path) -> float | None:
    try:
        lines = log.read_text(errors="replace").splitlines()[-400:]
    except OSError:
        return None
    for line in reversed(lines):
        match = re.search(r"eval time\s*=\s*([0-9.]+)\s*ms\s*/\s*(\d+)\s+tokens", line)
        if match:
            ms = float(match[1])
            tokens = int(match[2])
            if ms > 0 and tokens > 0:
                return tokens / (ms / 1000.0)
        if "tokens per second" in line:
            match = re.search(r"([0-9.]+)\s+tokens per second", line)
            if match:
                return float(match[1])
    return None


def pagefault_rate(current: dict) -> float | None:
    """S4: the server's major-fault rate over the last 5 minutes, from the telemetry CSV."""
    attempt_dir = current.get("attempt_dir")
    if not attempt_dir:
        return None
    path = Path(attempt_dir) / "telemetry.csv"
    try:
        rows = list(csv.reader(path.read_text(encoding="utf-8").splitlines()))
    except OSError:
        return None
    if len(rows) < 3:
        return None
    header = rows[0]
    try:
        time_col = header.index("t_rel_s")
        fault_col = header.index("majflt")
    except ValueError:
        return None
    samples = []
    for row in rows[1:]:
        try:
            samples.append((float(row[time_col]), int(row[fault_col])))
        except (ValueError, IndexError):
            continue
    if len(samples) < 2:
        return None
    window = [s for s in samples if s[0] >= samples[-1][0] - FAULT_WINDOW_S]
    if len(window) < 2:
        return None
    (t0, faults0), (t1, faults1) = window[0], window[-1]
    if t1 <= t0:
        return None
    return max(0.0, (faults1 - faults0) / (t1 - t0))


def recorded_pagefault_rate(root: Path) -> float | None:
    path = root / "docs/recon/step2/probe.md"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    matches = re.findall(r"(?i)majflt[_ ]rate\s*[=:]\s*([0-9.]+)", text)
    return float(matches[-1]) if matches else None


def speed_gate_median(root: Path) -> float | None:
    path = root / "docs/recon/step2/speed-gate.md"
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return None
    match = re.search(r"^SPEED median_tps=([0-9.]+)", text, re.MULTILINE)
    return float(match[1]) if match else None


def ledger_hours(root: Path, counted_kinds: list[str]) -> tuple[float, float, dict]:
    path = root / LEDGER_REL
    if not path.exists():
        return 0.0, 0.0, {}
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
    counted = uncounted = 0.0
    per_kind: dict[str, float] = {}
    for rec in records:
        if rec.get("op") == "add":
            seconds = float(rec.get("seconds") or 0)
        elif rec.get("op") == "start":
            seconds = float(ends.get(rec["id"], float(rec.get("reserve_minutes") or 0) * 60))
        else:
            continue
        kind = rec.get("kind")
        if kind is not None:
            per_kind[kind] = per_kind.get(kind, 0.0) + seconds
        if kind in counted_kinds:
            counted += seconds
        elif kind is not None:
            uncounted += seconds
    return counted / 3600.0, uncounted / 3600.0, per_kind


def budget(root: Path) -> dict:
    try:
        return tomllib.loads((root / BUDGET_REL).read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return {}


def swap_start_kib(root: Path, series: str) -> int | None:
    directory = root / SESSIONS_REL
    try:
        files = sorted(directory.glob(f"{series}-*-start.json"))
    except OSError:
        return None
    if not files:
        return None
    snapshot = read_json(files[-1])
    return (snapshot.get("memory") or {}).get("swap_used_kib")


def log_error_lines(path: str | None) -> tuple[list[str], float | None]:
    if not path:
        return [], None
    log = Path(path)
    try:
        lines = log.read_text(errors="replace").splitlines()[-200:]
        age = now().timestamp() - log.stat().st_mtime
    except OSError:
        return [], None
    hits = [line.strip() for line in lines if ERROR_RE.search(line)]
    return hits[-5:], age


# --------------------------------------------------------------------------- report


def redact(text: str) -> str:
    # R34: the runner's attempt names carry the arm as __B__ or __E__ (the RECORD log lines).
    text = re.sub(r"__[BE]__", "__<redacted>__", text, flags=re.IGNORECASE)
    text = re.sub(r"\barm [BE]\b", "arm <redacted>", text, flags=re.IGNORECASE)
    return re.sub(r"\b(passthrough|policy)\b", "<redacted>", text, flags=re.IGNORECASE)


def collect(root: Path, series: str | None) -> dict:
    budget_cfg = budget(root)
    counted_kinds = list(budget_cfg.get("counted", []))
    counted, uncounted, per_kind = ledger_hours(root, counted_kinds)
    report = {
        "series": series,
        "status": {},
        "runner_alive": False,
        "heartbeat_age_s": None,
        "current": {},
        "server": {"health": "unknown", "last_token_age_s": None, "tps": None},
        "gpu": {"present": None, "on_gpu": False},
        "min_free_vram_mib": None,
        "space": {},
        "memory": meminfo(),
        "swap_growth_kib": None,
        "majflt_rate": None,
        "recorded_majflt_rate": recorded_pagefault_rate(root),
        "speed_median": speed_gate_median(root),
        "log_errors": [],
        "log_error_age_s": None,
        "hours": {
            "counted": counted,
            "uncounted": uncounted,
            "hard_cap": float(budget_cfg.get("hard_cap_hours") or 80.0),
            "per_kind": per_kind,
            "uncounted_caps": dict(budget_cfg.get("uncounted", {})),
        },
        "projection": {},
    }
    # Free space and the GPU are shown even before any series has run (E-057 problem 2).
    report["gpu"] = gpu_facts()
    report["space"] = {
        "root": disk_free_gb("/"),
        "data": disk_free_gb("/mnt/data"),
        "containerd": disk_free_gb("/var/lib/containerd"),
    }
    if series is None:
        return report
    status = read_json(status_path(root, series))
    report["status"] = status
    report["runner_alive"] = runner_alive(root, series)
    report["heartbeat_age_s"] = heartbeat_age(root, series)
    current = status.get("current") or {}
    report["current"] = current
    report["server"] = server_facts(root, current)
    gpu = report["gpu"]
    if current.get("attempt_dir"):
        report["min_free_vram_mib"] = telemetry_min_free_vram(
            Path(current["attempt_dir"]), gpu.get("mem_total_mib")
        )
    swap_total = report["memory"].get("SwapTotal")
    swap_free = report["memory"].get("SwapFree")
    start_swap = swap_start_kib(root, series)
    if swap_total is not None and swap_free is not None and start_swap is not None:
        report["swap_growth_kib"] = (swap_total - swap_free) - start_swap
    report["majflt_rate"] = pagefault_rate(current)
    errors, age = log_error_lines(current.get("log"))
    report["log_errors"], report["log_error_age_s"] = errors, age
    report["projection"] = status.get("projection") or {}
    return report


def warning_reason(report: dict) -> str | None:
    space = report["space"]
    if space.get("root") is not None and space["root"] < 20.0:
        return "free-space"
    if space.get("data") is not None and space["data"] < 40.0:
        return "free-space"
    if (
        report.get("swap_growth_kib") is not None
        and report["swap_growth_kib"] > SWAP_GROWTH_MAX_KIB
    ):
        return "swap-growth"
    recorded = report.get("recorded_majflt_rate")
    rate = report.get("majflt_rate")
    if recorded is not None and rate is not None and rate > 10.0 * recorded:
        return "pagefault-rate"
    free_vram = report.get("min_free_vram_mib")
    if free_vram is not None and free_vram < LOW_VRAM_MIB:
        return "low-vram"
    if (report.get("gpu") or {}).get("on_gpu"):
        return "sunshine-gpu"
    if report["log_errors"] and (report["log_error_age_s"] or 0) < 600:
        return "log-error"
    median = report.get("speed_median")
    tps = (report.get("server") or {}).get("tps")
    if median is not None and tps is not None and tps < median / 2.0:
        return "slow-tokens"
    return None


def verdict(report: dict) -> str:
    if report["series"] is None:
        return "HEALTH STOPPED no-series"
    status = report["status"].get("status", "NOT-STARTED")
    reason = report["status"].get("reason") or "none"
    if status == "RUNNING" and not report["runner_alive"]:
        return "HEALTH STOPPED STALE"
    if not report["runner_alive"]:
        return f"HEALTH STOPPED {status}:{reason}"
    age = report["heartbeat_age_s"]
    if age is not None and age > 180:
        return "HEALTH STALLED heartbeat"
    warning = warning_reason(report)
    if warning:
        return f"HEALTH WARNING {warning}"
    return "HEALTH OK"


def _value(value, fmt="{:.2f}") -> str:
    if value is None:
        return "none"
    try:
        return fmt.format(value)
    except (TypeError, ValueError):
        return str(value)


def format_report(report: dict) -> list[str]:
    status = report["status"]
    current = report.get("current") or {}
    lines = []
    lines.append(
        f"RUNNER alive={str(report['runner_alive']).lower()} "
        f"heartbeat_age_s={_value(report.get('heartbeat_age_s'), '{:.1f}')}"
    )
    if report["series"] is not None:
        lines.append(
            f"SERIES {report['series']} status={status.get('status', 'NOT-STARTED')} "
            f"reason={status.get('reason') or 'none'} "
            f"task={current.get('task') or '-'} run={current.get('index', '-')} "
            f"attempt_elapsed_s={_value(attempt_elapsed_s(current), '{:.0f}')} "
            f"cap_minutes={_value(current.get('cap_minutes'), '{:.0f}')}"
        )
    server = report.get("server") or {}
    lines.append(
        f"SERVER health={server.get('health', 'unknown')} "
        f"last_token_age_s={_value(server.get('last_token_age_s'), '{:.0f}')} "
        f"tps={_value(server.get('tps'))}"
    )
    lines.append(
        f"GPU card_present={_value(report.get('gpu', {}).get('present'))} "
        f"compute_process={_value(report.get('gpu', {}).get('compute_process'))} "
        f"min_free_vram_mib={_value(report.get('min_free_vram_mib'), '{:.0f}')}"
    )
    space = report.get("space") or {}
    lines.append(
        f"SPACE root_gb={_value(space.get('root'), '{:.1f}')} "
        f"data_gb={_value(space.get('data'), '{:.1f}')} "
        f"containerd_gb={_value(space.get('containerd'), '{:.1f}')}"
    )
    memory = report.get("memory") or {}
    swap_total = memory.get("SwapTotal", 0)
    swap_free = memory.get("SwapFree", 0)
    growth = report.get("swap_growth_kib")
    growth_mib = growth / 1024 if growth is not None else None
    ram_used_mib = (memory.get("MemTotal", 0) - memory.get("MemAvailable", 0)) // 1024
    swap_used_mib = (swap_total - swap_free) // 1024
    lines.append(
        f"MEMORY ram_used_mib={ram_used_mib} "
        f"swap_used_mib={swap_used_mib} "
        f"swap_growth_mib={_value(growth_mib, '{:.1f}')}"
    )
    lines.append(
        f"PAGEFAULT majflt_rate={_value(report.get('majflt_rate'))}/s "
        f"recorded={_value(report.get('recorded_majflt_rate'))}/s"
    )
    for line in report.get("log_errors") or []:
        lines.append(f"LOG {redact(line)}")
    hours = report.get("hours") or {}
    counted = hours.get("counted", 0.0)
    hard = hours.get("hard_cap", 80.0)
    lines.append(
        f"HOURS counted={counted:.2f}/{hard:.2f} uncounted={hours.get('uncounted', 0.0):.2f} "
        f"remaining={max(0.0, hard - counted):.2f}"
    )
    per_kind = hours.get("per_kind") or {}
    caps = hours.get("uncounted_caps") or {}
    for kind in sorted(per_kind):
        if kind in caps:
            used = per_kind[kind] / 3600.0
            cap = float(caps[kind])
            lines.append(
                f"UNCOUNTED {kind} used={used:.2f} remaining={max(0.0, cap - used):.2f} "
                f"cap={cap:.2f}"
            )
    projection = report.get("projection") or {}
    lines.append(
        "ETA projected_total_hours={} pause_threshold_hours={}".format(
            _value(projection.get("projected_total_hours")),
            _value(projection.get("pause_threshold_hours")),
        )
    )
    return lines


def attempt_elapsed_s(current: dict) -> float | None:
    # The attempt's clock starts when the runner writes started_utc, before the server starts;
    # this is attempt time, not the run's agent time (which is only known when the run ends).
    started = current.get("started_utc")
    if not started:
        return None
    try:
        return (now() - datetime.fromisoformat(started)).total_seconds()
    except ValueError:
        return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Step 2 session health check (read-only)")
    parser.add_argument("--root", type=Path, default=REPO)
    parser.add_argument("--series")
    args = parser.parse_args(argv)
    root = args.root.resolve()
    series = pick_series(root, args.series)
    report = collect(root, series)
    for line in format_report(report):
        print(line)
    print(verdict(report))
    return 0


if __name__ == "__main__":
    sys.exit(main())
