"""The Step 2 llama-server launcher (T-209 S3/S4): Step 0's renderer plus the Step 2 keys.

Step 0's strict ServerConfig has no fields for -ot, --lazy-mode, --jinja or sampling flags
(T-228's first-light deviation). The Step 2 server TOML carries them; this module writes a
copy without those keys for scripts/launch-server-step2.sh and passes them to llama-server
through its documented LLAMA_ARG_* environment instead.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import tempfile
from pathlib import Path

import httpx

from smallpc import harness

REPO_ROOT = Path(__file__).resolve().parents[3]
STEP2_ONLY = ("override_tensor", "lazy_mode", "jinja", "reasoning_budget", "sampling")
ENV_NAMES = {
    "temperature": "LLAMA_ARG_TEMPERATURE",
    "top_p": "LLAMA_ARG_TOP_P",
    "top_k": "LLAMA_ARG_TOP_K",
    "min_p": "LLAMA_ARG_MIN_P",
    "presence_penalty": "LLAMA_ARG_PRESENCE_PENALTY",
    "repetition_penalty": "LLAMA_ARG_REPEAT_PENALTY",
}


def _scalar(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return json.dumps(str(value))


def render_copy(config_path: Path, out_dir: Path) -> tuple[Path, dict]:
    """Write the renderable copy; return (path, Step 2 settings)."""
    import tomllib

    data = tomllib.loads(config_path.read_text(encoding="utf-8"))
    step2 = {key: data.pop(key) for key in STEP2_ONLY if key in data}
    out_dir.mkdir(parents=True, exist_ok=True)
    target = out_dir / "server-render.toml"
    lines = [f"{key} = {_scalar(value)}" for key, value in data.items()]
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target, step2


def launch_env(step2: dict) -> dict:
    """The LLAMA_ARG_* environment for the Step 2-only settings."""
    env = {}
    if step2.get("override_tensor"):
        tensors = ",".join(f"{name}=CPU" for name in step2["override_tensor"])
        env["LLAMA_ARG_OVERRIDE_TENSOR"] = tensors
    if step2.get("lazy_mode") is not None:
        env["LLAMA_ARG_LAZY_MODE"] = str(step2["lazy_mode"])
    if step2.get("jinja") is not None:
        env["LLAMA_ARG_JINJA"] = "1" if step2["jinja"] else "0"
    if step2.get("reasoning_budget") is not None:
        env["LLAMA_ARG_REASONING_BUDGET"] = str(step2["reasoning_budget"])
    sampling = step2.get("sampling") or {}
    for key, name in ENV_NAMES.items():
        if key in sampling:
            env[name] = str(sampling[key])
    return env


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


class ServerError(Exception):
    pass


class Step2Server:
    """llama-server through scripts/launch-server-step2.sh only (rule 4)."""

    def __init__(self, root: Path = REPO_ROOT):
        self.root = root

    def launch(self, config_path: Path, run_id: str, health_timeout_s: int, holder: str) -> dict:
        work = Path(tempfile.mkdtemp(prefix="smallbench-step2-config-", dir="/tmp"))
        try:
            render_path, step2 = render_copy(config_path, work)
            p = subprocess.run(
                [
                    "bash",
                    str(self.root / "scripts/launch-server-step2.sh"),
                    "--run-id",
                    run_id,
                    "--health-timeout",
                    str(int(health_timeout_s)),
                    str(render_path),
                ],
                capture_output=True,
                text=True,
                errors="replace",
                cwd=self.root,
                env={
                    **os.environ,
                    **launch_env(step2),
                    "SMALLPC_GPU_LOCK_HELD": holder,
                },
            )
        finally:
            for child in work.iterdir():
                child.unlink(missing_ok=True)
            work.rmdir()
        if p.returncode != 0:
            raise ServerError(p.stderr.strip()[-2000:] or p.stdout.strip()[-2000:])
        run_dir = next(
            line.removeprefix("run-dir: ").strip()
            for line in p.stdout.splitlines()
            if line.startswith("run-dir: ")
        )
        server = _server_section(config_path)
        return {
            "run_dir": Path(run_dir),
            "pid": int((Path(run_dir) / "server.pid").read_text().strip()),
            "host": server.get("host", "127.0.0.1"),
            "port": int(server["port"]),
        }

    def props(self, base_url: str) -> harness.ServerProps:
        return harness.fetch_props(base_url)

    def props_raw(self, base_url: str) -> dict:
        url = f"{base_url.rstrip('/')}/props"
        return httpx.Client(timeout=30).get(url).raise_for_status().json()

    def stop(self, run_dir: Path) -> None:
        p = subprocess.run(
            ["bash", str(self.root / "scripts/stop-server.sh"), "--timeout", "60", str(run_dir)],
            capture_output=True,
            text=True,
            errors="replace",
        )
        if p.returncode != 0:
            raise ServerError(f"stop-server: {p.stderr.strip()[-500:]}")

    def log(self, run_dir: Path) -> str:
        return (run_dir / "server.log").read_text(errors="replace")

    def tokenize(self, base_url: str, text: str) -> int:
        """R22: the reasoning token count from the running server's /tokenize."""
        body = httpx.Client(timeout=60).post(
            f"{base_url.rstrip('/')}/tokenize", json={"content": text}
        )
        body.raise_for_status()
        data = body.json()
        tokens = data.get("tokens")
        return len(tokens) if isinstance(tokens, list) else int(data.get("n_tokens") or 0)


def _server_section(config_path: Path) -> dict:
    import tomllib

    return tomllib.loads(Path(config_path).read_text(encoding="utf-8"))
