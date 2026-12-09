"""Start and stop effortctl for one Step 2 attempt (D23, D31, R22).

The proxy sits between the container's unix-socket bridge and llama-server; the bridge (and
therefore the dsh template) targets the proxy's port, never the server's. A fresh proxy is
started for every run and stopped before the server.
"""

from __future__ import annotations

import subprocess
import time
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[3]
HEALTH_TIMEOUT_S = 60


class ProxyError(Exception):
    pass


class Proxy:
    def __init__(self, root: Path = REPO_ROOT):
        self.root = root
        self.proc: subprocess.Popen | None = None

    def start(
        self,
        *,
        listen_port: int,
        upstream: str,
        mode: str,
        policy: Path,
        log_path: Path,
        reattach_reasoning: bool = False,
        enforce_effort: bool = False,
        effort_level: str = "high",
        effort_field: str = "",
        strip_sampling: bool = False,
    ) -> dict:
        argv = [
            "uv",
            "run",
            "--package",
            "effortctl",
            "effortctl",
            "serve",
            "--listen",
            f"127.0.0.1:{listen_port}",
            "--upstream",
            upstream,
            "--mode",
            mode,
            "--log",
            str(log_path),
        ]
        if policy and str(policy):
            argv += ["--policy", str(policy)]
        if reattach_reasoning:
            argv.append("--reattach-reasoning")
        if enforce_effort:
            argv += [
                "--enforce-effort",
                effort_level or "high",
                "--effort-field",
                effort_field or "reasoning_effort",
            ]
        if strip_sampling:
            argv.append("--strip-sampling")
        log_path.parent.mkdir(parents=True, exist_ok=True)
        stderr = log_path.with_suffix(".stderr.log").open("w")
        self.proc = subprocess.Popen(
            argv,
            cwd=self.root,
            stdout=subprocess.DEVNULL,
            stderr=stderr,
            start_new_session=True,
        )
        deadline = time.monotonic() + HEALTH_TIMEOUT_S
        while time.monotonic() < deadline:
            if self.proc.poll() is not None:
                raise ProxyError(f"effortctl exited {self.proc.returncode}: {_tail(stderr)}")
            try:
                r = httpx.get(f"http://127.0.0.1:{listen_port}/effortctl/health", timeout=2)
                if r.status_code == 200 and r.json().get("ok"):
                    return {"pid": self.proc.pid, "port": listen_port}
            except (httpx.HTTPError, ValueError):
                pass
            time.sleep(0.2)
        raise ProxyError(f"effortctl did not answer /effortctl/health within {HEALTH_TIMEOUT_S}s")

    def alive(self) -> bool:
        return self.proc is not None and self.proc.poll() is None

    def stop(self) -> None:
        if self.proc is None:
            return
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                self.proc.kill()
                self.proc.wait(timeout=10)
        self.proc = None


def _tail(handle) -> str:
    try:
        handle.flush()
        path = handle.name
        return Path(path).read_text(errors="replace").strip()[-500:]
    except OSError:
        return ""
