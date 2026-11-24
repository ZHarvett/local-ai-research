"""One attempt against an OpenAI-compatible endpoint (D20): `run unit --endpoint FILE`.

The T-108 container, agent, cap and evaluation machinery is reused unchanged; what is left
out is everything that belongs to a server smallbench starts: no llama-server, no GPU lock,
no ledger line, no /props, no telemetry or link sampling, and no server-log timings. The
harness context comes from the TOML's context_tokens and the token counts from the responses'
usage fields, recorded by the endpoint bridge. Never a milestone campaign run (D20).
"""

from __future__ import annotations

import contextlib
import threading
import tomllib
from datetime import datetime

from smallpc import harness, requests

from ..agents import dsh
from ..images import DockerError
from ..run import record, unit
from ..run.eval import eval_patch
from .bridge import EndpointBridge, usage_totals
from .config import EndpointConfig


def run_endpoint_unit(
    campaign: str,
    task_id: str,
    arm: str,
    index: int,
    endpoint: EndpointConfig,
    *,
    cap_minutes: float | None = None,
    block_position: int | None = None,
    deps: unit.Deps | None = None,
) -> int:
    """Exit 0 a valid outcome, 4 an infrastructure error, 2 a usage error (as T-108)."""
    if campaign == "milestone":
        raise ValueError("an endpoint run is never a milestone campaign run (D20)")
    deps = deps or unit.Deps()
    limits = deps.limits
    cap = (
        cap_minutes
        if cap_minutes is not None
        else (limits["smoke_cap_minutes"] if campaign == "smoke" else limits["pilot_cap_minutes"])
    )
    cap_s = int(cap * 60)
    max_requests = int(limits["max_requests"])
    task = unit.load_run_task(task_id, campaign, deps.root)
    runs_dir = deps.runs_dir / campaign
    try:
        attempt = record.next_attempt(runs_dir, task_id, arm, index)
    except FileExistsError as e:
        print(str(e))
        return 2
    name = record.attempt_name(task_id, arm, index, attempt)
    attempt_dir = deps.root / "data/bench/cache/runs" / campaign / name
    attempt_dir.mkdir(parents=True, exist_ok=True)
    machine = tomllib.loads((deps.root / "configs/machine.toml").read_text())["server"]
    port = int(machine["port"])

    bridge = EndpointBridge(endpoint.base_url, endpoint.api_key(), timeout_s=cap_s + 60)
    st = {
        "ledger_id": None,
        "run_dir": None,
        "sampler": None,
        "props": None,
        "server_start": None,
        "server_ready": None,
        "server_stop": None,
        "container_ready": None,
        "evaluation_end": None,
        "image_id": task["image_id"],
        "escalate": False,
        "limit_hit": None,
        "result": None,
    }
    monitor_stop: threading.Event | None = None

    def cleanup() -> None:
        if monitor_stop is not None:
            monitor_stop.set()
        with contextlib.suppress(Exception):
            deps.trial.finish()

    def bridge_requests(events_info: dict | None) -> list[dict]:
        reqs = requests.classify(
            list(bridge.requests), "dsh", None, (events_info or {}).get("main_steps") or None
        )
        for i, r in enumerate(reqs, 1):
            r["order"] = i
        return reqs

    def finish_record(outcome, report, infra=None) -> None:
        events_info = dsh.parse_events(st["result"].events) if st["result"] else None
        rec = unit._build_record(
            campaign,
            task_id,
            arm,
            index,
            attempt,
            block_position,
            cap,
            limits["overhead_minutes"],
            st,
            st["result"],
            events_info,
            bridge_requests(events_info),
            [],
            report,
            outcome,
            deps,
            infra=infra,
        )
        # D20: the responses' usage fields, not the dsh step_end usages T-108 sums
        rec["usage_totals"] = usage_totals(bridge.requests)
        rec["endpoint"] = {
            "base_url": endpoint.base_url,
            "model": endpoint.model,
            "api_key_env": endpoint.api_key_env,
            "context_tokens": endpoint.context_tokens,
        }
        unit._write_artifacts(rec, st["result"], runs_dir, deps.transcripts_dir / campaign, name)
        return rec

    try:
        try:
            info = deps.mgr.ensure(task["image"], task["image_id"])
            st["image_id"] = info.get("image_id", task["image_id"])
        except DockerError as e:
            raise unit.InfraError("image-load", str(e)) from e

        props = harness.ServerProps(
            endpoint.context_tokens, endpoint.context_tokens, 1, endpoint.model, None
        )
        config_text = harness.render_dsh(props, "127.0.0.1", port, deps.root)
        # no server startup phase: both fields mark the bridge being handed to the trial
        st["server_start"] = st["server_ready"] = unit._now()
        try:
            cid = deps.trial.start(
                image=info["name"],
                attempt_dir=attempt_dir,
                cap_s=cap_s,
                hub_env=task["hub_env"],
                port=port,
                job_name=name,
                bridge=bridge.serve,
            )
        except DockerError as e:
            raise unit.InfraError("container", str(e)) from e
        # docker's StartedAt carries nanoseconds; the other five fields are whole seconds
        # (unit._now). Keep one precision, or same-second ordering is ambiguous.
        started = datetime.fromisoformat(deps.trial.container_started_at())
        st["container_ready"] = started.isoformat(timespec="seconds")

        monitor_stop = threading.Event()

        def request_monitor() -> None:
            while not monitor_stop.wait(deps.request_poll_s):
                if len(bridge.requests) >= max_requests:
                    st["limit_hit"] = "request-cap"
                    deps.trial.stop_agent(cid)
                    return

        threading.Thread(target=request_monitor, daemon=True).start()
        result = deps.trial.run_dsh(cid, cap_s, task["problem"], config_text)
        st["result"] = result
        monitor_stop.set()
        if not result.events.strip() and result.exit_code != 0:
            raise unit.InfraError("harness-start", f"dsh exit {result.exit_code}, no events")
        elapsed = (unit._ts(result.agent_end) - unit._ts(result.agent_start)).total_seconds()
        if result.exit_code == 124 or (result.exit_code == 137 and elapsed >= cap_s - 1):
            st["limit_hit"] = "time-cap"

        deps.trial.finish()
        st["server_stop"] = unit._now()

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
                raise unit.InfraError("container", f"evaluation container: {e}") from e
        st["evaluation_end"] = unit._now()
        outcome = "resolved" if report.get("resolved") else "unresolved"
        if st["limit_hit"]:
            outcome = "unresolved"  # D14/R8
        finish_record(outcome, report)
        print(f"RECORD {name} outcome={outcome} limit={st['limit_hit']} endpoint run")
        cleanup()
        return 0
    except unit.InfraError as e:
        st["escalate"] = st["escalate"] or e.escalate
        cleanup()
        finish_record("infrastructure-error", None, infra=e)
        print(f"RECORD {name} outcome=infrastructure-error kind={e.kind} escalate={st['escalate']}")
        return 3 if st["escalate"] else 4
    except Exception:
        cleanup()
        raise
