"""T-234: the campaign is part of a Step 2 run's server log directory name."""

from __future__ import annotations

import importlib.util
import os
import subprocess

from conftest import FIXTURES, REPO
from smallbench.step2 import record

STEP2 = REPO / "scripts/launch-server-step2.sh"
HEALTH = REPO / "scripts/step2-health.py"
FAKE = FIXTURES / "fake_llama_server.py"


def test_two_campaigns_get_different_directories():
    a = record.server_run_name("s2-milestone", "task", "B", 1, 1)
    b = record.server_run_name("s2-devsmoke", "task", "B", 1, 1)
    assert a != b
    assert a == "step2-s2-milestone__task__B__1__a1"
    assert b == "step2-s2-devsmoke__task__B__1__a1"


def test_old_name_directory_is_still_found(tmp_path):
    old = tmp_path / "data/logs/step2-task__B__1__a1"
    old.mkdir(parents=True)
    assert record.find_server_run_dir(tmp_path, "s2-milestone", "task", "B", 1, 1) == old

    new = tmp_path / "data/logs/step2-s2-milestone__task__B__1__a1"
    new.mkdir()
    assert record.find_server_run_dir(tmp_path, "s2-milestone", "task", "B", 1, 1) == new


def load_health():
    spec = importlib.util.spec_from_file_location("step2_health_runlog", HEALTH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_health_finds_an_old_name_directory(tmp_path):
    health = load_health()
    old = tmp_path / "data/logs/step2-task__B__1__a1"
    old.mkdir(parents=True)
    current = {
        "campaign": "s2-milestone",
        "task": "task",
        "arm": "B",
        "index": 1,
        "attempt": 1,
    }
    assert health.resolve_run_dir(tmp_path, current) == old


def test_existing_directory_still_refuses_launch(tmp_path, free_port):
    machine = tmp_path / "machine.toml"
    machine.write_text(
        f'[paths]\nllama_server="{tmp_path}/unused"\nmodels_dir="{tmp_path}"\n'
        f'slot_save_dir="/dev/shm/local-ai-research-slots"\n'
        f"[server]\nport={free_port}\n"
    )
    cfg = tmp_path / "stock.toml"
    cfg.write_text(
        f'profile = "stock"\ncontext = 4096\nmetrics = true\n'
        f'binary = "{FAKE}"\nmodel = "{tmp_path}/model.gguf"\n'
    )
    logs = tmp_path / "logs"
    run_id = "step2-s2-milestone__task__B__1__a1"
    (logs / run_id).mkdir(parents=True)
    env = {
        **os.environ,
        "SMALLPC_LOG_ROOT": str(logs),
        "SMALLPC_GPU_LOCK_FILE": str(tmp_path / "locks/gpu.lock"),
    }
    env.pop("SMALLPC_GPU_LOCK_HELD", None)
    r = subprocess.run(
        [
            str(STEP2),
            "--machine",
            str(machine),
            "--model-config",
            str(FIXTURES / "model.toml"),
            "--run-id",
            run_id,
            "--health-timeout",
            "5",
            str(cfg),
        ],
        capture_output=True,
        text=True,
        timeout=60,
        env=env,
        check=False,
    )
    assert r.returncode != 0
    assert "run directory already exists" in r.stderr
