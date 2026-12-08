from __future__ import annotations

import asyncio
import json
from pathlib import Path

from effortctl.policy import load_policy
from support import stack

PASSTHROUGH_POLICY = Path(__file__).parent.parent / "policies" / "passthrough.toml"


def run(coro):
    return asyncio.run(coro)


def test_reattach_inserts_only_missing_reasoning(tmp_path):
    async def go():
        first = {"model": "m", "messages": [{"role": "user", "content": "hi"}]}
        second = {
            "model": "m",
            "messages": [
                {"role": "user", "content": "hi"},
                {"role": "assistant", "content": "answer"},
                {"role": "user", "content": "next"},
                {"role": "assistant", "content": "answer", "reasoning_content": "keep"},
            ],
        }
        async with stack(tmp_path, reattach_reasoning=True) as (client, proxy, _log):
            async with client.post(proxy.make_url("/v1/chat/completions"), json=first) as r:
                await r.read()
            async with client.post(proxy.make_url("/v1/chat/completions?echo=1"), json=second) as r:
                got = await r.json()
        messages = got["messages"]
        assert messages[1]["reasoning_content"] == "R1"
        assert messages[3]["reasoning_content"] == "keep"
        assert {k: v for k, v in messages[1].items() if k != "reasoning_content"} == (
            {"role": "assistant", "content": "answer"}
        )

    run(go())


def test_enforce_effort_on_main_and_compaction_only(tmp_path):
    async def go():
        base = {"model": "m", "messages": [{"role": "user", "content": "u"}]}
        async with stack(tmp_path, enforce_effort="high", effort_field="reasoning_effort") as (
            client,
            proxy,
            _log,
        ):
            async with client.post(proxy.make_url("/v1/chat/completions?echo=1"), json=base) as r:
                main = await r.json()
            async with client.post(
                proxy.make_url("/v1/chat/completions?echo=1"),
                json={**base, "purpose": "compaction"},
            ) as r:
                compaction = await r.json()
            async with client.post(
                proxy.make_url("/v1/chat/completions?echo=1"),
                json={**base, "purpose": "session-title"},
            ) as r:
                title = await r.json()
        assert main["reasoning_effort"] == "high"
        assert compaction["reasoning_effort"] == "high"
        assert "reasoning_effort" not in title

    run(go())


def test_strip_sampling_removes_only_sampling_fields(tmp_path):
    async def go():
        body = {
            "model": "m",
            "messages": [{"role": "user", "content": "u"}],
            "temperature": 1.0,
            "top_p": 0.95,
            "top_k": 20,
            "min_p": 0,
            "presence_penalty": 0.1,
            "frequency_penalty": 0.2,
            "repeat_penalty": 1.1,
            "max_tokens": 64,
        }
        async with (
            stack(tmp_path, strip_sampling=True) as (client, proxy, _log),
            client.post(proxy.make_url("/echo"), json=body) as r,
        ):
            got = json.loads(await r.read())
        assert got == {
            "model": "m",
            "messages": [{"role": "user", "content": "u"}],
            "max_tokens": 64,
        }

    run(go())


def test_passthrough_policy_changes_nothing(tmp_path):
    async def go():
        body = {"model": "m", "messages": [{"role": "user", "content": "u"}], "extra": 1}
        async with (
            stack(tmp_path, policy=load_policy(PASSTHROUGH_POLICY), mode="policy") as (
                client,
                proxy,
                _log,
            ),
            client.post(proxy.make_url("/v1/chat/completions?echo=1"), json=body) as r,
        ):
            got = await r.json()
        assert got == body

    run(go())
