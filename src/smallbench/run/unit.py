"""One attempt under R8, R11, D14 and R17 (T-108 S1): `smallbench run unit`.

Order: E-019 gates (idle link, frozen identity) -> E-022 storage gate -> GPU lock ->
image through the manager ->
ledger start (cap + O reservation, fsynced) -> fresh server through launch-server.sh with
the D14 watchdog armed -> /props per-slot 65,536 (else ESCALATE) -> the dsh agent behind the
T-106 bridge -> agent-time and request caps -> server stop -> ledger end -> fresh-container
evaluation -> record. The server is always stopped and the ledger end line always written,
also after a failure. Every attempt gets its own record file, never an existing one.
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import os
import subprocess
import threading
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from smallpc import harness, requests
from smallpc.telemetry import Sampler

from .. import ledger
from ..admit.checks import ContainerRunner, ensure_hub, verifier_timeout
from ..admit.job import latest_records, read_records
from ..agents import dsh
from ..images import DockerError, ImageManager
from ..images.manager import StorageError
from ..tasks.loader import load_tasks
from . import env, record
from .eval import eval_patch
from .harbor import HarborTrial

REPO_ROOT = Path(__file__).resolve().parents[3]
PER_SLOT_CTX = 65536  # D10: every benchmark conversation


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _ts(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


class InfraError(Exception):
    """An R17 infrastructure error (or the R11 props ESCALATE), with its kind."""

    def __init__(self, kind: str, detail: str = "", *, escalate: bool = False):
        super().__init__(f"{kind}: {detail}")
        self.kind = kind
        self.detail = detail
        self.escalate = escalate


class ServerError(Exception):
    pass


# --------------------------------------------------------------------------- real pieces


class Server:
    """llama-server only through scripts/launch-server.sh and stop-server.sh (CLAUDE.md)."""

    def __init__(self, root: Path = REPO_ROOT):
        self.root = root

    def launch(self, config: Path, run_id: str, health_timeout_s: int, holder: str) -> dict:
        p = subprocess.run(
            [
                "bash",
                str(self.root / "scripts/launch-server.sh"),
                "--run-id",
                run_id,
                "--health-timeout",
                str(int(health_timeout_s)),
                str(config),
            ],
            capture_output=True,
            text=True,
            cwd=self.root,
            env={**os.environ, "SMALLPC_GPU_LOCK_HELD": holder},
        )
        if p.returncode != 0:
            raise ServerError(p.stderr.strip()[-2000:] or p.stdout.strip()[-2000:])
        run_dir = next(
            line.removeprefix("run-dir: ").strip()
            for line in p.stdout.splitlines()
            if line.startswith("run-dir: ")
        )
        machine = tomllib.loads((self.root / "configs/machine.toml").read_text())["server"]
        return {
            "run_dir": Path(run_dir),
            "pid": int((Path(run_dir) / "server.pid").read_text().strip()),
            "host": machine["host"],
            "port": int(machine["port"]),
        }

    def props(self, base_url: str) -> harness.ServerProps:
        return harness.fetch_props(base_url)

    def stop(self, run_dir: Path) -> None:
        p = subprocess.run(
            ["bash", str(self.root / "scripts/stop-server.sh"), "--timeout", "60", str(run_dir)],
            capture_output=True,
            text=True,
        )
        if p.returncode != 0:
            raise ServerError(f"stop-server: {p.stderr.strip()[-500:]}")

    def log(self, run_dir: Path) -> str:
        return (run_dir / "server.log").read_text(errors="replace")


@contextlib.contextmanager
def gpu_lock(root: Path = REPO_ROOT):
    """The GPU lock for the whole attempt; mirrors launch-server.sh's held-lock contract."""
    lock_file = Path(os.environ.get("SMALLPC_GPU_LOCK_FILE", root / ".locks/gpu.lock"))
    lock_file.parent.mkdir(parents=True, exist_ok=True)
    held = os.environ.get("SMALLPC_GPU_LOCK_HELD")
    with lock_file.open("a") as f:
        if held:
            try:
                os.kill(int(held), 0)
            except OSError as e:
                raise RuntimeError(f"stale SMALLPC_GPU_LOCK_HELD={held}") from e
            try:
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                yield held  # really held on our behalf (with-gpu-lock.sh)
                return
            raise RuntimeError("SMALLPC_GPU_LOCK_HELD set but the GPU lock is not held")
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)  # BlockingIOError -> busy, exit 75
        yield str(os.getpid())


def gpu_mem_total_mib() -> float:
    p = subprocess.run(
        ["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"],
        capture_output=True,
        text=True,
        errors="replace",
    )
    return float(p.stdout.strip())


def git_commit(root: Path = REPO_ROOT) -> str:
    p = subprocess.run(
        ["git", "rev-parse", "HEAD"], capture_output=True, text=True, errors="replace", cwd=root
    )
    return p.stdout.strip()


def executor_model(root: Path = REPO_ROOT) -> str:
    return (root / "docs/recon/executor-model.txt").read_text(encoding="utf-8").strip()


def load_run_task(task_id: str, campaign: str, root: Path = REPO_ROOT) -> dict:
    """The spike task for smoke; otherwise an admitted task from the D12 pool."""
    spike_path = root / "data/bench/sources/spike-task.json"
    spike = json.loads(spike_path.read_text()) if spike_path.exists() else {}
    if spike.get("instance_id") == task_id:
        image, image_id = spike["docker_image"], spike["image_id"]
    else:
        rec = next((r for r in latest_records(read_records()) if r["task"] == task_id), None)
        if campaign != "smoke" and (rec is None or rec["verdict"] != "admitted"):
            raise ValueError(f"task {task_id} has no admitted record (R15/B2)")
        task = next(t for t in load_tasks() if t.id == task_id)
        image = task.image
        image_id = rec["image_id"] if rec else None
    hub_dir = ensure_hub(task_id, root / "data/bench/cache/hub")
    problem = json.loads((hub_dir / "tests/config.json").read_text())["problem_statement"]
    hub_env = tomllib.loads((hub_dir / "task.toml").read_text()).get("environment", {})
    return {
        "image": image,
        "image_id": image_id,
        "hub_dir": hub_dir,
        "problem": problem,
        "hub_env": hub_env,
        "eval_timeout": verifier_timeout(hub_dir),
    }


# --------------------------------------------------------------------------- pure helpers


def parse_link_sample(line: str, when: str) -> dict | None:
    """One R12 query line: '4, 8, 77.99 W, P1'."""
    parts = [p.strip() for p in line.split(",")]
    if len(parts) != 4:
        return None
    try:
        gen, width = int(parts[0]), int(parts[1])
    except ValueError:
        return None
    try:
        power = float(parts[2].split()[0])
    except (ValueError, IndexError):
        power = None
    pstate = parts[3]
    counted = (power is not None and power >= 50.0) or pstate in ("P0", "P1")
    return {
        "time": when,
        "raw": line.strip(),
        "gen": gen,
        "width": width,
        "power_w": power,
        "pstate": pstate,
        "counted": counted,
    }


def link_violations(samples: list[dict]) -> list[int]:
    """R12: a counted sample other than '4, 8', except one directly after an uncounted one."""
    out = []
    for i, s in enumerate(samples):
        if s["counted"] and (s["gen"], s["width"]) != (4, 8):
            if i > 0 and not samples[i - 1]["counted"]:
                continue  # the idle-to-load ramp
            out.append(i)
    return out


def telemetry_summary(rows: list[dict], total_mib: float | None) -> dict:
    def col(name):
        return [r[name] for r in rows if r.get(name) is not None]

    used, majflt, vmswap, pswpin = (
        col(c) for c in ("gpu_mem_used_mib", "majflt", "server_vmswap_kib", "pswpin")
    )
    peak = max(used) if used else None
    return {
        "samples": len(rows),
        "peak_vram_mib": peak,
        # memory.free is not a telemetry column; free = total - used at the 2 Hz samples
        "min_free_vram_mib": round(total_mib - peak, 1) if peak is not None and total_mib else None,
        "majflt_growth": majflt[-1] - majflt[0] if len(majflt) >= 2 else 0,
        "vmswap_growth_kib": vmswap[-1] - vmswap[0] if len(vmswap) >= 2 else 0,
        "pswpin_growth": pswpin[-1] - pswpin[0] if len(pswpin) >= 2 else 0,
    }


def usage_totals(usages: list[dict]) -> dict:
    return {
        "steps": len(usages),
        "input_tokens": sum(int(u.get("inputTokens") or 0) for u in usages),
        "output_tokens": sum(int(u.get("outputTokens") or 0) for u in usages),
        "cache_read_tokens": sum(int(u.get("cacheReadTokens") or 0) for u in usages),
    }


# --------------------------------------------------------------------------- the attempt


@dataclass
class Deps:
    root: Path = REPO_ROOT
    server: object = None
    trial: object = None
    eval_runner: object = None
    mgr: object = None
    limits: dict = field(default_factory=dict)
    ledger_path: Path = ledger.LEDGER_PATH
    runs_dir: Path = REPO_ROOT / "data/bench/runs"
    transcripts_dir: Path = REPO_ROOT / "data/bench/transcripts"
    attempts_dir: Path | None = None
    baseline: dict = field(default_factory=dict)
    sampler_factory: object = Sampler
    link_query: object = None
    link_interval_s: float = 30.0
    request_poll_s: float = 5.0
    idle_check: object = env.idle_link_check
    env_diffs: object = env.check_env
    storage_check: object = env.storage_gate
    lock: object = gpu_lock
    timer: object = threading.Timer
    mem_total: object = gpu_mem_total_mib
    commit: object = git_commit
    model_line: object = executor_model

    def __post_init__(self):
        if self.attempts_dir is None:
            self.attempts_dir = self.root / "data/bench/cache/runs"
        if self.server is None:
            self.server = Server(self.root)
        if self.trial is None:
            self.trial = HarborTrial(self.root)
        if self.eval_runner is None:
            self.eval_runner = ContainerRunner()
        if self.mgr is None:
            self.mgr = ImageManager()
        if not self.limits:
            self.limits = tomllib.loads((self.root / "configs/bench/limits.toml").read_text())
        if self.link_query is None:
            self.link_query = _nvidia_link_query


def _nvidia_link_query() -> str:
    p = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=pcie.link.gen.current,pcie.link.width.current,power.draw,pstate",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
        errors="replace",
    )
    return p.stdout.strip()


def run_unit(
    campaign: str,
    task_id: str,
    arm: str,
    index: int,
    *,
    cap_minutes: float | None = None,
    block_position: int | None = None,
    deps: Deps | None = None,
    server_config: Path | None = None,
) -> int:
    """One attempt; exit 0 valid outcome, 4 infrastructure error, 3 ESCALATE, 75 lock busy.

    server_config overrides the arm's config: the D20 endpoint TOML's [llama_server] table.
    """
    deps = deps or Deps()
    limits = deps.limits
    cap = (
        cap_minutes
        if cap_minutes is not None
        else (limits["smoke_cap_minutes"] if campaign == "smoke" else limits["pilot_cap_minutes"])
    )
    overhead = limits["overhead_minutes"]
    cap_s = int(cap * 60)
    max_requests = int(limits["max_requests"])

    ok, value = deps.idle_check()
    if not ok:
        print(f"ESCALATE idle link check read {value!r}, want '4, 8' (E-019 rule 3)")
        return 3
    diffs = deps.env_diffs(deps.baseline)
    if diffs:
        print(f"ESCALATE frozen identity differs (E-019 rule 4): {diffs}")
        return 3
    problems = deps.storage_check()
    if problems:
        print(f"ESCALATE storage gate (E-022 rule 5): {'; '.join(problems)}")
        return 3

    task = load_run_task(task_id, campaign, deps.root)
    arms = tomllib.loads((deps.root / "configs/bench/arms.toml").read_text())["arms"]
    server_config = server_config or deps.root / arms[arm]["server_config"]
    runs_dir = deps.runs_dir / campaign
    try:
        attempt = record.next_attempt(runs_dir, task_id, arm, index)
    except FileExistsError as e:
        print(str(e))
        return 2
    name = record.attempt_name(task_id, arm, index, attempt)
    attempt_dir = deps.attempts_dir / campaign / name
    attempt_dir.mkdir(parents=True, exist_ok=True)

    try:
        with deps.lock(deps.root) as holder:
            return _attempt(
                campaign,
                task_id,
                arm,
                index,
                attempt,
                name,
                cap,
                overhead,
                cap_s,
                max_requests,
                block_position,
                task,
                server_config,
                runs_dir,
                attempt_dir,
                deps,
                holder,
            )
    except BlockingIOError:
        print("the GPU lock is held by another job")
        return 75


def _attempt(
    campaign,
    task_id,
    arm,
    index,
    attempt,
    name,
    cap,
    overhead,
    cap_s,
    max_requests,
    block_position,
    task,
    server_config,
    runs_dir,
    attempt_dir,
    deps,
    holder,
) -> int:
    st = {
        "ledger_id": None,
        "run_dir": None,
        "server_started": False,
        "server_stopped": False,
        "ledger_ended": False,
        "watchdog": False,
        "sampler": None,
        "link_stop": None,
        "monitor_stop": None,
        "cid": None,
        "result": None,
        "limit_hit": None,
        "server_start": None,
        "server_ready": None,
        "container_ready": None,
        "evaluation_end": None,
        "server_stop": None,
        "image_id": task["image_id"],
        "props": None,
        "escalate": False,
        "session_info": None,
    }
    wd = None

    def watchdog_fire():
        st["watchdog"] = True
        if st["run_dir"] is not None and not st["server_stopped"]:
            with contextlib.suppress(Exception):
                deps.server.stop(st["run_dir"])
            st["server_stopped"] = True
            st["server_stop"] = _now()

    def cleanup():
        nonlocal wd
        if wd is not None:
            wd.cancel()
        if st["monitor_stop"] is not None:
            st["monitor_stop"].set()
        if st["link_stop"] is not None:
            st["link_stop"].set()
        if st["sampler"] is not None:
            with contextlib.suppress(Exception):
                st["sampler"].stop()
        with contextlib.suppress(Exception):
            deps.trial.finish()
        if st["server_started"] and not st["server_stopped"] and st["run_dir"] is not None:
            with contextlib.suppress(Exception):
                deps.server.stop(st["run_dir"])
            st["server_stopped"] = True
            st["server_stop"] = _now()
        if st["ledger_id"] is not None and not st["ledger_ended"]:
            seconds = None
            if st["server_start"] and st["server_stop"]:
                seconds = (_ts(st["server_stop"]) - _ts(st["server_start"])).total_seconds()
            ledger.end(st["ledger_id"], seconds, path=deps.ledger_path)
            st["ledger_ended"] = True

    link_samples: list[dict] = []
    try:
        try:
            info = deps.mgr.ensure(task["image"], task["image_id"])
            st["image_id"] = info.get("image_id", task["image_id"])
        except StorageError as e:
            # E-022 rule 4: a gate failure escalates, it is not a retryable image error.
            raise InfraError(
                "image-load", f"storage gate (E-022 rule 4): {e}", escalate=True
            ) from e
        except DockerError as e:
            raise InfraError("image-load", str(e)) from e

        # R16: the start line is written and flushed before the server starts
        st["ledger_id"] = ledger.start(
            f"run {campaign}/{name}", cap + overhead, campaign, path=deps.ledger_path
        )
        st["server_start"] = _now()
        wd = deps.timer((cap + overhead) * 60, watchdog_fire)
        wd.start()
        try:
            launch = deps.server.launch(
                server_config,
                f"bench-{name}",
                (overhead - 2) * 60,
                holder,
            )
        except ServerError as e:
            raise InfraError("server-health", str(e)) from e
        st["run_dir"] = launch["run_dir"]
        st["server_started"] = True
        st["server_ready"] = _now()
        base_url = f"http://{launch['host']}:{launch['port']}"

        props = deps.server.props(base_url)
        st["props"] = props.as_dict()
        if props.n_ctx_slot != PER_SLOT_CTX:
            raise InfraError(
                "props-context", f"per-slot {props.n_ctx_slot} != {PER_SLOT_CTX}", escalate=True
            )
        config_text = harness.render_dsh(props, launch["host"], launch["port"], deps.root)

        st["sampler"] = deps.sampler_factory(
            out=attempt_dir / "telemetry.csv", pidfile=st["run_dir"] / "server.pid"
        )
        st["sampler"].start()
        st["link_stop"] = threading.Event()

        def link_loop():
            while not st["link_stop"].wait(deps.link_interval_s):
                s = parse_link_sample(deps.link_query(), _now())
                if s:
                    link_samples.append(s)

        threading.Thread(target=link_loop, daemon=True).start()

        try:
            st["cid"] = deps.trial.start(
                image=info["name"],
                attempt_dir=attempt_dir,
                cap_s=cap_s,
                hub_env=task["hub_env"],
                port=launch["port"],
                job_name=name,
            )
        except DockerError as e:
            raise InfraError("container", str(e)) from e
        st["container_ready"] = deps.trial.container_started_at()

        st["monitor_stop"] = threading.Event()

        def request_monitor():
            while not st["monitor_stop"].wait(deps.request_poll_s):
                try:
                    n = len(requests.parse_server_requests(deps.server.log(st["run_dir"])))
                except OSError:
                    continue
                if n >= max_requests:
                    st["limit_hit"] = "request-cap"
                    deps.trial.stop_agent(st["cid"])
                    return

        threading.Thread(target=request_monitor, daemon=True).start()
        result = deps.trial.run_dsh(st["cid"], cap_s, task["problem"], config_text)
        st["result"] = result
        st["monitor_stop"].set()
        if not result.events.strip() and result.exit_code != 0:
            raise InfraError("harness-start", f"dsh exit {result.exit_code}, no events")
        if not result.session_logs:
            raise InfraError("session-log", f"no dsh session log under {dsh.SESSION_DIR}")
        try:
            st["session_info"] = dsh.parse_session_logs(result.session_logs)
        except dsh.SessionLogError as e:
            raise InfraError("session-log", str(e)) from e
        elapsed = (_ts(result.agent_end) - _ts(result.agent_start)).total_seconds()
        if result.exit_code == 124 or (result.exit_code == 137 and elapsed >= cap_s - 1):
            st["limit_hit"] = "time-cap"

        # the card's order: stop the server, then evaluate in a fresh container
        deps.trial.finish()
        st["cid"] = None
        deps.server.stop(st["run_dir"])
        st["server_stopped"] = True
        st["server_stop"] = _now()
        wd.cancel()
        ledger.end(
            st["ledger_id"],
            (_ts(st["server_stop"]) - _ts(st["server_start"])).total_seconds(),
            path=deps.ledger_path,
        )
        st["ledger_ended"] = True
        st["sampler"].stop()
        st["link_stop"].set()

        if st["watchdog"]:
            raise InfraError("watchdog", f"server lifetime reached cap + O ({cap + overhead} min)")

        report = None
        if not result.patch.strip():
            report = {"skipped": "empty patch (R8: unresolved)"}
        else:
            try:
                report = eval_patch(
                    deps.eval_runner,
                    info["name"],
                    task["hub_dir"],
                    result.patch,
                    task["eval_timeout"],
                )
            except DockerError as e:
                raise InfraError("container", f"evaluation container: {e}") from e
        st["evaluation_end"] = _now()
        outcome = "resolved" if report.get("resolved") else "unresolved"
        if st["limit_hit"]:
            outcome = "unresolved"  # D14: a run that hits either limit is unresolved (R8)

        events_info = dsh.parse_events(result.events)
        reqs = requests.parse_server_requests(deps.server.log(st["run_dir"]))
        reqs = requests.classify(reqs, "dsh", None, events_info["main_steps"] or None)
        for i, r in enumerate(reqs, 1):
            r["order"] = i
        reqs = dsh.attach_usage(reqs, events_info["usages"])
        violations = link_violations(link_samples)
        if violations:
            st["escalate"] = True
            bad = [link_samples[i]["raw"] for i in violations]
            raise InfraError("link", f"counted link samples not '4, 8': {bad}", escalate=True)
        rec = _build_record(
            campaign,
            task_id,
            arm,
            index,
            attempt,
            block_position,
            cap,
            overhead,
            st,
            result,
            events_info,
            reqs,
            link_samples,
            report,
            outcome,
            deps,
            session_info=st["session_info"],
        )
        _write_artifacts(rec, result, runs_dir, deps.transcripts_dir / campaign, name)
        print(f"RECORD {name} outcome={outcome} limit={st['limit_hit']}")
        cleanup()
        return 0
    except InfraError as e:
        st["escalate"] = st["escalate"] or e.escalate
        cleanup()
        rec = _build_record(
            campaign,
            task_id,
            arm,
            index,
            attempt,
            block_position,
            cap,
            overhead,
            st,
            st["result"],
            dsh.parse_events(st["result"].events) if st["result"] else None,
            [],
            link_samples,
            None,
            "infrastructure-error",
            deps,
            infra=e,
        )
        _write_artifacts(rec, st["result"], runs_dir, deps.transcripts_dir / campaign, name)
        print(f"RECORD {name} outcome=infrastructure-error kind={e.kind} escalate={st['escalate']}")
        return 3 if st["escalate"] else 4
    except Exception:
        cleanup()
        raise


def _build_record(
    campaign,
    task_id,
    arm,
    index,
    attempt,
    block_position,
    cap,
    overhead,
    st,
    result,
    events_info,
    reqs,
    link_samples,
    report,
    outcome,
    deps,
    infra=None,
    session_info=None,
) -> dict:
    agent_seconds = None
    if result is not None:
        agent_seconds = (_ts(result.agent_end) - _ts(result.agent_start)).total_seconds()
    server_seconds = None
    if st["server_start"] and st["server_stop"]:
        server_seconds = (_ts(st["server_stop"]) - _ts(st["server_start"])).total_seconds()
    rows = st["sampler"].rows if st["sampler"] is not None else []
    patch = result.patch if result is not None else None
    max_ctx = events_info["max_context_tokens"] if events_info else None
    if not max_ctx and reqs:
        max_ctx = max((r.get("prompt_total") or 0) for r in reqs)
    if session_info is None:
        session_info = {"compaction_events": 0, "compaction_completed": 0}
        if result is not None and getattr(result, "session_logs", None):
            with contextlib.suppress(dsh.SessionLogError):
                session_info = dsh.parse_session_logs(result.session_logs)
    prompt_ms = [r["prompt_ms"] for r in reqs if r.get("prompt_ms") is not None]
    return {
        "schema": record.SCHEMA,
        "campaign": campaign,
        "task": task_id,
        "arm": arm,
        "index": index,
        "attempt": attempt,
        "block_position": block_position,
        "cap_minutes": cap,
        "overhead_minutes": overhead,
        "timestamps": {
            "server_start": st["server_start"],
            "server_ready": st["server_ready"],
            "container_ready": st["container_ready"],
            "agent_start": result.agent_start if result else None,
            "agent_end": result.agent_end if result else None,
            "evaluation_end": st["evaluation_end"],
        },
        "agent_seconds": agent_seconds,
        "outcome": outcome,
        "infra_kind": infra.kind if infra else None,
        "infra_detail": infra.detail if infra else None,
        "escalate": bool(st["escalate"]),
        "limit_hit": st["limit_hit"],
        "requests": reqs,
        "request_totals": requests.totals(reqs) if reqs else {},
        "usage_totals": usage_totals(events_info["usages"]) if events_info else None,
        "max_context_tokens": max_ctx or None,
        "turn_end_reason": events_info["turn_end_reason"] if events_info else None,
        "compaction_events": int(session_info["compaction_events"]),
        "compaction_completed": int(session_info["compaction_completed"]),
        "max_prompt_eval_ms": max(prompt_ms) if prompt_ms else None,
        "props": st["props"],
        "telemetry": telemetry_summary(rows, deps.mem_total() if rows else None),
        "link_samples": link_samples,
        "commit": deps.commit(deps.root),
        "executor_model": deps.model_line(deps.root),
        "patch_sha256": hashlib.sha256(patch.encode()).hexdigest() if patch is not None else None,
        "patch_bytes": len(patch.encode()) if patch is not None else None,
        "ledger_id": st["ledger_id"],
        "server_seconds": server_seconds,
        "image_id": st["image_id"],
        "dsh_exit_code": result.exit_code if result is not None else None,
        "eval": report,
        "run_dir": str(st["run_dir"]) if st["run_dir"] else None,
        "recorded_utc": _now(),
    }


def _write_artifacts(rec, result, runs_dir, transcripts_dir, name) -> None:
    if result is not None:
        transcripts_dir.mkdir(parents=True, exist_ok=True)
        (transcripts_dir / f"{name}.events.jsonl").write_text(result.events, encoding="utf-8")
        (transcripts_dir / f"{name}.patch").write_text(result.patch, encoding="utf-8")
        (transcripts_dir / f"{name}.debug.log").write_text(result.debug, encoding="utf-8")
        rec["transcript"] = str(transcripts_dir / f"{name}.events.jsonl")
        if getattr(result, "session_logs", None):
            sdir = transcripts_dir / f"{name}.sessions"
            sdir.mkdir(parents=True, exist_ok=True)
            for rel, data in result.session_logs.items():
                (sdir / rel.replace("/", "__")).write_bytes(data)
            rec["session_logs"] = str(sdir)
    record.write_record(runs_dir, rec)
