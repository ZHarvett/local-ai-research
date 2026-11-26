"""T-108 S3: the dsh agent — command, overlay allowlist, probe task, events and usage."""

from __future__ import annotations

import json
import os
import subprocess

import pytest
import yaml

from smallbench.agents import dsh
from smallpc.harness import DSH_ENV


def zstd_compress(data: bytes) -> bytes:
    """Stdlib zstd on 3.14+, else the zstd CLI, mirroring dsh.decode_session_log."""
    try:
        from compression import zstd
    except ImportError:
        return subprocess.run(["zstd", "-c"], input=data, capture_output=True, check=True).stdout
    return zstd.compress(data)


def mk_events(steps=3, total=1000):
    lines = [{"type": "session", "sessionId": "s", "cwd": "/testbed"}]
    for i in range(1, steps + 1):
        lines.append({"type": "status", "phase": "step_start", "turn": 1, "step": i})
        lines.append(
            {
                "type": "status",
                "phase": "step_end",
                "turn": 1,
                "step": i,
                "usage": {
                    "inputTokens": 10 * i,
                    "outputTokens": i,
                    "totalTokens": total + i,
                    "cacheReadTokens": 10 * i - 5,
                },
            }
        )
    lines.append({"type": "status", "phase": "turn_end", "turn": 1, "reason": "max-tokens"})
    lines.append({"type": "final", "text": "done"})
    return "\n".join(json.dumps(e) for e in lines) + "\n"


def test_command_is_the_step0_invocation_with_the_cap():
    cmd = dsh.dsh_command(1200)
    assert cmd.startswith("timeout --signal=INT --kill-after=30 1200 ")
    assert dsh.NODE_BIN in cmd and dsh.DSH_BIN in cmd
    assert "--profile headless --patch /tmp/dsh.cordis.patch.yml" in cmd
    assert '--json "$(cat /tmp/problem.txt)"' in cmd
    assert "> /tmp/events.jsonl 2> /tmp/debug.log" in cmd
    # the cap is the timeout, never a number in the prompt (R18)
    assert cmd.count("1200") == 1


def test_overlay_is_the_r11_allowlist_and_nothing_else():
    overlay = yaml.safe_load(dsh.overlay_yaml())
    main = overlay["services"]["main"]
    assert main["network_mode"] == "none"
    assert main["cap_add"] == ["NET_ADMIN"]  # only to bring lo up
    env = main["environment"]
    assert set(env) == {"PATH", "HOME", "LANG", "DSH_HOME", *DSH_ENV}
    assert env["PATH"].startswith("/opt/node-runtime/bin:")
    assert env["HOME"] == "/root"  # a directory inside the container
    for k in DSH_ENV:
        assert env[k] == DSH_ENV[k]  # the unchanged Step 0 dsh environment (D10)
    # the allowlist is fixed values, never the host environment: every host-only variable
    # is absent, and the shared names carry the container's values, not the host's
    assert env == dsh.ALLOWLIST_ENV
    assert set(os.environ) - set(env)  # the host has variables the container never sees
    assert env["HOME"] != os.environ.get("HOME")


def test_probe_task_uses_the_prebuilt_image_and_e019_timeouts():
    files = dsh.probe_task_files("img:latest", 1200, {"cpus": 1, "memory": "8G", "storage": "16G"})
    assert set(files) == {"task.toml", "tests/test.sh", "instruction.md"}
    assert "environment/Dockerfile" not in files  # prebuilt, never rebuilt
    assert 'docker_image = "img:latest"' in files["task.toml"]
    assert "memory = '8G'" in files["task.toml"] and "cpus = 1" in files["task.toml"]
    keep_alive = 1200 + 600
    assert f"sleep {keep_alive}" in files["tests/test.sh"]
    # E-019 rule 6: verifier timeout above the keep-alive
    assert f"timeout_sec = {keep_alive + 600}" in files["task.toml"]


def mk_session_log(*types):
    rows = [{"type": "session", "version": 4, "seq": 0}]
    rows += [{"type": t, "seq": i, "time": 0, "data": {}} for i, t in enumerate(types, 1)]
    return zstd_compress("".join(json.dumps(r) + "\n" for r in rows).encode())


def test_parse_session_logs_decodes_a_zstd_fixture_and_counts_compaction():
    data = mk_session_log("turn/start", "compaction/start", "compaction/summary", "compaction/end")
    info = dsh.parse_session_logs({"--testbed--/s1/session.v3.jsonl.zstd": data})
    assert info == {"compaction_events": 1, "compaction_completed": 1}
    # concatenated frames, as the backend writes them
    data = mk_session_log("compaction/start") + mk_session_log("compaction/start")
    assert dsh.parse_session_logs({"a/s/session.v0.jsonl.zstd": data})["compaction_events"] == 2
    assert dsh.parse_session_logs({}) == {"compaction_events": 0, "compaction_completed": 0}
    raw = {"a/s/session.jsonl": b'{"type": "compaction/start"}\n'}
    assert dsh.parse_session_logs(raw)["compaction_events"] == 1


def test_parse_session_logs_rejects_a_non_zstd_or_non_jsonl_log():
    with pytest.raises(dsh.SessionLogError):
        dsh.parse_session_logs({"a/s/session.v3.jsonl.zstd": b"not zstd"})
    bad = zstd_compress(b"{not json\n")
    with pytest.raises(dsh.SessionLogError, match="not JSONL"):
        dsh.parse_session_logs({"a/s/session.v3.jsonl.zstd": bad})


def test_parse_events_counts_steps_usage_and_context():
    info = dsh.parse_events(mk_events(steps=3, total=62000))
    assert info["main_steps"] == 3
    assert len(info["usages"]) == 3
    assert info["max_context_tokens"] == 62003
    assert info["turn_end_reason"] == "max-tokens"
    assert dsh.parse_events("")["main_steps"] == 0
    assert dsh.parse_events("not json\n")["usages"] == []


def test_attach_usage_matches_main_requests_in_order():
    reqs = [
        {"order": 1, "kind": "auxiliary", "prompt_total": 5},
        {"order": 2, "kind": "main", "prompt_total": 900},
        {"order": 3, "kind": "main", "prompt_total": 800},
    ]
    usages = [{"totalTokens": 1}, {"totalTokens": 2}]
    out = dsh.attach_usage(reqs, usages)
    assert out[0]["usage"] is None  # auxiliary carries no step usage
    assert out[1]["usage"] == {"totalTokens": 1}
    assert out[2]["usage"] == {"totalTokens": 2}
    assert reqs[1].get("usage") is None  # input not mutated
