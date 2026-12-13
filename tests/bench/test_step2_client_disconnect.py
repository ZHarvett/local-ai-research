"""T-252 (E-078): a client disconnect at the cap is not an infrastructure error."""

from __future__ import annotations

import json
from types import SimpleNamespace

from smallbench.step2 import record, series

TASK = "nesquena__hermes-webui-1818"
TEXT = "upstream error: Cannot write to closing transport"


def _entry(request_id: str, kind: str, status: int, body) -> dict:
    return {
        "request_id": request_id,
        "kind": kind,
        "upstream_status": status,
        "response_body": body,
    }


# The final proxy-log line of each recorded pilot attempt (E-078 §2).
B0_A1 = _entry("de4a1680027946849aa1a8f60136e06e", "main", 502, TEXT)
B0_A2 = _entry("8684e0c7fd2049d8b74db135aa5b0ef1", "compaction", 502, TEXT)
E1_A1 = _entry("2ea68e449b5e49e084ac710407f5c3e0", "main", 502, TEXT)
E1_A2 = _entry("17ea86e14c6845c1ab88383d0fb35d79", "main", 502, TEXT)
E0_A1 = _entry("c599c1a792e448038b809fdba58376b1", "main", 200, [])
UPSTREAM_502 = _entry(
    "upstream-failure", "main", 502, "upstream error: Cannot connect to host 127.0.0.1:9931"
)


def _attempt(
    entry: dict,
    outcome: str = "unresolved",
    limit_hit: str | None = "time-cap",
    arm: str = "B",
    index: int = 0,
) -> dict:
    return {
        "task": TASK,
        "arm": arm,
        "index": index,
        "attempt": 1,
        "outcome": outcome,
        "limit_hit": limit_hit,
        "requests": record.build_requests([entry]),
    }


def test_client_disconnected_marker_classifies_as_client_closed():
    entry = {
        "request_id": "r1",
        "kind": "main",
        "upstream_status": 200,
        "client_disconnected": True,
    }
    (request,) = record.build_requests([entry])
    assert request["status_class"] == "client-closed"
    assert "client-closed" in record.STATUS_CLASSES


def test_old_text_classifies_as_client_closed_like_the_new_marker():
    for entry in (B0_A1, B0_A2, E1_A1, E1_A2):
        (request,) = record.build_requests([entry])
        assert request["status_class"] == "client-closed"


def test_the_recorded_pilot_attempts_are_not_infrastructure_attempts():
    for entry in (B0_A1, B0_A2, E1_A1, E1_A2):
        assert not series.is_infra_attempt(_attempt(entry))
    assert not series.is_infra_attempt(_attempt(E0_A1, limit_hit=None))


def test_a_genuine_upstream_502_is_still_an_infrastructure_attempt():
    rec = _attempt(UPSTREAM_502)
    assert rec["requests"][0]["status_class"] == "infrastructure"
    assert series.is_infra_attempt(rec)


def test_effective_attempt_is_the_first_non_infrastructure_attempt():
    first = _attempt(B0_A1)
    later = _attempt(B0_A2)
    assert series.effective_attempt([first, later]) is first
    infra = _attempt(UPSTREAM_502, outcome="infrastructure-error")
    assert series.effective_attempt([infra, first]) is first
    assert series.effective_attempt([infra, infra]) is None


def test_old_records_are_reclassified_from_their_proxy_log(tmp_path):
    name = f"{TASK}__B__0__a1"
    log = tmp_path / "data/bench/cache/runs/s2-milestone" / name / "proxy.jsonl"
    log.parent.mkdir(parents=True)
    log.write_text(json.dumps(B0_A1) + "\n" + json.dumps(UPSTREAM_502) + "\n", encoding="utf-8")
    rec = {
        "campaign": "s2-milestone",
        "task": TASK,
        "arm": "B",
        "index": 0,
        "attempt": 1,
        "outcome": "unresolved",
        "requests": [
            {
                "request_id": B0_A1["request_id"],
                "kind": "main",
                "status": 502,
                "status_class": "infrastructure",
            },
            {
                "request_id": UPSTREAM_502["request_id"],
                "kind": "main",
                "status": 502,
                "status_class": "infrastructure",
            },
        ],
    }
    series._reclassify_client_closed(rec, tmp_path)
    assert rec["requests"][0]["status_class"] == "client-closed"
    assert rec["requests"][1]["status_class"] == "infrastructure"
    assert (
        series.is_infra_attempt({"outcome": "unresolved", "requests": [rec["requests"][0]]})
        is False
    )
    assert (
        series.is_infra_attempt({"outcome": "unresolved", "requests": [rec["requests"][1]]}) is True
    )


def test_derive_settlement_on_the_recorded_pilot_state():
    block = {"task": TASK, "arm_order": [["B", 0], ["E", 0], ["E", 1], ["B", 1]]}
    units = {
        (TASK, "B", 0): [_attempt(B0_A1), _attempt(B0_A2)],
        (TASK, "E", 0): [_attempt(E0_A1, limit_hit=None)],
        (TASK, "E", 1): [_attempt(E1_A1), _attempt(E1_A2)],
    }
    settled, excluded, not_counted, next_unit = series.derive_settlement([block], units, None)
    assert settled == {(TASK, "B", 0), (TASK, "E", 0), (TASK, "E", 1)}
    assert excluded == set()
    assert not_counted == 2
    assert next_unit == (TASK, "B", 1)


def test_session_start_logs_each_changed_unit(monkeypatch, capsys):
    block = {"task": TASK, "arm_order": [["B", 0], ["E", 0], ["E", 1], ["B", 1]]}
    records = [
        _attempt(B0_A1, index=0),
        _attempt(B0_A2, index=0),
        _attempt(E0_A1, limit_hit=None, arm="E", index=0),
        _attempt(E1_A1, arm="E", index=1),
        _attempt(E1_A2, arm="E", index=1),
    ]
    monkeypatch.setattr(series, "_session_blocks", lambda *a, **k: [block])
    monkeypatch.setattr(series, "load_records", lambda *a, **k: records)
    monkeypatch.setattr(series, "scope_tierb_runs", lambda *a, **k: None)
    excluded = series._derive_session_excluded(
        "s2-measured",
        {"campaigns": ["s2-milestone"]},
        {},
        SimpleNamespace(data_root="."),
        [[TASK, "B", 0], [TASK, "E", 1]],
    )
    out = capsys.readouterr().out
    assert f"unit={TASK}/B/0 from=excluded to=settled decision=E-078" in out
    assert f"unit={TASK}/E/1 from=excluded to=settled decision=E-078" in out
    assert excluded == []
