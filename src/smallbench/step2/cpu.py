"""D34: CPU use by processes outside the run, sampled every 30 seconds.

The sampler reads /proc/stat and subtracts the CPU time of the run's own processes (the
server and the proxy) from the whole machine's busy time. dsh runs inside a container; its
CPU time is not attributed to the run here, so the figure is an upper bound for those
processes (shortcut: container processes count as outside the run, upgrade only if the
report needs exact per-process attribution).
"""

from __future__ import annotations

import os
import threading
import time

HZ = os.sysconf("SC_CLK_TCK")


def _cpu_totals() -> tuple[int, int]:
    with open("/proc/stat", encoding="utf-8") as f:
        parts = f.readline().split()[1:]
    values = [int(v) for v in parts]
    total = sum(values)
    idle = values[3] + (values[4] if len(values) > 4 else 0)
    return total, idle


def _proc_ticks(pid: int) -> int:
    try:
        with open(f"/proc/{pid}/stat", encoding="utf-8") as f:
            fields = f.read().rsplit(")", 1)[1].split()
        return int(fields[11]) + int(fields[12])  # utime, stime
    except (OSError, IndexError, ValueError):
        return 0


class CpuOutsideSampler:
    def __init__(self, pids, interval_s: float = 30.0):
        self.pids = pids  # callable returning the run's live pids
        self.interval_s = interval_s
        self.samples: list[float] = []
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last = None
        self._last_proc = 0

    def start(self) -> None:
        self._last = (*_cpu_totals(), time.monotonic(), self._run_ticks())
        self._thread = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=5)

    def _run_ticks(self) -> int:
        return sum(_proc_ticks(pid) for pid in self.pids() if pid)

    def _loop(self) -> None:
        while not self._stop.wait(self.interval_s):
            self.sample()

    def sample(self) -> None:
        total, idle = _cpu_totals()
        now = time.monotonic()
        run_ticks = self._run_ticks()
        last_total, last_idle, last_wall, last_proc = self._last
        elapsed = max(now - last_wall, 1e-9)
        busy = ((total - last_total) - (idle - last_idle)) / HZ
        own = (run_ticks - last_proc) / HZ
        ncpu = os.cpu_count() or 1
        fraction = max(0.0, min(1.0, (busy - own) / (elapsed * ncpu)))
        self.samples.append(fraction)
        self._last = (total, idle, now, run_ticks)

    def summary(self) -> dict:
        if not self.samples:
            return {"mean": None, "p95": None, "samples": 0}
        ordered = sorted(self.samples)
        p95 = ordered[min(len(ordered) - 1, int(round(0.95 * (len(ordered) - 1))))]
        return {"mean": sum(ordered) / len(ordered), "p95": p95, "samples": len(ordered)}
