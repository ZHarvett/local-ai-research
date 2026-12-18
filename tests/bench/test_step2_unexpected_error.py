"""T-255 S2: an unexpected unit-attempt exception ends the session as ESCALATE."""

from __future__ import annotations

import contextlib
import json
import shutil
from datetime import UTC, datetime
from pathlib import Path

from smallbench.run.harbor import AgentResult
from smallbench.step2 import loader, series, sessions
from smallbench.step2 import run as step2_run
from smallpc.harness import ServerProps

REPO = Path(__file__).resolve().parents[2]
NOW = datetime(2026, 12, 9, 10, 0, 0, tzinfo=UTC)


class Clock:
    def __init__(self):
        self.t = NOW

    def __call__(self) -> datetime:
        return self.t


class FakeWatchdog:
    def __init__(self, ctx=None, cap=None):
        self.trigger = None

    def start(self) -> None:
        pass

    def stop(self) -> None:
        pass


class FakeLinkSampler:
    def __init__(self, path: Path):
        self.path = path

    def start(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        lines = ["2026-12-09T10:00:00Z\t4, 8, 77.99 W, P1"] * 20
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    def stop(self) -> None:
        pass


class FakeServer:
    def launch(self, config, run_id, health_timeout, holder):
        run_dir = Path(config).parent
        return {"run_dir": run_dir, "pid": 111, "host": "127.0.0.1", "port": 8080}

    def props(self, base_url):
        return ServerProps(65536, 1, 1, "qwen4", "/m")

    def props_raw(self, base_url):
        return {}

    def stop(self, run_dir):
        pass

    def log(self, run_dir):
        return ""

    def tokenize(self, base_url, text):
        return len(text.split())


class FakeProxy:
    def start(self, **kwargs):
        return {"pid": 222, "port": kwargs["listen_port"]}

    def alive(self):
        return True

    def stop(self):
        pass


class FakeTrial:
    def __init__(self, clock: Clock):
        self.clock = clock

    def start(self, image, attempt_dir, cap_s, hub_env, port, job_name):
        return "cid"

    def container_started_at(self):
        return self.clock()

    def run_dsh(self, cid, cap_s, problem, config):
        return AgentResult(
            exit_code=0,
            events=json.dumps(
                {"type": "status", "phase": "turn_end", "reason": {"kind": "completed"}}
            )
            + "\n",
            debug="",
            patch="diff --git a/x b/x\n+1\n",
            agent_start=self.clock(),
            agent_end=self.clock(),
            session_logs={"session.jsonl": b""},
        )

    def finish(self):
        pass

    def stop_agent(self, cid):
        pass


class FakeMgr:
    def ensure(self, image, image_id):
        return {"name": "img", "image_id": image_id or "sha256:made"}


class FakeSampler:
    def __init__(self, out, pidfile):
        self.rows = []

    def start(self):
        pass

    def stop(self):
        pass


class FakeCpu:
    def __init__(self, pids):
        pass

    def start(self):
        pass

    def stop(self):
        pass

    def summary(self):
        return {"mean": 0.0, "p95": 0.0, "samples": 0}


class FakeTimer:
    def __init__(self, delay, fn):
        pass

    def start(self):
        pass

    def cancel(self):
        pass


def make_repo(tmp_path: Path) -> Path:
    for rel in (
        "configs/bench/step2/series.toml",
        "configs/bench/step2/limits.toml",
        "configs/bench/step2/budget.toml",
        "configs/bench/step2/arms.toml",
        "configs/bench/step2/server/qwen4-64k.toml",
        "configs/bench/step2/model.toml",
        "configs/harness.toml",
    ):
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(REPO / rel, target)
    (tmp_path / "docs/recon").mkdir(parents=True, exist_ok=True)
    (tmp_path / "docs/recon/executor-model.txt").write_text("test-model\n", encoding="utf-8")
    sets = tmp_path / "data/bench/sets"
    sets.mkdir(parents=True)
    tasks = [{"id": "dev-0", "repository": "x/y", "image_id": "sha256:src"}]
    (sets / "dev.json").write_text(
        json.dumps({"tasks": tasks, "sha256": "test"}) + "\n", encoding="utf-8"
    )
    (tmp_path / "data/bench/runs").mkdir(parents=True)
    (tmp_path / "data/bench/cache").mkdir(parents=True)
    return tmp_path


def make_run_deps(repo: Path, now):
    task = loader.Step2Task("dev-0", "img", "sha256:src", repo / "hub", "fix it", {}, 60)

    @contextlib.contextmanager
    def preflight_fn(leftover=None):
        yield "holder"

    def explode(*args):
        raise ValueError("evaluation exploded: bad byte 0xe0")

    return step2_run.Deps(
        root=repo,
        server=FakeServer(),
        proxy=FakeProxy(),
        trial=FakeTrial(now),
        mgr=FakeMgr(),
        ledger_path=repo / "data/bench/gpu-ledger-step2.jsonl",
        runs_dir=repo / "data/bench/runs",
        transcripts_dir=repo / "data/bench/transcripts",
        load_task=lambda campaign, task_id: task,
        preflight_fn=preflight_fn,
        sampler_factory=FakeSampler,
        cpu_factory=FakeCpu,
        timer=FakeTimer,
        link_interval_s=9999,
        request_poll_s=9999,
        mem_total=lambda: 16000.0,
        commit=lambda root: "deadbeef",
        model_line=lambda root: "test-model",
        sha256=lambda path: "b" * 64,
        tokenize=lambda base, text: len(text.split()),
        compress=lambda raw, dest: None,
        eval_fn=explode,
        now=now,
    )


def test_unexpected_evaluation_error_escalates_and_leaves_attempt(tmp_path: Path, capsys):
    repo = make_repo(tmp_path)
    clock = Clock()

    def execute(campaign, task, arm, index, cap, position, kind):
        deps = make_run_deps(repo, lambda: clock().isoformat(timespec="seconds"))
        return step2_run.run_unit(
            campaign,
            task,
            arm,
            index,
            cap_minutes=cap,
            block_position=position,
            kind=kind,
            deps=deps,
        )

    sampler = FakeLinkSampler(repo / "data/bench/cache/step2-series/s2-devsmoke/link.csv")
    deps = series.Deps(
        data_root=repo,
        code_root=repo,
        clock=clock,
        sleep=lambda _seconds: None,
        executor=execute,
        process_problems=lambda: [],
        preflight=lambda: None,
        identity=lambda full: (True, "match", {}),
        git=lambda args: "",
        link_sampler=sampler,
        sunshine=lambda: {"running": False, "udp": False, "on_gpu": False},
        watchdog_factory=lambda ctx, cap: FakeWatchdog(),
        heartbeat_interval_s=9999,
    )
    rc = series.run_session("s2-devsmoke", deps)
    assert rc == 3
    status = sessions.read_status(repo, "s2-devsmoke")
    assert status["status"] == "ESCALATE"
    assert status["reason"] == "unexpected-error"
    line = series.status_line("s2-devsmoke", code_root=repo, data_root=repo)
    assert line.endswith("reason=unexpected-error")
    captured = capsys.readouterr()
    log = captured.out + captured.err
    assert "ValueError" in log
    assert "evaluation exploded: bad byte 0xe0" in log
    assert "Traceback (most recent call last)" in log
    summary = sessions.newest_summary(repo, "s2-devsmoke").read_text(encoding="utf-8")
    assert "ValueError" in summary
    assert "evaluation exploded: bad byte 0xe0" in summary
    assert "reason=unexpected-error" in summary
    assert not list((repo / "data/bench/runs/s2-devsmoke").glob("dev-0__*.json"))
    attempt_dir = repo / "data/bench/cache/runs/s2-devsmoke/dev-0__B__0__a1"
    assert attempt_dir.is_dir()
