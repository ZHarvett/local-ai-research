"""E-054: the turn_end reason shapes and the single reader."""

from __future__ import annotations

import json

import pytest

from smallbench.agents.dsh import parse_events
from smallbench.step2.record import TOKEN_LIMIT_KIND, reason_kind


def test_the_s2_recon_event_and_record_shape():
    # data/bench/runs/s2-recon/pandas-dev__pandas-64104__B__0__a1.json
    event = {
        "type": "status",
        "phase": "turn_end",
        "turn": 1,
        "reason": {"kind": "completed"},
    }
    assert reason_kind(event["reason"]) == "completed"
    assert parse_events(json.dumps(event))["turn_end_reason"] == {"kind": "completed"}


def test_a_dict_with_the_token_limit_kind():
    assert TOKEN_LIMIT_KIND == "max-tokens"
    assert reason_kind({"kind": TOKEN_LIMIT_KIND}) == "max-tokens"


def test_a_string():
    assert reason_kind("max-tokens") == "max-tokens"


def test_none():
    assert reason_kind(None) is None


@pytest.mark.parametrize("value", [{"kind": 1}, {"reason": "max-tokens"}, ["max-tokens"], 1])
def test_a_malformed_value_raises(value):
    with pytest.raises(TypeError):
        reason_kind(value)
