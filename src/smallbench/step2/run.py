"""One Step 2 attempt (T-209 S4): arms B and E with effortctl in the request path.

Order: the shared pre-flight (E-019, E-022, leftover directory, GPU lock, GPU-busy flag, wait
for a Tier B container) -> uncounted-cap check -> image -> ledger start with the kind and the
cap + O reservation -> fresh llama-server through launch-server-step2.sh with the D14
watchdog -> /props 65,536 -> fresh effortctl proxy (mode, policy, flags from the arms file) and
its health -> the container bridge, which targets the proxy port -> the dsh agent -> caps ->
reasoning token counts via /tokenize -> stop the proxy, then the server -> ledger end ->
evaluation in a fresh container -> compress the proxy log -> one R22 record file per attempt.
"""

from __future__ import annotations

import contextlib
import hashlib
import subprocess
import threading
import tomllib
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from effortctl.policy import PolicyError, load_policy

from smallpc import requests
from smallpc.telemetry import Sampler

from .. import ledger
from ..admit.checks import ContainerRunner
from ..agents import dsh
from ..images import DockerError, ImageManager
from ..images.manager import StorageError
from ..run import unit
from ..run.eval import eval_patch
from ..run.harbor import HarborTrial
from . import budget as budget_mod
from . import configs, loader, record
from .cpu import CpuOutsideSampler
from .harness import render_dsh
from .preflight import PreflightError
from .preflight import preflight as default_preflight
from .proxy import Proxy, ProxyError
from .server import ServerError, Step2Server, sha256_file

REPO_ROOT = Path(__file__).resolve().parents[3]
PER_SLOT_CTX = 65536
PROXY_PORT_OFFSET = 1  # explicit: the proxy listens one port above the server's explicit port
GPU_BUSY = REPO_ROOT / "data" / "bench" / "cache" / "gpu-busy"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _ts(iso: str) -> datetime:
    return datetime.fromisoformat(iso)


class InfraError(unit.InfraError):
    """An R17 infrastructure error with a Step 2 kind (proxy, ledger, ...)."""


@dataclass
class Deps:
    root: Path = REPO_ROOT
    server: object = None
    proxy: object = None
    trial: object = None
    eval_runner: object = None
    mgr: object = None
    limits: dict = field(default_factory=dict)
    arms: dict = field(default_factory=dict)
    budget: dict = field(default_factory=dict)
    ledger_path: Path = REPO_ROOT / "data/bench/gpu-ledger-step2.jsonl"
    runs_dir: Path = REPO_ROOT / "data/bench/runs"
    transcripts_dir: Path = REPO_ROOT / "data/bench/transcripts"
    load_task: object = None
    preflight_fn: object = None
    sampler_factory: object = Sampler
    cpu_factory: object = CpuOutsideSampler
    link_query: object = None
    link_interval_s: float = 30.0
    request_poll_s: float = 5.0
    timer: object = threading.Timer
    mem_total: object = unit.gpu_mem_total_mib
    commit: object = unit.git_commit
    model_line: object = unit.executor_model
    sha256: object = sha256_file
    tokenize: object = None
    compress: object = None
    eval_fn: object = None
    now: object = _now

    def __post_init__(self):
        if self.server is None:
            self.server = Step2Server(self.root)
        if self.proxy is None:
            self.proxy = Proxy(self.root)
        if self.trial is None:
            self.trial = HarborTrial(self.root)
        if self.eval_runner is None:
            self.eval_runner = ContainerRunner()
        if self.mgr is None:
            self.mgr = ImageManager()
        if not self.limits:
            self.limits = configs.load_limits(self.root / "configs/bench/step2/limits.toml")
        if not self.arms:
            self.arms = configs.load_arms(self.root / "configs/bench/step2/arms.toml")
        if not self.budget:
            self.budget = budget_mod.load_budget(self.root / "configs/bench/step2/budget.toml")
        if self.load_task is None:
            self.load_task = lambda campaign, task_id: loader.load_campaign_task(
                campaign, task_id, self.root
            )
        if self.preflight_fn is None:
            self.preflight_fn = default_preflight
        if self.link_query is None:
            self.link_query = unit._nvidia_link_query
        if self.tokenize is None:
            self.tokenize = self.server.tokenize
        if self.compress is None:
            self.compress = compress_log
        if self.eval_fn is None:
            self.eval_fn = eval_patch


def compress_log(raw: Path, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(
        ["zstd", "--long=27", "-q", "-f", "-o", str(dest), str(raw)],
        capture_output=True,
        text=True,
        errors="replace",
    )
    if p.returncode != 0:
        raise RuntimeError(f"zstd: {p.stderr.strip()[-500:]}")


def run_unit(
    campaign: str,
    task_id: str,
    arm: str,
    index: int,
    *,
    cap_minutes: float | None = None,
    block_position: int | None = None,
    arms_path: Path | None = None,
    kind: str = "milestone",
    deps: Deps | None = None,
) -> int:
    """One attempt; exit 0 valid outcome, 4 infrastructure error, 3 ESCALATE, 2 usage/refusal."""
    deps = deps or Deps()
    if arms_path is not None:
        deps.arms = configs.load_arms(Path(arms_path))
    arms_cfg = deps.arms.get("arms", {})
    if arm not in arms_cfg:
        print(f"run-unit: arm {arm!r} is not in the arms file")
        return 2
    arm_cfg = arms_cfg[arm]
    limits = deps.limits
    cap = cap_minutes if cap_minutes is not None else float(limits["pilot_cap_minutes"])
    overhead = float(limits["overhead_minutes"])
    cap_s = int(cap * 60)
    max_requests = int(limits["max_requests"])
    reserve = cap + overhead

    if kind not in deps.budget["counted"]:
        used = ledger.total_seconds(deps.ledger_path, kind=kind)
        ok, reason = budget_mod.check_uncounted(kind, used, reserve, deps.budget)
        if not ok:
            print(f"ESCALATE {reason} (R25)")
            return 3

    try:
        task = deps.load_task(campaign, task_id)
    except (loader.TaskError, OSError, KeyError) as e:
        print(f"run-unit: {e}")
        return 2
    runs_dir = deps.runs_dir / campaign
    try:
        attempt = record.next_attempt(runs_dir, task_id, arm, index)
    except FileExistsError as e:
        print(str(e))
        return 2
    name = record.attempt_name(task_id, arm, index, attempt)
    attempt_dir = deps.root / "data/bench/cache/runs" / campaign / name
    try:
        with deps.preflight_fn(leftover=attempt_dir) as holder:
            attempt_dir.mkdir(parents=True, exist_ok=True)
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
                arm_cfg,
                kind,
                reserve,
                runs_dir,
                attempt_dir,
                deps,
                holder,
            )
    except PreflightError as e:
        print(f"REFUSE {e}")
        return 3 if getattr(e, "escalate", True) else 2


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
    arm_cfg,
    kind,
    reserve,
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
        "proxy_started": False,
        "ledger_ended": False,
        "watchdog": False,
        "sampler": None,
        "cpu": None,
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
        "image_id": task.image_id,
        "props": None,
        "props_raw": None,
        "escalate": False,
        "session_info": None,
        "proxy_port": None,
        "proxy_pid": None,
        "proxy_log": attempt_dir / "proxy.jsonl",
    }
    wd = None
    base_url = None

    def watchdog_fire():
        st["watchdog"] = True
        if st["run_dir"] is not None and not st["server_stopped"]:
            with contextlib.suppress(Exception):
                deps.server.stop(st["run_dir"])
            st["server_stopped"] = True
            st["server_stop"] = deps.now()

    def stop_proxy():
        if st["proxy_started"]:
            with contextlib.suppress(Exception):
                deps.proxy.stop()
            st["proxy_started"] = False

    def cleanup():
        nonlocal wd
        if wd is not None:
            wd.cancel()
        if st["monitor_stop"] is not None:
            st["monitor_stop"].set()
        if st["link_stop"] is not None:
            st["link_stop"].set()
        stop_proxy()
        if st["cpu"] is not None:
            with contextlib.suppress(Exception):
                st["cpu"].stop()
        if st["sampler"] is not None:
            with contextlib.suppress(Exception):
                st["sampler"].stop()
        with contextlib.suppress(Exception):
            deps.trial.finish()
        if st["server_started"] and not st["server_stopped"] and st["run_dir"] is not None:
            with contextlib.suppress(Exception):
                deps.server.stop(st["run_dir"])
            st["server_stopped"] = True
            st["server_stop"] = deps.now()
        if st["ledger_id"] is not None and not st["ledger_ended"]:
            seconds = None
            if st["server_start"] and st["server_stop"]:
                seconds = (_ts(st["server_stop"]) - _ts(st["server_start"])).total_seconds()
            ledger.end(st["ledger_id"], seconds, path=deps.ledger_path)
            st["ledger_ended"] = True

    link_samples: list[dict] = []
    try:
        try:
            info = deps.mgr.ensure(task.image, task.image_id)
            st["image_id"] = info.get("image_id", task.image_id)
        except StorageError as e:
            raise InfraError(
                "image-load", f"storage gate (E-022 rule 4): {e}", escalate=True
            ) from e
        except DockerError as e:
            raise InfraError("image-load", str(e)) from e

        st["ledger_id"] = ledger.start(
            f"run {campaign}/{name}", reserve, campaign, path=deps.ledger_path, kind=kind
        )
        st["server_start"] = deps.now()
        wd = deps.timer(reserve * 60, watchdog_fire)
        wd.start()
        try:
            launch = deps.server.launch(
                task_config_path(deps.root, arm_cfg),
                record.server_run_name(campaign, task_id, arm, index, attempt),
                (overhead - 2) * 60,
                holder,
            )
        except ServerError as e:
            raise InfraError("server-health", str(e)) from e
        st["run_dir"] = launch["run_dir"]
        st["server_started"] = True
        st["server_ready"] = deps.now()
        base_url = f"http://{launch['host']}:{launch['port']}"

        props = deps.server.props(base_url)
        st["props"] = props.as_dict()
        if props.n_ctx_slot != PER_SLOT_CTX:
            raise InfraError(
                "props-context", f"per-slot {props.n_ctx_slot} != {PER_SLOT_CTX}", escalate=True
            )
        with contextlib.suppress(Exception):
            st["props_raw"] = deps.server.props_raw(base_url)

        st["proxy_port"] = launch["port"] + PROXY_PORT_OFFSET
        policy = arm_cfg.get("policy") or None
        if policy:
            policy = policy if Path(policy).is_absolute() else str(deps.root / policy)
        try:
            proxy_info = deps.proxy.start(
                listen_port=st["proxy_port"],
                upstream=base_url,
                mode=arm_cfg["proxy_mode"],
                policy=Path(policy) if policy else None,
                log_path=st["proxy_log"],
                reattach_reasoning=bool(deps.arms.get("reattach_reasoning")),
                enforce_effort=bool(deps.arms.get("enforce_effort")),
                effort_level=str(deps.arms.get("effort_level") or "high"),
                effort_field=str(deps.arms.get("effort_field") or ""),
                strip_sampling=bool(deps.arms.get("strip_sampling")),
            )
        except (ProxyError, OSError) as e:
            raise InfraError("proxy", str(e)) from e
        st["proxy_started"] = True
        st["proxy_pid"] = proxy_info.get("pid")

        config_text = render_dsh(props, "127.0.0.1", st["proxy_port"], deps.root)
        st["sampler"] = deps.sampler_factory(
            out=attempt_dir / "telemetry.csv", pidfile=st["run_dir"] / "server.pid"
        )
        st["sampler"].start()
        st["cpu"] = deps.cpu_factory(lambda: [launch["pid"], st["proxy_pid"]])
        st["cpu"].start()
        st["link_stop"] = threading.Event()

        def link_loop():
            while not st["link_stop"].wait(deps.link_interval_s):
                s = unit.parse_link_sample(deps.link_query(), deps.now())
                if s:
                    link_samples.append(s)

        threading.Thread(target=link_loop, daemon=True).start()

        try:
            st["cid"] = deps.trial.start(
                image=info["name"],
                attempt_dir=attempt_dir,
                cap_s=cap_s,
                hub_env=task.hub_env,
                port=st["proxy_port"],
                job_name=name,
            )
        except DockerError as e:
            raise InfraError("container", str(e)) from e
        st["container_ready"] = deps.trial.container_started_at()

        st["monitor_stop"] = threading.Event()

        def request_monitor():
            while not st["monitor_stop"].wait(deps.request_poll_s):
                if getattr(deps.proxy, "alive", lambda: True)() is False:
                    st["limit_hit"] = None
                    deps.trial.stop_agent(st["cid"])
                    return
                try:
                    n = len(requests.parse_server_requests(deps.server.log(st["run_dir"])))
                except OSError:
                    continue
                if n >= max_requests:
                    st["limit_hit"] = "request-cap"
                    deps.trial.stop_agent(st["cid"])
                    return

        threading.Thread(target=request_monitor, daemon=True).start()
        result = deps.trial.run_dsh(st["cid"], cap_s, task.problem, config_text)
        st["result"] = result
        st["monitor_stop"].set()
        if not result.events.strip() and result.exit_code != 0:
            raise InfraError("harness-start", f"dsh exit {result.exit_code}, no events")
        if getattr(deps.proxy, "alive", lambda: True)() is False:
            raise InfraError("proxy", "the effortctl proxy died during the run")
        if not result.session_logs:
            raise InfraError("session-log", f"no dsh session log under {dsh.SESSION_DIR}")
        try:
            st["session_info"] = dsh.parse_session_logs(result.session_logs)
        except dsh.SessionLogError as e:
            raise InfraError("session-log", str(e)) from e
        elapsed = (_ts(result.agent_end) - _ts(result.agent_start)).total_seconds()
        if result.exit_code == 124 or (result.exit_code == 137 and elapsed >= cap_s - 1):
            st["limit_hit"] = "time-cap"

        # R22: reasoning token counts, after agent end and before the server stops
        entries = record.load_log(st["proxy_log"])
        reqs = record.build_requests(entries, _policy(deps, arm_cfg))
        reason_by_id = {
            e.get("request_id"): record.reasoning_text(e) for e in entries if isinstance(e, dict)
        }
        for req in reqs:
            text = reason_by_id.get(req["request_id"])
            if text:
                try:
                    req["reasoning_tokens"] = deps.tokenize(base_url, text)
                except Exception as e:  # /tokenize is an R22 field, not a run outcome
                    req["reasoning_tokens"] = None
                    req["reasoning_tokens_error"] = str(e)[:200]

        # the card's order: stop the proxy first, then the server
        stop_proxy()
        deps.server.stop(st["run_dir"])
        st["server_stopped"] = True
        st["server_stop"] = deps.now()
        wd.cancel()
        ledger.end(
            st["ledger_id"],
            (_ts(st["server_stop"]) - _ts(st["server_start"])).total_seconds(),
            path=deps.ledger_path,
        )
        st["ledger_ended"] = True
        st["sampler"].stop()
        st["cpu"].stop()
        st["link_stop"].set()

        if st["watchdog"]:
            raise InfraError("watchdog", f"server lifetime reached cap + O ({cap + overhead} min)")

        report = None
        if not result.patch.strip():
            report = {"skipped": "empty patch (R8: unresolved)"}
        else:
            try:
                report = deps.eval_fn(
                    deps.eval_runner,
                    info["name"],
                    task.hub_dir,
                    result.patch,
                    task.eval_timeout,
                )
            except DockerError as e:
                raise InfraError("container", f"evaluation container: {e}") from e
        st["evaluation_end"] = deps.now()
        outcome = "resolved" if report.get("resolved") else "unresolved"
        if st["limit_hit"]:
            outcome = "unresolved"

        events_info = dsh.parse_events(result.events)
        violations = unit.link_violations(link_samples)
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
            kind,
            st,
            result,
            events_info,
            reqs,
            link_samples,
            report,
            outcome,
            arm_cfg,
            deps,
        )
        _write_artifacts(rec, result, runs_dir, deps.transcripts_dir / campaign, name, deps)
        print(f"RECORD {name} outcome={outcome} limit={st['limit_hit']}")
        cleanup()
        return 0
    except InfraError as e:
        st["escalate"] = st["escalate"] or e.escalate
        cleanup()
        entries = record.load_log(st["proxy_log"])
        rec = _build_record(
            campaign,
            task_id,
            arm,
            index,
            attempt,
            block_position,
            cap,
            overhead,
            kind,
            st,
            st["result"],
            dsh.parse_events(st["result"].events) if st["result"] else None,
            record.build_requests(entries, _policy(deps, arm_cfg)),
            link_samples,
            None,
            "infrastructure-error",
            arm_cfg,
            deps,
            infra=e,
        )
        _write_artifacts(rec, st["result"], runs_dir, deps.transcripts_dir / campaign, name, deps)
        print(f"RECORD {name} outcome=infrastructure-error kind={e.kind} escalate={st['escalate']}")
        return 3 if st["escalate"] else 4
    except Exception:
        cleanup()
        raise


def task_config_path(root: Path, arm_cfg: dict) -> Path:
    path = Path(arm_cfg["server_config"])
    return path if path.is_absolute() else root / path


def _read_model_sha(root: Path, server_config: Path) -> str | None:
    try:
        server = tomllib.loads(server_config.read_text(encoding="utf-8"))
        model_path = server.get("model")
        model_cfg = tomllib.loads(
            (root / "configs/bench/step2/model.toml").read_text(encoding="utf-8")
        )
        for f in model_cfg.get("files", []):
            if model_path and model_path.endswith(f["path"]):
                return f.get("sha256")
    except (OSError, KeyError, tomllib.TOMLDecodeError):
        return None
    return None


def _server_binary(root: Path, server_config: Path) -> Path | None:
    try:
        server = tomllib.loads(server_config.read_text(encoding="utf-8"))
        binary = server.get("binary")
        return Path(binary) if binary else None
    except (OSError, tomllib.TOMLDecodeError):
        return None


def _policy(deps, arm_cfg):
    path = arm_cfg.get("policy")
    if not path:
        return None
    try:
        return load_policy(deps.root / path)
    except (OSError, PolicyError):
        return None


def _build_record(
    campaign,
    task_id,
    arm,
    index,
    attempt,
    block_position,
    cap,
    overhead,
    kind,
    st,
    result,
    events_info,
    reqs,
    link_samples,
    report,
    outcome,
    arm_cfg,
    deps,
    infra=None,
) -> dict:
    agent_seconds = None
    if result is not None:
        agent_seconds = (_ts(result.agent_end) - _ts(result.agent_start)).total_seconds()
    server_seconds = None
    if st["server_start"] and st["server_stop"]:
        server_seconds = (_ts(st["server_stop"]) - _ts(st["server_start"])).total_seconds()
    health_seconds = None
    if st["server_start"] and st["server_ready"]:
        health_seconds = (_ts(st["server_ready"]) - _ts(st["server_start"])).total_seconds()
    rows = st["sampler"].rows if st["sampler"] is not None else []
    cpu = (
        st["cpu"].summary() if st["cpu"] is not None else {"mean": None, "p95": None, "samples": 0}
    )
    patch = result.patch if result is not None else None
    max_ctx = events_info["max_context_tokens"] if events_info else None
    if not max_ctx and reqs:
        max_ctx = max(
            int(r.get("usage", {}).get("prompt_tokens") or 0)
            + int(r.get("usage", {}).get("prompt_tokens_details", {}).get("cached_tokens") or 0)
            for r in reqs
        )
    req_prompt_n = sum(int(r.get("prompt_n") or 0) for r in reqs)
    req_cache_n = sum(int(r.get("cache_n") or 0) for r in reqs)
    req_predicted_n = sum(int(r.get("predicted_n") or 0) for r in reqs)
    config_path = task_config_path(deps.root, arm_cfg)
    binary = _server_binary(deps.root, config_path)
    try:
        server_sha = deps.sha256(binary) if binary is not None and binary.exists() else None
    except OSError:
        server_sha = None
    chat_template = (st.get("props_raw") or {}).get("chat_template")
    chat_sha = (
        hashlib.sha256(chat_template.encode("utf-8")).hexdigest()
        if isinstance(chat_template, str)
        else None
    )
    server_cfg = {}
    with contextlib.suppress(OSError, tomllib.TOMLDecodeError):
        server_cfg = tomllib.loads(config_path.read_text(encoding="utf-8"))
    mtp = None
    if server_cfg.get("spec_type"):
        mtp = f"{server_cfg['spec_type']} depth {server_cfg.get('spec_draft_n_max')}"
    proxy_sha = None
    if st["proxy_log"].exists():
        proxy_sha = hashlib.sha256(st["proxy_log"].read_bytes()).hexdigest()
    compaction = st["session_info"] or {"compaction_events": 0, "compaction_completed": 0}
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
        "proxy_mode": arm_cfg["proxy_mode"],
        "policy": arm_cfg.get("policy") or None,
        "policy_sha256": _file_sha(deps, deps.root / arm_cfg["policy"])
        if arm_cfg.get("policy")
        else None,
        "arms": {
            "effort_level": deps.arms.get("effort_level"),
            "reattach_reasoning": bool(deps.arms.get("reattach_reasoning")),
            "enforce_effort": bool(deps.arms.get("enforce_effort")),
            "strip_sampling": bool(deps.arms.get("strip_sampling")),
            "effort_field": deps.arms.get("effort_field"),
            "budget_field": deps.arms.get("budget_field"),
        },
        "mtp": mtp,
        "model_sha256": _read_model_sha(deps.root, config_path),
        "server_sha256": server_sha,
        "chat_template_sha256": chat_sha,
        "server_health_seconds": health_seconds,
        "requests": reqs,
        "dsh_usages": events_info["usages"] if events_info else [],
        "request_totals": {
            "n": len(reqs),
            "by_kind": _count_by(reqs, "kind"),
            "by_status_class": _count_by(reqs, "status_class"),
            "prompt_n": req_prompt_n,
            "cache_n": req_cache_n,
            "predicted_n": req_predicted_n,
        },
        "max_context_tokens": max_ctx or None,
        "turn_end_reason": events_info["turn_end_reason"] if events_info else None,
        "compaction_events": int(compaction["compaction_events"]),
        "compaction_completed": int(compaction["compaction_completed"]),
        "props": st["props"],
        "telemetry": unit.telemetry_summary(rows, deps.mem_total() if rows else None),
        "cpu_outside_run": cpu,
        "link_samples": link_samples,
        "commit": deps.commit(deps.root),
        "executor_model": deps.model_line(deps.root),
        "patch_sha256": hashlib.sha256(patch.encode()).hexdigest() if patch is not None else None,
        "patch_bytes": len(patch.encode()) if patch is not None else None,
        "proxy_log_sha256": proxy_sha,
        "ledger_id": st["ledger_id"],
        "ledger_kind": kind,
        "server_seconds": server_seconds,
        "image_id": st["image_id"],
        "dsh_exit_code": result.exit_code if result is not None else None,
        "eval": report,
        "run_dir": str(st["run_dir"]) if st["run_dir"] else None,
        "recorded_utc": deps.now(),
    }


def _file_sha(deps, path: Path) -> str | None:
    try:
        return deps.sha256(path)
    except OSError:
        return None


def _count_by(reqs: list[dict], key: str) -> dict:
    out: dict[str, int] = {}
    for r in reqs:
        value = str(r.get(key))
        out[value] = out.get(value, 0) + 1
    return out


def _write_artifacts(rec, result, runs_dir, transcripts_dir, name, deps) -> None:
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
    raw = deps.root / "data/bench/cache/runs" / rec["campaign"] / name / "proxy.jsonl"
    if raw.exists():
        try:
            deps.compress(raw, transcripts_dir / f"{name}.proxy.jsonl.zst")
        except (RuntimeError, OSError) as e:
            rec["proxy_compress_error"] = str(e)
    record.write_record(runs_dir, rec)
