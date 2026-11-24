"""The night script's ordered refusal checks (T-111 S3), in Python so they are testable.

scripts/bench-campaign.sh calls ``campaign preflight NAME`` before it starts the sampler.
The checks run in the card's order and the first failure is a one-line reason: no other
night / admission job / llama-server; /mnt/hdd mounted; the Docker daemon answers; R14
(frozen code, recording the first night's commit); R13 (the full baseline, ESCALATE on a
mismatch); check-quiet.sh; and a status that allows running. Every probe is injectable.
"""

from __future__ import annotations

import subprocess
from dataclasses import dataclass
from pathlib import Path

from ..run import env, unit
from . import book

REPO_ROOT = Path(__file__).resolve().parents[3]
MOUNT_POINT = "/mnt/hdd"
FROZEN = (
    "src/",
    "scripts/",
    "configs/",
    "pyproject.toml",
    "uv.lock",
    "docs/recon/bench-commands.env",
)
R13_KEYS = (
    "kernel",
    "nvidia_driver",
    "driver_cuda_version",
    "libcudart_sha256",
    "llama_server_sha256",
    "model_sha256",
    "dsh_lockfile_sha256",
    "dsh_tree_sha256",
    "node_runtime_sha256",
    "bench_commands_sha256",
)


def _pgrep(pattern, exact=False):
    args = ["pgrep", "-x" if exact else "-f", pattern]
    return subprocess.run(args, capture_output=True).returncode == 0


def _mounted():
    return subprocess.run(["mountpoint", "-q", MOUNT_POINT]).returncode == 0


def _docker_ok():
    return subprocess.run(["docker", "info"], capture_output=True).returncode == 0


def _git(root, args):
    p = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    return p.stdout.strip()


def _quiet(root):
    return subprocess.run(["bash", str(root / "scripts/check-quiet.sh")]).returncode


@dataclass
class Deps:
    root: Path = REPO_ROOT
    pgrep: object = None
    mounted: object = None
    docker_ok: object = None
    git: object = None
    current_identity: object = None
    quiet: object = None
    commit: object = None

    def __post_init__(self):
        if self.pgrep is None:
            self.pgrep = _pgrep
        if self.mounted is None:
            self.mounted = _mounted
        if self.docker_ok is None:
            self.docker_ok = _docker_ok
        if self.git is None:
            self.git = lambda args: _git(self.root, args)
        if self.current_identity is None:
            self.current_identity = lambda: env.collect_baseline(self.root)
        if self.quiet is None:
            self.quiet = lambda: _quiet(self.root)
        if self.commit is None:
            self.commit = unit.git_commit


def _frozen(path):
    return any(path == f or path.startswith(f) for f in FROZEN)


def r14_reason(deps, first_commit):
    """R14: no uncommitted change and no committed change since the first night under the
    frozen paths. Data, docs, reports and bookkeeping may change."""
    for line in deps.git(["status", "--porcelain"]).splitlines():
        path = line[3:].strip()
        if " -> " in path:
            path = path.split(" -> ", 1)[1]
        if _frozen(path):
            return "R14 uncommitted change under frozen path: " + path
    if first_commit:
        for path in deps.git(["diff", "--name-only", first_commit, "HEAD"]).splitlines():
            if _frozen(path):
                return "R14 committed change since the first night: " + path
    return None


def r13_diffs(baseline, current):
    return [k for k in R13_KEYS if baseline.get(k) != current.get(k)]


def check(name, deps=None):
    """Return (ok, reason). The first failing check in the card's order wins."""
    deps = deps or Deps()
    root = deps.root
    if deps.pgrep("smallbench campaign run"):
        return False, "another benchmark night is running"
    if deps.pgrep("smallbench admit run"):
        return False, "an admission job is running"
    if deps.pgrep("llama-server", exact=True):
        return False, "a llama-server is running"
    if not deps.mounted():
        return False, "/mnt/hdd is not mounted"
    if not deps.docker_ok():
        return False, "the Docker daemon does not answer"

    st = book.read_status(root, name) or {}
    first_commit = st.get("first_commit")
    if not first_commit:
        first_commit = deps.commit(root)
        book.write_status(root, name, first_commit=first_commit)
    reason = r14_reason(deps, first_commit)
    if reason:
        return False, reason

    baseline_path = root / "data/bench/env/baseline.json"
    if not baseline_path.exists():
        return False, "R13 baseline.json missing; run smallbench run baseline"
    baseline = env.load_baseline(baseline_path)
    diffs = r13_diffs(baseline, deps.current_identity())
    if diffs:
        book.write_status(root, name, status="ESCALATE", stop_reason="r13-mismatch")
        return False, "R13 frozen identity differs: " + ", ".join(diffs)

    if deps.quiet() != 0:
        return False, "check-quiet.sh: the machine is not quiet"

    scope = book.read_scope(root, name)
    status = (book.read_status(root, name) or {}).get("status", "NOT-STARTED")
    if status == "RUNNING":
        return False, "campaign already RUNNING"
    if status in ("ESCALATE", "BUDGET"):
        return False, "campaign " + status + " needs an approved decision"
    if status == "COMPLETE":
        return False, "campaign already COMPLETE"
    if status == "INTERIM" and scope is None:
        return False, "campaign INTERIM needs a scope decision first"
    return True, "ok"
