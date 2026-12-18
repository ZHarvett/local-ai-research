"""Step 2 series session state, locks and the D35 files (T-210).

The live state of a series lives in ``data/bench/cache/step2-series/<series>/`` in the main
checkout (D35, gitignored operational state): status.json, the heartbeat, the stop request,
the runner lock and pid, the R12 link samples and the D34 Sunshine facts. Each session also
writes a start snapshot and an end summary under ``data/bench/env/step2-sessions/``.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

STATE_REL = Path("data/bench/cache/step2-series")
SESSIONS_REL = Path("data/bench/env/step2-sessions")
GPU_LOCK_REL = Path(".locks/gpu.lock")
STOP_LEVELS = ("block", "run")
DEFAULT_STATUS = "NOT-STARTED"


def _now_iso() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def state_dir(data_root: Path, series: str) -> Path:
    return Path(data_root) / STATE_REL / series


def sessions_dir(data_root: Path) -> Path:
    return Path(data_root) / SESSIONS_REL


def status_path(data_root: Path, series: str) -> Path:
    return state_dir(data_root, series) / "status.json"


def read_status(data_root: Path, series: str) -> dict:
    path = status_path(data_root, series)
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def write_status(data_root: Path, series: str, **fields) -> dict:
    """Merge fields into status.json atomically (the runner's mutable state)."""
    directory = state_dir(data_root, series)
    directory.mkdir(parents=True, exist_ok=True)
    current = read_status(data_root, series)
    current.update(fields)
    current["series"] = series
    current["updated_utc"] = _now_iso()
    path = status_path(data_root, series)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(current, indent=1) + "\n", encoding="utf-8")
    tmp.replace(path)
    return current


def heartbeat(data_root: Path, series: str) -> None:
    directory = state_dir(data_root, series)
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "heartbeat").write_text(_now_iso() + "\n", encoding="utf-8")


def heartbeat_age_s(data_root: Path, series: str, now: datetime | None = None) -> float | None:
    path = state_dir(data_root, series) / "heartbeat"
    try:
        return (now or datetime.now(UTC)).timestamp() - path.stat().st_mtime
    except OSError:
        return None


def write_stop(data_root: Path, series: str, level: str) -> Path:
    if level not in STOP_LEVELS:
        raise ValueError(f"stop level {level!r} not one of {STOP_LEVELS}")
    directory = state_dir(data_root, series)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "stop"
    path.write_text(level + "\n", encoding="utf-8")
    return path


def read_stop(data_root: Path, series: str) -> str | None:
    path = state_dir(data_root, series) / "stop"
    try:
        level = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    return level if level in STOP_LEVELS else None


def clear_stop(data_root: Path, series: str) -> None:
    with contextlib.suppress(OSError):
        (state_dir(data_root, series) / "stop").unlink()


def runner_pid(data_root: Path, series: str) -> int | None:
    path = state_dir(data_root, series) / "runner.pid"
    try:
        return int(path.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return None


def runner_alive(data_root: Path, series: str) -> bool:
    pid = runner_pid(data_root, series)
    if pid is None:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


@contextlib.contextmanager
def runner_lock(data_root: Path, series: str):
    """One session per series: a non-blocking flock on runner.lock, with runner.pid."""
    directory = state_dir(data_root, series)
    directory.mkdir(parents=True, exist_ok=True)
    lock = (directory / "runner.lock").open("a+")
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise RuntimeError(f"another {series} session is running") from e
        (directory / "runner.pid").write_text(str(os.getpid()) + "\n", encoding="utf-8")
        try:
            yield
        finally:
            with contextlib.suppress(OSError):
                (directory / "runner.pid").unlink()
    finally:
        lock.close()


@contextlib.contextmanager
def gpu_lock(data_root: Path):
    """Hold the repo GPU lock for the whole session; run-unit's pre-flight then sees it held."""
    path = Path(data_root) / GPU_LOCK_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    previous = os.environ.get("SMALLPC_GPU_LOCK_HELD")
    with path.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as e:
            raise RuntimeError(f"the GPU lock is held by another job ({path})") from e
        holder = str(os.getpid())
        os.environ["SMALLPC_GPU_LOCK_HELD"] = holder
        try:
            yield holder
        finally:
            if previous is None:
                os.environ.pop("SMALLPC_GPU_LOCK_HELD", None)
            else:
                os.environ["SMALLPC_GPU_LOCK_HELD"] = previous


def gpu_lock_free(data_root: Path) -> bool:
    path = Path(data_root) / GPU_LOCK_REL
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as handle:
        try:
            fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return False
        fcntl.flock(handle, fcntl.LOCK_UN)
        return True


def session_stamp(now: datetime) -> str:
    return now.astimezone(UTC).strftime("%Y%m%dT%H%M%SZ")


def snapshot_path(data_root: Path, series: str, stamp: str) -> Path:
    return sessions_dir(data_root) / f"{series}-{stamp}-start.json"


def summary_path(data_root: Path, series: str, stamp: str) -> Path:
    return sessions_dir(data_root) / f"{series}-{stamp}-summary.txt"


def write_snapshot(data_root: Path, series: str, stamp: str, values: dict) -> Path:
    path = snapshot_path(data_root, series, stamp)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"schema": 1, "series": series, "session": stamp, **values}
    path.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    return path


def write_summary(data_root: Path, series: str, stamp: str, text: str) -> Path:
    path = summary_path(data_root, series, stamp)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def newest_summary(data_root: Path, series: str) -> Path | None:
    directory = sessions_dir(data_root)
    if not directory.exists():
        return None
    files = sorted(directory.glob(f"{series}-*-summary.txt"))
    return files[-1] if files else None


# --------------------------------------------------------------------------- samplers


LINK_QUERY = [
    "nvidia-smi",
    "--query-gpu=pcie.link.gen.current,pcie.link.width.current,power.draw,pstate",
    "--format=csv,noheader",
]
LINK_ERROR = "ERROR link query failed:"


def link_query() -> str:
    """R12's link sample; the same argv as the per-run sampler (src/smallbench/run/unit.py)."""
    import subprocess

    p = subprocess.run(LINK_QUERY, capture_output=True, text=True, errors="replace", timeout=30)
    if p.returncode != 0:
        raise RuntimeError(p.stderr.strip() or f"nvidia-smi exited with {p.returncode}")
    return p.stdout.strip()


class LinkSampler:
    """R12: one nvidia-smi link sample every 30 seconds, '<iso>\\t<csv>' per line."""

    def __init__(
        self, path: Path, *, query, interval_s: float = 30.0, clock=None, sleep=None, log=None
    ):
        import threading
        import time

        self.path = Path(path)
        self.query = query
        self.interval_s = interval_s
        self.clock = clock or (lambda: datetime.now(UTC))
        self._sleep = sleep or time.sleep
        self._log = log or (lambda message: print(message, file=sys.stderr, flush=True))
        self._stop = threading.Event()
        self._thread = None

    def start(self) -> None:
        import threading

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.is_set():
            self.sample()
            self._stop.wait(self.interval_s)

    def sample(self) -> None:
        when = self.clock().astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        try:
            raw = (self.query() or "").strip()
        except Exception as e:  # a failed query must reach the health check, not pass as empty
            raw = ""
            reason = f"{type(e).__name__}: {e}"
        else:
            reason = None if raw else "empty payload"
        if reason is not None:
            raw = f"{LINK_ERROR} {' '.join(reason.split())}"
            self._log(raw)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(f"{when}\t{raw}\n")

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)


def read_link_samples(path: Path) -> list[dict]:
    samples = []
    try:
        lines = Path(path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return samples
    for line in lines:
        if "\t" not in line:
            continue
        when, raw = line.split("\t", 1)
        parsed = parse_link_sample(raw, when)
        if parsed is not None:
            samples.append(parsed)
    return samples


def parse_link_sample(line: str, when: str) -> dict | None:
    if line.strip().startswith(LINK_ERROR):
        return None
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != 4:
        return None
    try:
        gen, width = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    try:
        power = float(parts[2].split()[0])
    except (ValueError, IndexError):
        power = None
    pstate = parts[3]
    counted = (power is not None and power >= 50.0) or pstate in ("P0", "P1")
    return {
        "time": when,
        "raw": line.strip(),
        "gen": gen,
        "width": width,
        "power_w": power,
        "pstate": pstate,
        "counted": counted,
    }


def link_violations(samples: list[dict]) -> list[int]:
    out = []
    for i, sample in enumerate(samples):
        if sample["counted"] and (sample["gen"], sample["width"]) != (4, 8):
            if i > 0 and not samples[i - 1]["counted"]:
                continue
            out.append(i)
    return out


def sunshine_facts(*, pgrep=None, udp_ports=None, pmon=None) -> dict:
    """D34: is Sunshine running, does it hold a stream UDP port, does it use the RTX card?"""
    pgrep = pgrep or _sunshine_running
    udp_ports = udp_ports or _sunshine_stream_ports
    pmon = pmon or _sunshine_on_gpu
    return {"running": bool(pgrep()), "udp": bool(udp_ports()), "on_gpu": bool(pmon())}


def _sunshine_running() -> bool:
    import subprocess

    p = subprocess.run(
        ["pgrep", "-f", "sunshine"], capture_output=True, text=True, errors="replace"
    )
    return bool(p.stdout.strip())


def _sunshine_stream_ports(ports: range = range(47998, 48011)) -> bool:
    wanted = set(ports)
    for name in ("/proc/net/udp", "/proc/net/udp6"):
        try:
            lines = Path(name).read_text(encoding="utf-8").splitlines()[1:]
        except OSError:
            continue
        for line in lines:
            fields = line.split()
            if len(fields) < 2 or ":" not in fields[1]:
                continue
            try:
                port = int(fields[1].rsplit(":", 1)[1], 16)
            except ValueError:
                continue
            if port in wanted:
                return True
    return False


def _sunshine_on_gpu() -> bool:
    import subprocess

    try:
        out = subprocess.run(
            ["nvidia-smi", "pmon", "-c", "1"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=30,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        return False
    return any("sunshine" in line.lower() for line in out.splitlines())


def memory_facts() -> dict:
    """RAM and swap use from /proc/meminfo, for the session snapshot and swap growth."""
    facts = {}
    try:
        for line in Path("/proc/meminfo").read_text(encoding="utf-8").splitlines():
            key, _, rest = line.partition(":")
            value = rest.strip().split()
            if value:
                try:
                    facts[key] = int(value[0])
                except ValueError:
                    continue
    except OSError:
        return {}
    total = facts.get("MemTotal", 0)
    available = facts.get("MemAvailable", 0)
    swap_total = facts.get("SwapTotal", 0)
    swap_free = facts.get("SwapFree", 0)
    return {
        "ram_used_kib": max(0, total - available),
        "swap_used_kib": max(0, swap_total - swap_free),
    }
