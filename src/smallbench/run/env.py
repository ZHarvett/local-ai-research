"""System identity (R13) and the E-019 gates that every Step 1 GPU session passes.

baseline.json records the kernel, the NVIDIA driver and its CUDA version, the libcudart
llama-server loads and its SHA-256, the llama-server, model, dsh lockfile, installed dsh
tree, Node runtime and bench-commands.env SHA-256s. E-019 rule 3: the idle link check
(gen.max, width.max) must read "4, 8" before any server starts. E-019 rule 4: kernel,
driver and CUDA runtime are frozen; a session whose snapshot differs does not start.
E-022 rule 4: the storage gate (containerd on the /mnt/data device, root fs >= 10 GB
free, /mnt/data >= 20 GB free) runs before every image pull/load and GPU pre-flight.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from smallpc import envsnap

REPO_ROOT = Path(__file__).resolve().parents[3]
BASELINE_PATH = REPO_ROOT / "data" / "bench" / "env" / "baseline.json"
IDLE_LINK_QUERY = [
    "nvidia-smi",
    "--query-gpu=pcie.link.gen.max,pcie.link.width.max",
    "--format=csv,noheader",
]
CONTAINERD_ROOT = Path("/var/lib/containerd")
DATA_ROOT = Path("/mnt/data")
ROOT_MIN_FREE_GB = 10
DATA_MIN_FREE_GB = 20


def _run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if p.returncode != 0:
        raise RuntimeError(f"{' '.join(cmd)}: {p.stderr.strip()}")
    return p.stdout.strip()


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _sha256_tree(root: Path) -> str:
    """SHA-256 over every file under root, in sorted relative-path order."""
    h = hashlib.sha256()
    for f in sorted(p for p in root.rglob("*") if p.is_file()):
        h.update(str(f.relative_to(root)).encode() + b"\0" + _sha256_file(f).encode() + b"\n")
    return h.hexdigest()


def _libcudart(llama_server: Path) -> Path:
    """The libcudart llama-server loads: DT_NEEDED chain via ldd (E-019 rule 4 method)."""
    out = _run(["ldd", str(llama_server)])
    m = re.search(r"(libggml-cuda\.so\S*)\s+=>\s+(\S+)", out)
    if not m:
        raise RuntimeError("llama-server does not link libggml-cuda")
    out = _run(["ldd", m[2]])
    m = re.search(r"(libcudart\.so\S*)\s+=>\s+(\S+)", out)
    if not m:
        raise RuntimeError("libggml-cuda does not link libcudart")
    return Path(m[2]).resolve()


def idle_link_check() -> tuple[bool, str]:
    """E-019 rule 3: the negotiated maximum must be Gen4 x8 before any GPU time is logged."""
    value = _run(IDLE_LINK_QUERY)
    return value == "4, 8", value


def storage_gate(*, stat=os.stat, disk_free=None) -> list[str]:
    """E-022 rule 4: containerd's store shares /mnt/data's device (rule 1a bind mount),
    the root fs has >= 10 GB free and /mnt/data >= 20 GB free. Empty list = pass;
    probes are injectable for tests."""
    free = disk_free or (lambda p: shutil.disk_usage(p).free)
    problems = []
    try:
        if stat(CONTAINERD_ROOT).st_dev != stat(DATA_ROOT).st_dev:
            problems.append("containerd store not on the /mnt/data device (E-022 rule 1a)")
    except OSError as e:
        problems.append(f"containerd device check: {e}")
    for path, min_gb in ((Path("/"), ROOT_MIN_FREE_GB), (DATA_ROOT, DATA_MIN_FREE_GB)):
        try:
            got = free(path)
        except OSError as e:
            problems.append(f"{path} free-space check: {e}")
            continue
        if got < min_gb * 1e9:
            problems.append(f"{path} free {got / 1e9:.1f} GB < {min_gb} GB")
    return problems


def current_identity() -> dict:
    """The cheap E-019 rule-4 identity, for comparison against the baseline before a run."""
    return {
        "kernel": platform.release(),
        "nvidia_driver": _run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"]
        ),
        "libcudart_sha256": _sha256_file(
            _libcudart(REPO_ROOT / "third_party/llama.cpp/build/bin/llama-server")
        ),
    }


def check_env(baseline: dict, current: dict | None = None) -> list[str]:
    """Differences in the frozen identity (kernel, driver, CUDA runtime); empty = match."""
    current = current if current is not None else current_identity()
    return [
        f"{k}: baseline {baseline.get(k)!r} != current {current.get(k)!r}"
        for k in ("kernel", "nvidia_driver", "libcudart_sha256")
        if baseline.get(k) != current.get(k)
    ]


def collect_baseline(root: Path = REPO_ROOT) -> dict:
    """Every R13 value, computed from the files as they are now."""
    import tomllib

    machine = tomllib.loads((root / "configs/machine.toml").read_text())
    model_cfg = tomllib.loads((root / "configs/model.toml").read_text())
    harness_cfg = tomllib.loads((root / "configs/harness.toml").read_text())
    llama = Path(machine["paths"]["llama_server"])
    model = root / "models" / model_cfg["file"]
    cudart = _libcudart(llama)
    model_sha = _sha256_file(model)
    if model_sha != model_cfg["sha256"]:
        raise RuntimeError(f"model file sha256 {model_sha} != configs/model.toml pin")
    lockfile = root / harness_cfg["install"]["lockfile"]
    return {
        "captured_utc": datetime.now(UTC).isoformat(timespec="seconds"),
        "kernel": platform.release(),
        "nvidia_driver": _run(
            ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"]
        ),
        "driver_cuda_version": envsnap.cuda_versions()["driver_supports_cuda"],
        "libcudart_path": str(cudart),
        "libcudart_sha256": _sha256_file(cudart),
        "llama_server_sha256": _sha256_file(llama),
        "model_sha256": model_sha,
        "dsh_lockfile_sha256": _sha256_file(lockfile),
        "dsh_tree_sha256": _sha256_tree(root / "third_party/node"),
        "node_runtime_sha256": _sha256_file(root / "third_party/node-runtime/bin/node"),
        "bench_commands_sha256": _sha256_file(root / "docs/recon/bench-commands.env"),
    }


def write_baseline(path: Path = BASELINE_PATH, root: Path = REPO_ROOT) -> dict:
    baseline = collect_baseline(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(baseline, indent=1) + "\n", encoding="utf-8")
    return baseline


def load_baseline(path: Path = BASELINE_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))
