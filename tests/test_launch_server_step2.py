"""scripts/launch-server-step2.sh: the binary and model come from the server TOML.

Nothing here needs a GPU: llama-server is tests/fixtures/fake_llama_server.py.
"""

from __future__ import annotations

import difflib
import fcntl
import os
import re
import socket
import subprocess

import pytest

from conftest import FIXTURES, REPO

STEP0 = REPO / "scripts/launch-server.sh"
STEP2 = REPO / "scripts/launch-server-step2.sh"
STOP = REPO / "scripts/stop-server.sh"
FAKE = FIXTURES / "fake_llama_server.py"


def run(cmd, env=None, timeout=60):
    full = {**os.environ, **(env or {})}
    full.pop("SMALLPC_GPU_LOCK_HELD", None)
    return subprocess.run(
        [str(c) for c in cmd],
        capture_output=True,
        text=True,
        timeout=timeout,
        env=full,
        check=False,
    )


@pytest.fixture
def sandbox(tmp_path, free_port):
    machine = tmp_path / "machine.toml"
    machine.write_text(
        f'[paths]\nllama_server="{tmp_path}/unused"\nmodels_dir="{tmp_path}"\n'
        f'slot_save_dir="/dev/shm/local-ai-research-slots"\n'
        f"[server]\nport={free_port}\n"
    )
    env = {
        "SMALLPC_GPU_LOCK_FILE": str(tmp_path / "locks/gpu.lock"),
        "SMALLPC_LOG_ROOT": str(tmp_path / "logs"),
    }
    model = tmp_path / "model.gguf"
    cfg = write_cfg(tmp_path, "stock", model)
    launch = [
        STEP2,
        "--machine",
        machine,
        "--model-config",
        FIXTURES / "model.toml",
        "--health-timeout",
        "20",
    ]
    return {
        "env": env,
        "launch": launch,
        "cfg": cfg,
        "model": model,
        "logs": tmp_path / "logs",
        "port": free_port,
        "tmp": tmp_path,
        "machine": machine,
    }


def write_cfg(tmp, profile, model):
    cfg = tmp / f"{profile}-{len(list(tmp.glob('*.toml')))}.toml"
    cfg.write_text(
        f'profile = "{profile}"\ncontext = 4096\nmetrics = true\n'
        f'binary = "{FAKE}"\nmodel = "{model}"\n'
    )
    return cfg


def launch_ok(sb, run_id):
    r = run([*sb["launch"], "--run-id", run_id, sb["cfg"]], env=sb["env"])
    assert r.returncode == 0, r.stdout + r.stderr
    return sb["logs"] / run_id


def test_starts_the_binary_and_model_the_toml_names(sandbox):
    run_dir = launch_ok(sandbox, "s1")
    argv = (run_dir / "argv.txt").read_text().splitlines()
    assert argv[0] == str(FAKE)
    assert argv[argv.index("-m") + 1] == str(sandbox["model"])
    run([STOP, run_dir], env=sandbox["env"])


def test_dry_run_shows_the_toml_binary(sandbox):
    r = run([*sandbox["launch"], "--dry-run", sandbox["cfg"]], env=sandbox["env"])
    assert r.returncode == 0, r.stderr
    assert r.stdout.startswith(f"{FAKE} ")


def test_refuses_missing_binary(sandbox):
    sandbox["cfg"].write_text(
        f'profile = "stock"\ncontext = 4096\nbinary = "{sandbox["tmp"]}/nope"\n'
        f'model = "{sandbox["model"]}"\n'
    )
    r = run([*sandbox["launch"], "--run-id", "s2", sandbox["cfg"]], env=sandbox["env"])
    assert r.returncode != 0 and "not found or not executable" in r.stderr


def test_refuses_missing_keys_and_relative_paths(tmp_path):
    for body, message in [
        (f'profile = "stock"\nmodel = "{tmp_path}/m"\n', "no binary key"),
        (f'profile = "stock"\nbinary = "{FAKE}"\n', "no model key"),
        (
            f'profile = "stock"\nbinary = "rel/llama-server"\nmodel = "{tmp_path}/m"\n',
            "binary must be an absolute path",
        ),
        (
            f'profile = "stock"\nbinary = "{FAKE}"\nmodel = "rel.gguf"\n',
            "model must be an absolute path",
        ),
    ]:
        cfg = tmp_path / "bad.toml"
        cfg.write_text(body)
        r = run([STEP2, "--dry-run", cfg])
        assert r.returncode != 0 and message in r.stderr, r.stderr


def test_refuses_busy_port(sandbox):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        port = s.getsockname()[1]
        sandbox["machine"].write_text(
            f'[paths]\nllama_server="{sandbox["tmp"]}/unused"\n'
            f'models_dir="{sandbox["tmp"]}"\n'
            f'slot_save_dir="/dev/shm/local-ai-research-slots"\n[server]\nport={port}\n'
        )
        r = run([*sandbox["launch"], "--run-id", "s3", sandbox["cfg"]], env=sandbox["env"])
    assert r.returncode != 0 and "already in use" in r.stderr
    assert not (sandbox["logs"] / "s3").exists()


def test_refuses_when_gpu_lock_is_held(sandbox):
    lock = sandbox["tmp"] / "locks/gpu.lock"
    lock.parent.mkdir(parents=True)
    with open(lock, "w") as fh:
        fcntl.flock(fh, fcntl.LOCK_EX)
        r = run([*sandbox["launch"], "--run-id", "s4", sandbox["cfg"]], env=sandbox["env"])
    assert r.returncode != 0 and "GPU lock is held by another job" in r.stderr
    assert not (sandbox["logs"] / "s4").exists()


def test_refuses_slot_save_path_outside_dev_shm(sandbox):
    cfg = write_cfg(sandbox["tmp"], "tuned", sandbox["model"])
    cfg.write_text(cfg.read_text() + 'slot_save_path = "/tmp/not-dev-shm"\n')
    r = run([*sandbox["launch"], "--run-id", "s5", cfg], env=sandbox["env"])
    assert r.returncode != 0 and "slot-save path must be under" in r.stderr


def test_diff_from_step0_is_limited_to_binary_and_model():
    before = STEP0.read_text().splitlines()
    after = STEP2.read_text().splitlines()
    removed, added = [], []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(a=before, b=after).get_opcodes():
        if tag in ("delete", "replace"):
            removed.extend(before[i1:i2])
        if tag in ("insert", "replace"):
            added.extend(after[j1:j2])
    for line in removed:
        render_call = "render " in line and "server_toml" in line
        original_trap = line.strip() == "trap 'rm -f \"$tmp\"' EXIT"
        assert render_call or original_trap, line
    allowed = re.compile(r"binary|model|render_toml|argv\[0\]|step.2|^#|^\s*$", re.I)
    for line in added:
        assert allowed.search(line), line
