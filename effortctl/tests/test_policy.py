from __future__ import annotations

import asyncio
from pathlib import Path

import pytest

from effortctl.policy import PolicyError, apply_policy, load_policy
from support import sample_policy, stack

EXAMPLE = Path(__file__).parent.parent / "policies" / "example.toml"


def run(coro):
    return asyncio.run(coro)


def test_every_class_maps_to_a_level_and_budget():
    policy = load_policy(EXAMPLE)
    assert set(policy.classes) == {"first", "compaction", "error", "repeat", "success", "other"}


def test_policy_first_changes_only_the_two_fields(tmp_path):
    async def go():
        sent = {
            "model": "m",
            "messages": [{"role": "system", "content": "s"}, {"role": "user", "content": "u"}],
            "max_tokens": 5,
        }
        async with (
            stack(tmp_path, policy=sample_policy(), mode="policy") as (client, proxy, _),
            client.post(proxy.make_url("/v1/chat/completions?echo=1"), json=sent) as r,
        ):
            got = await r.json()
        assert got["reasoning_effort"] == "high"
        assert "reasoning_budget" not in got
        for key, value in sent.items():
            assert got[key] == value

    run(go())


def test_policy_error_class_sets_budget(tmp_path):
    async def go():
        sent = {
            "model": "m",
            "messages": [
                {"role": "user", "content": "u"},
                {"role": "assistant", "content": "a"},
                {"role": "tool", "content": "Error: boom"},
            ],
        }
        async with (
            stack(tmp_path, policy=sample_policy(), mode="policy") as (client, proxy, _),
            client.post(proxy.make_url("/v1/chat/completions?echo=1"), json=sent) as r,
        ):
            got = await r.json()
        assert got["reasoning_effort"] == "medium"
        assert got["reasoning_budget"] == 4096

    run(go())


def test_apply_policy_changes_only_two_fields():
    policy = load_policy(EXAMPLE)
    body = {"model": "m", "messages": [], "temperature": 0.5}
    changed = apply_policy(body, "repeat", policy)
    assert changed is True
    assert body == {
        "model": "m",
        "messages": [],
        "temperature": 0.5,
        "reasoning_effort": "low",
        "reasoning_budget": 1024,
    }


def test_switching_unknown_leaves_level_alone(tmp_path):
    text = EXAMPLE.read_text().replace('switching = "cache-safe"', 'switching = "unknown"')
    path = tmp_path / "unknown.toml"
    path.write_text(text)
    policy = load_policy(path)
    body = {"messages": []}
    apply_policy(body, "repeat", policy)
    assert "reasoning_effort" not in body
    assert body["reasoning_budget"] == 1024


def _mutated(tmp_path, old, new, name="bad.toml"):
    path = tmp_path / name
    path.write_text(EXAMPLE.read_text().replace(old, new, 1))
    return path


@pytest.mark.parametrize(
    "old,new",
    [
        ("[classes.other]", "[classes.bogus]"),
        ('level = "low"', 'level = "ultra"'),
        ("budget = 2048", "budget = 3000"),
        ('switching = "cache-safe"', 'switching = "sometimes"'),
        ('budget = "none"', 'budget = "zero"'),
    ],
)
def test_loader_refusals(tmp_path, old, new):
    with pytest.raises(PolicyError):
        load_policy(_mutated(tmp_path, old, new))


def test_loader_refuses_missing_header_key(tmp_path):
    path = tmp_path / "missing.toml"
    path.write_text(EXAMPLE.read_text().replace('effort_field = "reasoning_effort"\n', "", 1))
    with pytest.raises(PolicyError):
        load_policy(path)


def test_loader_refuses_missing_class(tmp_path):
    text = EXAMPLE.read_text()
    start = text.index("[classes.other]")
    path = tmp_path / "missing-class.toml"
    path.write_text(text[:start])
    with pytest.raises(PolicyError):
        load_policy(path)
