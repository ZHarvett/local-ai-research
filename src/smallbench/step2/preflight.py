"""The shared Step 2 GPU pre-flight (D35, T-209 S4).

Every Step 2 GPU tool uses this one function: the E-019 idle link check, the E-022 storage
gate, the leftover run-directory refusal, the GPU lock, the D35 GPU-busy flag (written at
start and again at the end), and the wait for a running Tier B job container (refuse when it
is still running after 10 minutes).
"""

from __future__ import annotations

import contextlib
import subprocess
import time
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ..run import env, unit

REPO_ROOT = Path(__file__).resolve().parents[3]
GPU_BUSY = REPO_ROOT / "data" / "bench" / "cache" / "gpu-busy"
TIERB_LABEL = "smallbench.tierb-job"
TIERB_WAIT_S = 600
TIERB_POLL_S = 10
FLAG_MINUTES = 20


class PreflightError(Exception):
    """A pre-flight refusal (the caller prints it and exits)."""

    def __init__(self, message: str, *, escalate: bool = True):
        super().__init__(message)
        self.escalate = escalate


def write_gpu_busy(root: Path = REPO_ROOT, *, now=None) -> Path:
    now = now or datetime.now(UTC)
    flag = root / "data" / "bench" / "cache" / "gpu-busy"
    flag.parent.mkdir(parents=True, exist_ok=True)
    expiry = (now + timedelta(minutes=FLAG_MINUTES)).strftime("%Y-%m-%dT%H:%M:%SZ")
    flag.write_text(expiry + "\n", encoding="utf-8")
    return flag


def tierb_container_running() -> bool:
    p = subprocess.run(
        ["docker", "ps", "-q", "--filter", f"label={TIERB_LABEL}"],
        capture_output=True,
        text=True,
        errors="replace",
    )
    return bool(p.stdout.strip())


def wait_for_tierb(
    *,
    running=None,
    clock=time.monotonic,
    sleep=time.sleep,
    wait_s: float = TIERB_WAIT_S,
    poll_s: float = TIERB_POLL_S,
) -> bool:
    """Wait for a running Tier B container; True when none is running, False on timeout."""
    running = running or tierb_container_running
    deadline = clock() + wait_s
    while running():
        if clock() >= deadline:
            return False
        sleep(poll_s)
    return True


@dataclass
class Deps:
    root: Path = REPO_ROOT
    idle_check: object = env.idle_link_check
    storage_check: object = env.storage_gate
    lock: object = unit.gpu_lock
    running: object = None
    wait_s: float = TIERB_WAIT_S
    poll_s: float = TIERB_POLL_S
    clock: object = None
    sleep: object = None


@contextlib.contextmanager
def preflight(leftover: Path | None = None, deps: Deps | None = None):
    """Yield the GPU-lock holder after every check; refresh the busy flag on exit."""
    deps = deps or Deps()
    ok, value = deps.idle_check()
    if not ok:
        raise PreflightError(f"idle link check read {value!r}, want '4, 8' (E-019 rule 3)")
    problems = deps.storage_check()
    if problems:
        raise PreflightError("storage gate (E-022 rule 5): " + "; ".join(problems))
    if leftover is not None and leftover.exists():
        raise PreflightError(f"leftover run directory: {leftover}", escalate=False)
    with deps.lock(deps.root) as holder:
        write_gpu_busy(deps.root)
        try:
            kwargs = {"running": deps.running, "wait_s": deps.wait_s, "poll_s": deps.poll_s}
            if deps.clock is not None:
                kwargs["clock"] = deps.clock
            if deps.sleep is not None:
                kwargs["sleep"] = deps.sleep
            if not wait_for_tierb(**kwargs):
                raise PreflightError(
                    f"a Tier B job container is still running after {deps.wait_s:.0f}s"
                )
            yield holder
        finally:
            write_gpu_busy(deps.root)
