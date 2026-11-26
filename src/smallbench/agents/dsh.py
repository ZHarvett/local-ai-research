"""The dsh agent as T-106 proved it (docs/recon/runner-spike.md S4-S6, A27).

The pinned dsh runs headless inside the task container with the Node runtime and the dsh
install bind-mounted read-only at /opt/node-runtime and /opt/dsh. The container is a Harbor
nop trial of a generated probe task (prebuilt image, keep-alive verifier) with the spike's
no-network overlay: `--network none`, CAP_NET_ADMIN only to bring lo up, and the R11
environment allowlist. The endpoint is reached through the unix-socket bridge; the rendered
Step 0 dsh config carries the endpoint URL (not an environment variable). The agent text is
the problem statement only (R15 d). The transcript is dsh's --json event stream; the patch
is `git diff HEAD` in /testbed, left in the working tree for the fresh-container evaluation.

What an image must provide (spike S4): glibc compatible with the official Node 26 linux-x64
build, libatomic.so.1, bash and git for the task scripts, and a python3 for the in-container
netbridge listener. The SWE-rebench eval images ship all of these (conda at /opt/conda).
"""

from __future__ import annotations

import json
import subprocess

from smallpc.harness import DSH_ENV

NODE_BIN = "/opt/node-runtime/bin/node"
DSH_BIN = "/opt/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js"
WORKDIR = "/testbed"
BRIDGE_SOCK_DIR = "/tmp/local-ai-research-bridge"
# R11 allowlist, exactly the spike overlay (probe-nonet.yaml); the DSH_ values are the
# unchanged Step 0 dsh environment (smallpc.harness.DSH_ENV, D10).
ALLOWLIST_ENV = {
    "PATH": (
        "/opt/node-runtime/bin:/opt/conda/envs/testbed/bin:/opt/conda/bin:"
        "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
    ),
    "HOME": "/root",
    "LANG": "C.UTF-8",
    "DSH_HOME": "/opt/dsh-home",
    **DSH_ENV,
}


def overlay_yaml() -> str:
    """The spike's no-network compose overlay (network none, NET_ADMIN, R11 env allowlist)."""
    lines = [
        "services:",
        "  main:",
        "    network_mode: none",
        "    cap_add: [NET_ADMIN]",
        "    environment:",
    ]
    lines += [f"      {k}: {v}" for k, v in ALLOWLIST_ENV.items()]
    return "\n".join(lines) + "\n"


def probe_task_files(image: str, cap_s: int, hub_env: dict | None = None) -> dict[str, str]:
    """A Harbor probe task that holds the container open while the agent is driven externally.

    The keep-alive is the verifier's sleep (the spike mechanism); the verifier timeout is
    above the keep-alive and the memory at least the task's own (E-019 rule 6). The image is
    used prebuilt (Harbor [environment] docker_image), never rebuilt.
    """
    hub_env = hub_env or {}
    keep_alive = cap_s + 600
    env_lines = [f'docker_image = "{image}"']
    for key in ("cpus", "memory", "storage"):
        if key in hub_env:
            v = hub_env[key]
            env_lines.append(f"{key} = '{v}'" if isinstance(v, str) else f"{key} = {v}")
    task_toml = (
        '[task]\nname = "bench/probe"\n\n'
        f"[verifier]\ntimeout_sec = {keep_alive + 600}\n\n"
        "[agent]\ntimeout_sec = 60\n\n"
        "[environment]\n" + "\n".join(env_lines) + "\n"
    )
    test_sh = f"#!/bin/bash\nmkdir -p /logs/verifier\nsleep {keep_alive}\n"
    test_sh += "echo 1 > /logs/verifier/reward.txt\n"
    return {
        "task.toml": task_toml,
        "tests/test.sh": test_sh,
        "instruction.md": "Benchmark probe container; the agent is driven externally.\n",
    }


def dsh_command(cap_s: int) -> str:
    """The Step 0 headless invocation (A27) with the D14 agent-time cap, in /testbed.

    The agent is never told its cap as a number it can read (R18): the timeout is the
    enforcement, not part of the prompt.
    """
    return (
        f"timeout --signal=INT --kill-after=30 {cap_s} {NODE_BIN} {DSH_BIN} "
        '--profile headless --patch /tmp/dsh.cordis.patch.yml --json "$(cat /tmp/problem.txt)" '
        "> /tmp/events.jsonl 2> /tmp/debug.log"
    )


SESSION_DIR = f"{ALLOWLIST_ENV['DSH_HOME']}/sessions"
SESSION_SUFFIXES = (".jsonl.zstd", ".jsonl")


class SessionLogError(ValueError):
    """The copied dsh session log is missing, not zstd, or not JSONL (E-024 rule 1)."""


def is_session_log(name: str) -> bool:
    base = name.rsplit("/", 1)[-1]
    return base.startswith("session") and base.endswith(SESSION_SUFFIXES)


def decode_session_log(data: bytes) -> bytes:
    """E-024 rule 2: stdlib zstd when the interpreter has it, else the zstd CLI."""
    try:
        from compression import zstd
    except ImportError:
        p = subprocess.run(["zstd", "-dc"], input=data, capture_output=True)
        if p.returncode != 0:
            raise SessionLogError(
                f"zstd: {p.stderr.decode(errors='replace').strip()[-500:]}"
            ) from None
        return p.stdout
    try:
        return zstd.decompress(data)
    except zstd.ZstdError as e:
        raise SessionLogError(f"zstd: {e}") from e


def parse_session_logs(logs: dict[str, bytes]) -> dict:
    """Count dsh compaction events in the copied session logs (E-024 rules 2-3)."""
    counts = {"compaction_events": 0, "compaction_completed": 0}
    for name, data in logs.items():
        if not is_session_log(name):
            continue
        raw = decode_session_log(data) if name.endswith(".zstd") else data
        for line in raw.decode("utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise SessionLogError(f"{name}: not JSONL: {e}") from e
            if row.get("type") == "compaction/start":
                counts["compaction_events"] += 1
            elif row.get("type") == "compaction/summary":
                counts["compaction_completed"] += 1
    return counts


def parse_events(text: str) -> dict:
    """Main-loop step count, per-step usage and the largest context from the dsh event stream."""
    usages = []
    max_context = 0
    turn_end_reason = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except json.JSONDecodeError:
            continue
        if e.get("type") != "status":
            continue
        if e.get("phase") == "step_end" and isinstance(e.get("usage"), dict):
            usages.append(e["usage"])
            max_context = max(max_context, int(e["usage"].get("totalTokens") or 0))
        elif e.get("phase") == "turn_end":
            turn_end_reason = e.get("reason")
    return {
        "main_steps": len(usages),
        "usages": usages,
        "max_context_tokens": max_context,
        "turn_end_reason": turn_end_reason,
    }


def attach_usage(requests: list[dict], usages: list[dict]) -> list[dict]:
    """Match the k-th main-loop request (arrival order) to the k-th step_end usage.

    Auxiliary requests (a title request is the known one) carry no step usage. The main
    requests are the largest prompts, exactly smallpc.requests.classify's dsh rule.
    """
    reqs = [dict(r) for r in requests]
    main = sorted(
        (r for r in reqs if r.get("kind") == "main"),
        key=lambda r: r.get("order", 0),
    )
    for r in reqs:
        r["usage"] = None
    for r, u in zip(main, usages, strict=False):
        r["usage"] = u
    return reqs
