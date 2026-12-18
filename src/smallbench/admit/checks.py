"""R15 admission checks, run in locked-down containers (S3).

Each check container: `docker run -d --network none --cpus 2 --cpu-shares 256`
(plus `--blkio-weight 100` where the host cgroup v2 io controller supports it),
labelled smallbench=admit. Test commands inside run under `nice -n 10` (and
`ionice -c 3` where the image has ionice). Evaluation uses the source's own
tests/test.sh and tests/parser.py (the T-106 S6 re-run mechanism); the reference
solution is applied by the source's own solution/solve.sh.
"""

from __future__ import annotations

import json
import os
import subprocess
import tempfile
import tomllib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from ..images.manager import LABEL, DockerError
from ..tasks.loader import REPO_ROOT, Task

DSH_VERSION = "0.2.1-rc.5"
NODE_RUNTIME_DIR = REPO_ROOT / "third_party" / "node-runtime"
DSH_DIR = REPO_ROOT / "third_party" / "node"
HUB_CACHE = REPO_ROOT / "data" / "bench" / "cache" / "hub"
# R15 d: a solution line "appears" in the agent text with its diff marker removed.
_FAIL_STATUSES = {"FAILED", "ERROR"}


def blkio_supported() -> bool:
    """cgroup v2 with the io controller (Docker maps --blkio-weight to io.weight)."""
    try:
        controllers = Path("/sys/fs/cgroup/cgroup.controllers").read_text()
    except OSError:
        return False
    return "io" in controllers.split()


class ContainerRunner:
    """Starts and drives admission containers; tests replace it with a fake."""

    def __init__(self, *, blkio: bool | None = None):
        self.blkio = blkio_supported() if blkio is None else blkio

    def start(self, image: str, mounts: tuple[tuple[Path, str], ...] = ()) -> str:
        args = [
            "docker",
            "run",
            "-d",
            "--network",
            "none",
            "--cpus",
            "2",
            "--cpu-shares",
            "256",
            "--label",
            f"{LABEL}=admit",
        ]
        if self.blkio:
            args += ["--blkio-weight", "100"]
        for src, dst in mounts:
            args += ["-v", f"{src}:{dst}:ro"]
        args += [image, "sleep", "infinity"]
        p = subprocess.run(args, capture_output=True, text=True, errors="replace")
        if p.returncode != 0:
            raise DockerError(f"container start failed: {p.stderr.strip()}")
        return p.stdout.strip()

    def exec(self, cid: str, cmd: str) -> tuple[int, str]:
        p = subprocess.run(
            ["docker", "exec", cid, "bash", "-c", cmd],
            capture_output=True,
            text=True,
            errors="replace",
        )
        return p.returncode, p.stdout + p.stderr

    def cp_to(self, cid: str, src: Path, dst: str) -> None:
        p = subprocess.run(["docker", "cp", str(src), f"{cid}:{dst}"], capture_output=True)
        if p.returncode != 0:
            raise DockerError(f"docker cp {src} -> {cid}:{dst} failed")

    def read_file(self, cid: str, remote: str) -> str:
        with tempfile.TemporaryDirectory(prefix="smallbench-admit-") as td:
            dest = Path(td) / "file"
            p = subprocess.run(["docker", "cp", f"{cid}:{remote}", str(dest)], capture_output=True)
            if p.returncode != 0:
                raise DockerError(f"docker cp {cid}:{remote} failed")
            return dest.read_text(encoding="utf-8")

    def stop(self, cid: str) -> None:
        subprocess.run(["docker", "rm", "-f", cid], capture_output=True)


def ensure_hub(task_id: str, cache_root: Path = HUB_CACHE) -> Path:
    """The source's own task files via the pinned Harbor CLI (T-106 S3 mechanism)."""
    dest = cache_root / task_id
    if (dest / "tests" / "test.sh").exists():
        return dest
    cache_root.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, "HOME": "/tmp/local-ai-research-harbor-home"}
    p = subprocess.run(
        ["uv", "run", "harbor", "download", f"swe-rebench/{task_id}", "-o", str(cache_root)],
        env=env,
        capture_output=True,
        text=True,
    )
    if p.returncode != 0 or not (dest / "tests" / "test.sh").exists():
        raise DockerError(f"harbor download {task_id}: {p.stderr.strip()[-500:]}")
    return dest


def verifier_timeout(hub_dir: Path) -> int:
    return int(tomllib.loads((hub_dir / "task.toml").read_text())["verifier"]["timeout_sec"])


def check_agent_text(task: Task) -> dict:
    """R15 d: problem statement only, and no reference-solution line >= 20 chars in it.

    Only line numbers are recorded, never the patch text (D17: no dataset text in git).
    """
    leaks = []
    for n, line in enumerate(task.reference_patch.splitlines()):
        if line.startswith(("+++", "---")):
            continue
        content = line[1:] if line[:1] in " +-" else line
        if len(content) >= 20 and content in task.agent_text:
            leaks.append(n)
    return {"pass": not leaks, "leak_count": len(leaks), "leak_line_numbers": leaks[:5]}


def check_base_commit(runner: ContainerRunner, cid: str, base_commit: str) -> dict:
    """R15 g: the repository at the image's working directory is at the base commit."""
    cmd = (
        'd=/testbed; [ -d "$d/.git" ] || d=$(find / -maxdepth 3 -name .git -type d '
        '2>/dev/null | head -1 | sed "s|/.git$||"); git -C "$d" rev-parse HEAD'
    )
    rc, out = runner.exec(cid, cmd)
    head = out.strip().splitlines()[-1] if out.strip() else ""
    return {"pass": rc == 0 and head == base_commit, "head": head, "expected": base_commit}


def check_dsh(runner: ContainerRunner, cid: str) -> dict:
    """R15 e: the pinned dsh starts with the mounted runtime and prints 0.2.1-rc.5."""
    rc, out = runner.exec(
        cid,
        "/opt/node-runtime/bin/node /opt/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js --version",
    )
    return {"pass": rc == 0 and out.strip() == DSH_VERSION, "version": out.strip()}


def eval_run(
    runner: ContainerRunner, image: str, hub_dir: Path, *, solve: bool, timeout_sec: int
) -> dict:
    """One fresh evaluation container: optional solve.sh, then the source's test.sh."""
    cid = runner.start(image)
    try:
        runner.exec(cid, "mkdir -p /tests /logs/verifier")
        runner.cp_to(cid, hub_dir / "tests" / "test.sh", "/tmp/eval-test.sh")
        runner.cp_to(cid, hub_dir / "tests" / "parser.py", "/tests/parser.py")
        runner.cp_to(cid, hub_dir / "tests" / "config.json", "/tests/config.json")
        if solve:
            runner.cp_to(cid, hub_dir / "solution" / "solve.sh", "/tmp/solve.sh")
            rc, out = runner.exec(cid, "bash /tmp/solve.sh")
            if rc != 0:
                return {"error": f"solve.sh exit {rc}", "output": out[-2000:]}
        rc, _ = runner.exec(cid, "command -v ionice")
        prefix = "ionice -c 3 " if rc == 0 else ""
        rc, out = runner.exec(
            cid, f"{prefix}nice -n 10 timeout {timeout_sec} bash /tmp/eval-test.sh"
        )
        try:
            report = json.loads(runner.read_file(cid, "/logs/verifier/report.json"))
        except (DockerError, json.JSONDecodeError) as e:
            return {"error": f"no report.json: {e}", "eval_exit": rc, "output": out[-2000:]}
        report["eval_exit"] = rc
        return report
    finally:
        runner.stop(cid)


def _summary(report: dict) -> dict:
    if "error" in report:
        return {"error": report["error"]}
    counts: dict = {}
    for group in ("fail_to_pass", "pass_to_pass"):
        statuses: dict[str, int] = {}
        for s in report.get(group, {}).values():
            statuses[s] = statuses.get(s, 0) + 1
        counts[group] = statuses
    counts["resolved"] = report.get("resolved", False)
    return counts


def check_abc(
    task: Task,
    hub_dir: Path,
    runner: ContainerRunner,
    image: str,
    timeout_sec: int,
    max_parallel: int = 2,
    evidence_dir: Path | None = None,
) -> dict[str, dict]:
    """R15 a/b/c: 3 no-change and 3 reference-solution runs, identical within each."""
    with ThreadPoolExecutor(max_workers=max_parallel) as ex:
        futures = [
            ex.submit(eval_run, runner, image, hub_dir, solve=solve, timeout_sec=timeout_sec)
            for solve in (False, False, False, True, True, True)
        ]
        runs = [f.result() for f in futures]
    if evidence_dir is not None:
        evidence_dir.mkdir(parents=True, exist_ok=True)
        for k, report in enumerate(runs):
            (evidence_dir / f"run-{k}.json").write_text(json.dumps(report, indent=1))
    nop, sol = runs[:3], runs[3:]

    def fingerprint(r: dict) -> str:
        return json.dumps([r.get("fail_to_pass"), r.get("pass_to_pass")], sort_keys=True)

    a_ok = all(
        "error" not in r
        and r.get("fail_to_pass")
        and all(s in _FAIL_STATUSES for s in r["fail_to_pass"].values())
        for r in nop
    )
    b_ok = all("error" not in r and r.get("resolved") for r in sol)
    no_errors = all("error" not in r for r in runs)
    c_ok = (
        no_errors
        and len({fingerprint(r) for r in nop}) == 1
        and len({fingerprint(r) for r in sol}) == 1
    )
    return {
        "a": {"pass": a_ok, "runs": [_summary(r) for r in nop]},
        "b": {"pass": b_ok, "runs": [_summary(r) for r in sol]},
        "c": {
            "pass": c_ok,
            "identical_nop": len({fingerprint(r) for r in nop}) == 1,
            "identical_solution": len({fingerprint(r) for r in sol}) == 1,
        },
    }
