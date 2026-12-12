"""T-245 S1: the R27 watchdog's starting phase, with real probes on a fake clock (no GPU)."""

from __future__ import annotations

import os
from datetime import UTC, datetime, timedelta
from pathlib import Path

from smallbench.step2 import watchdog

NOW = datetime(2026, 12, 12, 12, 58, 41, tzinfo=UTC)


class Clock:
    def __init__(self) -> None:
        self.t = NOW

    def __call__(self) -> datetime:
        return self.t

    def advance(self, seconds: float) -> None:
        self.t += timedelta(seconds=seconds)


def probe(tmp_path: Path, clock: Clock, *, proxy_log: bool = False) -> watchdog.AttemptProbe:
    attempt = tmp_path / "attempt"
    server = tmp_path / "server"
    attempt.mkdir()
    server.mkdir()
    (server / "server.pid").write_text(f"{os.getpid()}\n", encoding="utf-8")  # live pid
    if proxy_log:
        (attempt / "proxy.jsonl").write_text('{"request_id": "r1"}\n', encoding="utf-8")
    return watchdog.AttemptProbe(
        attempt_dir=attempt,
        server_run_dir=server,
        proxy_port=65530,
        cap_minutes=20.0,
        clock=clock,
    )


def test_starting_phase_without_proxy_is_not_proxy_died(tmp_path: Path):
    """S1(a): the server is loading, no proxy has been started yet, progress is fresh."""
    clock = Clock()
    attempt = probe(tmp_path, clock)
    snapshot = attempt.snapshot()
    assert snapshot.phase == "starting"
    assert snapshot.server_alive
    assert snapshot.progress_age_s == 0
    assert (
        watchdog.evaluate(snapshot, cap_minutes=20.0, no_progress_minutes=10.0, grace_minutes=2.0)
        is None
    )


def test_slow_model_load_is_not_killed(tmp_path: Path):
    """S1(a): a 30 s model load is inside launch-server's health timeout and W."""
    clock = Clock()
    attempt = probe(tmp_path, clock)
    triggers = []
    for _ in range(3):
        triggers.append(
            watchdog.evaluate(
                attempt.snapshot(),
                cap_minutes=20.0,
                no_progress_minutes=10.0,
                grace_minutes=2.0,
            )
        )
        clock.advance(10)
    assert triggers == [None, None, None]


def test_watchdog_aborts_nothing_while_the_model_loads(tmp_path: Path):
    """S1(a): the abort action stops the loading server; it must not run."""
    clock = Clock()
    aborted = []
    wd = watchdog.Watchdog(
        probe(tmp_path, clock).snapshot,
        abort=aborted.append,
        cap_minutes=20.0,
        no_progress_minutes=10.0,
        grace_minutes=2.0,
    )
    assert wd.poll() is None
    assert aborted == []


def test_agent_proxy_death_still_triggers(tmp_path: Path):
    """A proxy that had started and is gone still stops the attempt in the agent phase."""
    clock = Clock()
    attempt = probe(tmp_path, clock, proxy_log=True)
    snapshot = attempt.snapshot()
    assert snapshot.phase == "agent"
    assert (
        watchdog.evaluate(snapshot, cap_minutes=20.0, no_progress_minutes=10.0, grace_minutes=2.0)
        == "proxy-died"
    )
