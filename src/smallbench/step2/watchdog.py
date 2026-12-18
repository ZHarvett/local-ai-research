"""The R27 session watchdog (T-210 S2).

Triggers: outside agent time (server start to agent start, and agent end to evaluation
end) no progress for W minutes; agent time past the cap plus G minutes; the server or
proxy process died; free space below the E-022 minimums. A stall inside agent time is left
to the run's own time cap, so no-progress never fires there.

The watchdog is a probe plus a pure decision, so it is tested on snapshots with a fake
clock. The runner polls it every few seconds; on a trigger it calls ``abort`` (which kills
the attempt's proxy, so the run executor records an infrastructure error) and remembers
the trigger for the session's stop reason.
"""

from __future__ import annotations

import contextlib
import os
import shutil
import subprocess
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT_MIN_FREE_GB = 10.0
DATA_MIN_FREE_GB = 20.0
SERVER_ERROR_MARKERS = (
    "cuda error",
    "out of memory",
    "illegal memory access",
    "failed to initialize",
)

INFRA_TRIGGERS = ("server-died", "proxy-died", "server-error")
OTHER_TRIGGERS = ("no-progress", "agent-cap", "storage")


@dataclass
class Snapshot:
    phase: str  # pre (no server yet), starting, agent, post
    server_alive: bool
    proxy_alive: bool
    progress_age_s: float
    agent_elapsed_s: float | None
    root_free_gb: float
    data_free_gb: float
    proxy_started: bool = False
    server_error: bool = False


def evaluate(
    snapshot: Snapshot,
    *,
    cap_minutes: float,
    no_progress_minutes: float,
    grace_minutes: float,
) -> str | None:
    """The first R27 trigger for one snapshot, or None."""
    if snapshot.root_free_gb < ROOT_MIN_FREE_GB or snapshot.data_free_gb < DATA_MIN_FREE_GB:
        return "storage"
    if snapshot.server_error:
        return "server-error"
    # In the post phase the proxy and the server are stopped on purpose (run-unit stops the
    # proxy first, then the server, then evaluates), so a dead process is not a trigger there.
    # While the server is starting, the proxy has not been started yet; only a proxy that was
    # started for this attempt and is gone is proxy-died (T-245, E-066/E-067).
    if snapshot.phase in ("starting", "agent"):
        if not snapshot.server_alive:
            return "server-died"
        if snapshot.proxy_started and not snapshot.proxy_alive:
            return "proxy-died"
    if (
        snapshot.phase == "agent"
        and snapshot.agent_elapsed_s is not None
        and snapshot.agent_elapsed_s > (cap_minutes + grace_minutes) * 60.0
    ):
        return "agent-cap"
    if (
        snapshot.phase in ("starting", "post")
        and snapshot.progress_age_s > no_progress_minutes * 60.0
    ):
        return "no-progress"
    return None


class AttemptProbe:
    """Real probes for one in-flight attempt (paths and the server config's port)."""

    def __init__(
        self,
        *,
        attempt_dir: Path,
        server_run_dir: Path,
        proxy_port: int,
        cap_minutes: float,
        clock=None,
    ):
        self.attempt_dir = Path(attempt_dir)
        self.server_run_dir = Path(server_run_dir)
        self.proxy_port = proxy_port
        self.cap_minutes = cap_minutes
        self.clock = clock or (lambda: datetime.now(UTC))
        self.agent_started_at: datetime | None = None
        self._last_stamp: tuple | None = None
        self._last_progress_at = self.clock()

    # -- process facts -----------------------------------------------------

    def _server_pid(self) -> int | None:
        try:
            return int((self.server_run_dir / "server.pid").read_text().strip())
        except (OSError, ValueError):
            return None

    def _proxy_pids(self) -> list[int]:
        pattern = f"effortctl serve --listen 127.0.0.1:{self.proxy_port}"
        out = subprocess.run(
            ["pgrep", "-f", pattern], capture_output=True, text=True, errors="replace"
        )
        return [int(p) for p in out.stdout.split() if p.isdigit()]

    def _server_alive(self) -> bool:
        pid = self._server_pid()
        if pid is None:
            return False
        try:
            os.kill(pid, 0)
        except OSError:
            return False
        return True

    def _proxy_alive(self) -> bool:
        return bool(self._proxy_pids())

    # -- progress ----------------------------------------------------------

    def _stamp(self) -> tuple:
        size = 0
        newest = 0.0
        for base in (self.attempt_dir, self.server_run_dir):
            try:
                for path in base.rglob("*"):
                    try:
                        st = path.stat()
                    except OSError:
                        continue
                    size += st.st_size
                    newest = max(newest, st.st_mtime)
            except OSError:
                continue
        ticks = 0
        pids = ([self._server_pid()] if self._server_pid() else []) + self._proxy_pids()
        for pid in pids:
            try:
                fields = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()
                ticks += int(fields[11]) + int(fields[12])
            except (OSError, IndexError, ValueError):
                continue
        return size, round(newest, 3), ticks

    def _agent_started(self) -> bool:
        log = self.attempt_dir / "proxy.jsonl"
        try:
            return log.stat().st_size > 0
        except OSError:
            return False

    def _proxy_started(self) -> bool:
        # effortctl opens proxy.jsonl when the proxy starts, before its first request.
        return (self.attempt_dir / "proxy.jsonl").exists() or self._proxy_alive()

    def _server_stopped(self) -> bool:
        return (self.server_run_dir / "stop-status.json").exists()

    def _server_error(self) -> bool:
        try:
            text = (self.server_run_dir / "server.log").read_text(errors="replace").lower()
        except OSError:
            return False
        return any(marker in text for marker in SERVER_ERROR_MARKERS)

    def snapshot(self) -> Snapshot:
        now = self.clock()
        server_up = (self.server_run_dir / "server.pid").exists()
        if not server_up:
            phase = "pre"
        elif self._server_stopped():
            phase = "post"
        elif self._agent_started():
            phase = "agent"
        else:
            phase = "starting"
        if phase == "agent" and self.agent_started_at is None:
            self.agent_started_at = now
        stamp = self._stamp()
        if self._last_stamp is None or stamp != self._last_stamp:
            self._last_progress_at = now
            self._last_stamp = stamp
        agent_elapsed = (
            (now - self.agent_started_at).total_seconds()
            if phase == "agent" and self.agent_started_at is not None
            else None
        )
        root = Path("/")
        data = Path("/mnt/data")
        proxy_alive = self._proxy_alive() if phase != "pre" else True
        return Snapshot(
            phase=phase,
            server_alive=self._server_alive() if phase != "pre" else True,
            proxy_alive=proxy_alive,
            proxy_started=self._proxy_started() if phase != "pre" else False,
            progress_age_s=(now - self._last_progress_at).total_seconds(),
            agent_elapsed_s=agent_elapsed,
            root_free_gb=_free_gb(root),
            data_free_gb=_free_gb(data) if data.exists() else float("inf"),
            server_error=self._server_error(),
        )


def _free_gb(path: Path) -> float:
    try:
        return shutil.disk_usage(path).free / 1e9
    except OSError:
        return float("inf")


def abort_proxy(*, proxy_port: int, server_run_dir: Path) -> None:
    """Trigger action: kill the attempt's proxy so run-unit records an infrastructure error."""
    pattern = f"effortctl serve --listen 127.0.0.1:{proxy_port}"
    out = subprocess.run(["pgrep", "-f", pattern], capture_output=True, text=True, errors="replace")
    for raw in out.stdout.split():
        if raw.isdigit():
            with contextlib.suppress(OSError):
                os.kill(int(raw), 15)
    if not out.stdout.strip() and Path(server_run_dir).exists():
        with contextlib.suppress(OSError, subprocess.SubprocessError):
            subprocess.run(
                ["bash", _repo_script("stop-server.sh"), "--timeout", "30", str(server_run_dir)],
                capture_output=True,
                timeout=60,
            )


def _repo_script(name: str) -> str:
    return str(Path(__file__).resolve().parents[3] / "scripts" / name)


class Watchdog:
    """Poll the probe in a background thread; remember the first trigger."""

    def __init__(
        self,
        probe,
        *,
        abort,
        cap_minutes: float,
        no_progress_minutes: float,
        grace_minutes: float,
        interval_s: float = 10.0,
    ):
        self.probe = probe
        self.abort = abort
        self.cap_minutes = cap_minutes
        self.no_progress_minutes = no_progress_minutes
        self.grace_minutes = grace_minutes
        self.interval_s = interval_s
        self.trigger: str | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def poll(self) -> str | None:
        if self.trigger is not None:
            return self.trigger
        try:
            snapshot = self.probe()
        except Exception:  # a probe failure is not a trigger by itself
            return None
        trigger = evaluate(
            snapshot,
            cap_minutes=self.cap_minutes,
            no_progress_minutes=self.no_progress_minutes,
            grace_minutes=self.grace_minutes,
        )
        if trigger is not None:
            self.trigger = trigger
            with contextlib.suppress(Exception):
                self.abort(trigger)
        return trigger

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_s):
            if self.poll() is not None:
                return

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)


def now() -> datetime:
    return datetime.now(UTC)


def sleep(seconds: float) -> None:
    time.sleep(seconds)
