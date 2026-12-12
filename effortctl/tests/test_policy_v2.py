from __future__ import annotations

from pathlib import Path

from effortctl.policy import apply_policy, load_policy

V2 = Path(__file__).parent.parent / "policies" / "v2.toml"


def test_v2_maps_every_class_as_documented():
    policy = load_policy(V2)
    assert policy.classes == {
        "first": ("high", 1024),
        "compaction": ("high", 2048),
        "error": ("high", 2048),
        "repeat": ("high", "none"),
        "success": ("high", 2048),
        "other": ("high", 2048),
    }
    assert policy.switching == "cache-unsafe"
    assert policy.effort_field == "reasoning_effort"
    assert policy.budget_field == "reasoning_budget_tokens"
    assert policy.levels == ("low", "high", "xhigh")


def test_v2_sets_only_the_budget_under_cache_unsafe_switching():
    policy = load_policy(V2)
    body = {"messages": [], "reasoning_effort": "high"}
    assert apply_policy(body, "other", policy) is True
    assert body == {
        "messages": [],
        "reasoning_effort": "high",
        "reasoning_budget_tokens": 2048,
    }
    unchanged = {"messages": []}
    assert apply_policy(unchanged, "repeat", policy) is False
    assert unchanged == {"messages": []}
