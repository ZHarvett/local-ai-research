"""The agent container: a Harbor nop trial of a probe task, driven as in the T-106 spike.

RUNNER_CMD (docs/recon/bench-commands.env) with the spike's no-network overlay and R11
mounts; the keep-alive verifier holds the trial open while dsh is driven by docker exec
(the S6 re-run trial script). The host bridge listener is smallpc.netbridge used unmodified,
in process; the container side is netbridge.py docker-cp'd and run unmodified. The socket is
created per attempt under /tmp/local-ai-research-bridge/ and removed afterwards (R11).
"""

from __future__ import annotations

import contextlib
import json
import os
import signal
import subprocess
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from smallpc import netbridge

from ..agents import dsh
from ..images.manager import DockerError

REPO_ROOT = Path(__file__).resolve().parents[3]
HARBOR_HOME = "/tmp/local-ai-research-harbor-home"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _docker(args: list[str], **kw) -> subprocess.CompletedProcess:
    p = subprocess.run(["docker", *args], capture_output=True, text=True, errors="replace", **kw)
    if p.returncode != 0:
        raise DockerError(f"docker {' '.join(args[:3])}: {p.stderr.strip()[-500:]}")
    return p


@dataclass
class AgentResult:
    exit_code: int
    events: str
    debug: str
    patch: str
    agent_start: str
    agent_end: str
    session_logs: dict[str, bytes] | None = None


class HarborTrial:
    """One attempt's container lifecycle; tests replace it with a fake."""

    def __init__(self, root: Path = REPO_ROOT):
        self.root = root
        self.proc: subprocess.Popen | None = None
        self.srv = None
        self.sock: Path | None = None
        self.cid: str | None = None
        self.keep_alive_s = 0
        self.attempt_dir: Path | None = None

    # -- lifecycle ---------------------------------------------------------

    def start(
        self,
        image: str,
        attempt_dir: Path,
        cap_s: int,
        hub_env: dict,
        port: int,
        job_name: str,
        bridge=None,
    ) -> str:
        self.attempt_dir = attempt_dir
        self.keep_alive_s = cap_s + 600
        probe = attempt_dir / "probe-task"
        for rel, text in dsh.probe_task_files(image, cap_s, hub_env).items():
            f = probe / rel
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(text, encoding="utf-8")
        overlay = attempt_dir / "overlay.yaml"
        overlay.write_text(dsh.overlay_yaml(), encoding="utf-8")

        self.sock = Path(dsh.BRIDGE_SOCK_DIR) / f"{job_name}.sock"
        self.sock.parent.mkdir(parents=True, exist_ok=True)
        # bridge(sock) -> a listener with .close(): the D20 endpoint bridge replaces the byte
        # forward to llama-server; without it the T-108 path is unchanged
        self.srv = (
            bridge(self.sock)
            if bridge
            else netbridge.serve_unix_to_tcp(self.sock, "127.0.0.1", port)
        )

        mounts = json.dumps(
            [
                {
                    "type": "bind",
                    "source": str(self.root / "third_party/node-runtime"),
                    "target": "/opt/node-runtime",
                    "read_only": True,
                },
                {
                    "type": "bind",
                    "source": str(self.root / "third_party/node"),
                    "target": "/opt/dsh",
                    "read_only": True,
                },
                {"type": "bind", "source": str(self.sock), "target": f"/bridge/{job_name}.sock"},
            ]
        )
        jobs_dir = attempt_dir / "jobs"
        Path(HARBOR_HOME).mkdir(parents=True, exist_ok=True)
        log = (attempt_dir / "harbor.log").open("w")
        self.proc = subprocess.Popen(
            [
                "uv",
                "run",
                "harbor",
                "run",
                "--path",
                str(probe),
                "--agent",
                "nop",
                "--env",
                "docker",
                "--jobs-dir",
                str(jobs_dir),
                "--job-name",
                job_name,
                "--n-concurrent",
                "1",
                "--yes",
                "--extra-docker-compose",
                str(overlay),
                "--mounts",
                mounts,
            ],
            cwd=self.root,
            env={**os.environ, "HOME": HARBOR_HOME},
            stdout=log,
            stderr=subprocess.STDOUT,
            start_new_session=True,  # own process group: uv's harbor child dies with it
        )
        try:
            trial = self._wait_trial_dir(jobs_dir / job_name)
            self.cid = self._wait_container(trial.name)
            self._setup_bridge(port, job_name)
            return self.cid
        except Exception:
            self.finish()
            raise

    def _wait_trial_dir(self, job_dir: Path, timeout_s: float = 180) -> Path:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            if self.proc and self.proc.poll() is not None:
                raise DockerError(f"harbor trial exited early ({self.proc.returncode})")
            if job_dir.exists():
                trials = [p for p in job_dir.iterdir() if p.is_dir() and "__" in p.name]
                if trials:
                    return trials[0]
            time.sleep(1)
        raise DockerError("harbor trial directory did not appear")

    def _wait_container(self, trial_name: str, timeout_s: float = 180) -> str:
        # Harbor's trial id is mixed-case but Docker lowercases container names, so the
        # name filter must be lowercased (the T-108 smoke run's first attempt missed this).
        needle = trial_name.lower()
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            p = subprocess.run(
                ["docker", "ps", "-q", "--filter", f"name={needle}"],
                capture_output=True,
                text=True,
                errors="replace",
            )
            ids = p.stdout.split()
            if ids:
                return ids[0]
            time.sleep(2)
        raise DockerError("agent container did not appear")

    def _setup_bridge(self, port: int, job_name: str) -> None:
        assert self.cid is not None
        _docker(
            ["cp", str(self.root / "src/smallpc/netbridge.py"), f"{self.cid}:/tmp/netbridge.py"]
        )
        rc = subprocess.run(
            ["docker", "exec", self.cid, "bash", "-c", "command -v python3"],
            capture_output=True,
            text=True,
            errors="replace",
        )
        python = rc.stdout.strip() if rc.returncode == 0 else "/opt/conda/bin/python"
        p = subprocess.run(
            [
                "docker",
                "exec",
                "-d",
                self.cid,
                python,
                "/tmp/netbridge.py",
                "run",
                "--bridge",
                f"{port}:/bridge/{job_name}.sock",
                "--",
                "sleep",
                "infinity",
            ],
            capture_output=True,
            text=True,
            errors="replace",
        )
        if p.returncode != 0:
            raise DockerError(f"in-container bridge listener failed: {p.stderr.strip()}")
        health = (
            "import urllib.request; "
            f"print(urllib.request.urlopen('http://127.0.0.1:{port}/health', timeout=10)"
            ".read().decode())"
        )
        deadline = time.monotonic() + 60
        while time.monotonic() < deadline:
            rc = subprocess.run(
                ["docker", "exec", self.cid, python, "-c", health],
                capture_output=True,
                text=True,
                errors="replace",
            )
            if rc.returncode == 0 and '"ok"' in rc.stdout:
                return
            time.sleep(2)
        raise DockerError("endpoint not reachable through the bridge")

    def container_started_at(self) -> str:
        assert self.cid is not None
        p = _docker(["inspect", "--format", "{{.State.StartedAt}}", self.cid])
        return p.stdout.strip()

    # -- the agent ---------------------------------------------------------

    def run_dsh(self, cid: str, cap_s: int, problem: str, config: str) -> AgentResult:
        assert self.attempt_dir is not None
        (self.attempt_dir / "problem.txt").write_text(problem, encoding="utf-8")
        (self.attempt_dir / "dsh.cordis.patch.yml").write_text(config, encoding="utf-8")
        _docker(["cp", str(self.attempt_dir / "problem.txt"), f"{cid}:/tmp/problem.txt"])
        _docker(
            [
                "cp",
                str(self.attempt_dir / "dsh.cordis.patch.yml"),
                f"{cid}:/tmp/dsh.cordis.patch.yml",
            ]
        )
        agent_start = _now()
        p = subprocess.run(
            ["docker", "exec", "-w", dsh.WORKDIR, cid, "bash", "-c", dsh.dsh_command(cap_s)],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=cap_s + 90,
        )
        agent_end = _now()
        events = self._read_out(cid, "/tmp/events.jsonl")
        debug = self._read_out(cid, "/tmp/debug.log")
        session_logs = self._copy_session_logs(cid)
        patch = _docker(["exec", "-w", dsh.WORKDIR, cid, "git", "diff", "HEAD"]).stdout
        return AgentResult(
            exit_code=p.returncode,
            events=events,
            debug=debug,
            patch=patch,
            agent_start=agent_start,
            agent_end=agent_end,
            session_logs=session_logs,
        )

    def _copy_session_logs(self, cid: str) -> dict[str, bytes]:
        """E-024 rule 1: copy the dsh session log(s) out before teardown, decoded on the host."""
        assert self.attempt_dir is not None
        dest = self.attempt_dir / "session-logs"
        p = subprocess.run(
            ["docker", "cp", f"{cid}:{dsh.SESSION_DIR}", str(dest)],
            capture_output=True,
            text=True,
            errors="replace",
        )
        if p.returncode != 0 or not dest.exists():
            return {}
        return {
            f.relative_to(dest).as_posix(): f.read_bytes()
            for f in sorted(dest.rglob("*"))
            if f.is_file() and dsh.is_session_log(f.name)
        }

    def _read_out(self, cid: str, remote: str) -> str:
        p = subprocess.run(
            ["docker", "exec", cid, "cat", remote], capture_output=True, text=True, errors="replace"
        )
        return p.stdout if p.returncode == 0 else ""

    def stop_agent(self, cid: str) -> None:
        """The request cap (D14): SIGINT dsh inside the container; timeout's INT path."""
        subprocess.run(
            ["docker", "exec", cid, "bash", "-c", "pkill -INT -f 'dsh/lib/bin.js' || true"],
            capture_output=True,
        )

    # -- teardown ----------------------------------------------------------

    def finish(self) -> None:
        if self.cid:
            # exact /proc cmdline match, as in the spike: end the keep-alive so the probe
            # verifier completes and Harbor tears the trial down cleanly
            kill_sleep = (
                "import os,signal; [os.kill(int(p),signal.SIGTERM) for p in os.listdir('/proc') "
                "if p.isdigit() and open('/proc/'+p+'/cmdline','rb').read()=="
                f"b'sleep\\x00{self.keep_alive_s}\\x00']"
            )
            rc = subprocess.run(
                ["docker", "exec", self.cid, "bash", "-c", "command -v python3"],
                capture_output=True,
                text=True,
                errors="replace",
            )
            python = rc.stdout.strip() if rc.returncode == 0 else "/opt/conda/bin/python"
            subprocess.run(
                ["docker", "exec", self.cid, python, "-c", kill_sleep], capture_output=True
            )
        if self.proc:
            try:
                self.proc.wait(timeout=180)
            except subprocess.TimeoutExpired:
                if self.cid:
                    subprocess.run(["docker", "rm", "-f", self.cid], capture_output=True)
                try:
                    self.proc.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    # kill the whole group: `uv run` spawns harbor as a child process
                    with contextlib.suppress(OSError):
                        os.killpg(self.proc.pid, signal.SIGKILL)
                    self.proc.wait(timeout=10)
            self.proc = None
        if self.cid:
            subprocess.run(["docker", "rm", "-f", self.cid], capture_output=True)
            self.cid = None
        if self.srv is not None:
            self.srv.close()
            self.srv = None
        if self.sock is not None:
            self.sock.unlink(missing_ok=True)
            self.sock = None
