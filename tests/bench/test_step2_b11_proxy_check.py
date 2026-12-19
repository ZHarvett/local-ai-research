"""T-254 E-086: tools/step2_b11_proxy_check.py on small fixture proxy logs."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "step2_b11_proxy_check", REPO / "tools" / "step2_b11_proxy_check.py"
)
assert SPEC and SPEC.loader
tool = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(tool)

SYSTEM = "You are a coding agent."
COMPACTION = "You are now acting as a compaction engine for this AI coding assistant."
CAMPAIGN = "s2-milestone"


def main_body(effort: str | None = "high", **extra) -> dict:
    body = {
        "max_completion_tokens": 1024,
        "messages": [
            {"role": "developer", "content": SYSTEM},
            {"role": "user", "content": "fix the bug"},
        ],
    }
    if effort is not None:
        body["reasoning_effort"] = effort
    body.update(extra)
    return body


def compaction_body(effort: str | None = "high", **extra) -> dict:
    body = {
        "max_completion_tokens": 1024,
        "messages": [
            {"role": "developer", "content": SYSTEM},
            {"role": "user", "content": compaction_text()},
        ],
    }
    if effort is not None:
        body["reasoning_effort"] = effort
    body.update(extra)
    return body


def compaction_text() -> str:
    return COMPACTION + " Summarize."


def entry(request_id: str, body: dict, status: int = 200, body_out=None, **extra) -> dict:
    out = {
        "request_id": request_id,
        "path": "/v1/chat/completions",
        "kind": None,
        "turn_class": None,
        "upstream_status": status,
        "client_disconnected": False,
        "request_body": body,
        "response_body": body_out if body_out is not None else {"choices": []},
    }
    out.update(extra)
    return out


def make_root(tmp_path: Path) -> Path:
    root = tmp_path / "repo"
    (root / "configs/bench/step2").mkdir(parents=True)
    (root / "effortctl/policies").mkdir(parents=True)
    shutil.copy(REPO / "configs/bench/step2/arms.toml", root / "configs/bench/step2/arms.toml")
    for name in ("passthrough.toml", "v2.toml"):
        shutil.copy(REPO / "effortctl/policies" / name, root / "effortctl/policies" / name)
    return root


def add_attempt(
    root: Path,
    *,
    task: str = "task-a",
    arm: str = "B",
    index: int = 0,
    attempt: int = 1,
    entries: list[dict],
    record_requests: list[dict],
) -> str:
    name = f"{task}__{arm}__{index}__a{attempt}"
    log_dir = root / "data/bench/cache/runs" / CAMPAIGN / name
    log_dir.mkdir(parents=True)
    log_path = log_dir / "proxy.jsonl"
    log_path.write_text("".join(json.dumps(e) + "\n" for e in entries), encoding="utf-8")
    sha = hashlib.sha256(log_path.read_bytes()).hexdigest()
    record = {
        "schema": 2,
        "campaign": CAMPAIGN,
        "task": task,
        "arm": arm,
        "index": index,
        "attempt": attempt,
        "requests": record_requests,
        "proxy_log_sha256": sha,
    }
    runs_dir = root / "data/bench/runs" / CAMPAIGN
    runs_dir.mkdir(parents=True, exist_ok=True)
    (runs_dir / f"{name}.json").write_text(json.dumps(record), encoding="utf-8")
    return name


def test_passing_case_including_client_disconnected_difference(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    entries = [
        entry("r1", main_body()),
        entry("r2", compaction_body()),
        entry("r3", main_body(), client_disconnected=True),
    ]
    requests = [
        {"request_id": "r1", "kind": "main", "status_class": "ok"},
        {"request_id": "r2", "kind": "compaction", "status_class": "ok"},
    ]
    add_attempt(root, entries=entries, record_requests=requests)
    result = tool.check(root)
    assert result["passed"] is True
    assert result["summary"]["arm_b_main_compaction_requests"] == 3
    assert result["summary"]["configuration_errors"] == 0
    assert result["summary"]["count_differences_allowed"] == 1
    assert result["summary"]["count_differences_unexplained"] == 0
    assert result["allowed_differences"][0]["request_id"] == "r3"
    assert result["summary"]["sha256_mismatches"] == 0


def test_missing_effort_in_arm_b_fails(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    add_attempt(
        root,
        entries=[entry("r1", main_body(effort=None))],
        record_requests=[{"request_id": "r1", "kind": "main", "status_class": "ok"}],
    )
    result = tool.check(root)
    assert result["passed"] is False
    assert [f["check"] for f in result["failures"]] == ["arm_b_effort"]
    assert result["failures"][0]["effort"] is None


def test_budget_field_in_arm_b_fails(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    body = main_body(reasoning_budget_tokens=1024)
    add_attempt(
        root,
        entries=[entry("r1", body)],
        record_requests=[{"request_id": "r1", "kind": "main", "status_class": "ok"}],
    )
    result = tool.check(root)
    assert result["passed"] is False
    assert [f["check"] for f in result["failures"]] == ["arm_b_budget"]
    assert result["failures"][0]["budget_fields"] == ["reasoning_budget_tokens"]


def test_configuration_error_in_either_arm_fails(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    error = {"error": {"message": "reasoning_effort medium is not supported by the template"}}
    add_attempt(
        root,
        arm="E",
        entries=[entry("r1", main_body(), status=400, body_out=error)],
        record_requests=[
            {"request_id": "r1", "kind": "main", "status_class": "configuration_error"}
        ],
    )
    result = tool.check(root)
    assert result["passed"] is False
    assert [f["check"] for f in result["failures"]] == ["configuration_error"]
    assert result["summary"]["configuration_errors"] == 1
    assert result["summary"]["configuration_errors_by_arm"]["E"] == 1


def test_proxy_log_sha256_mismatch_fails(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    name = add_attempt(
        root,
        entries=[entry("r1", main_body())],
        record_requests=[{"request_id": "r1", "kind": "main", "status_class": "ok"}],
    )
    record_path = root / "data/bench/runs" / CAMPAIGN / f"{name}.json"
    record = json.loads(record_path.read_text(encoding="utf-8"))
    record["proxy_log_sha256"] = "0" * 64
    record_path.write_text(json.dumps(record), encoding="utf-8")
    result = tool.check(root)
    assert result["passed"] is False
    assert [f["check"] for f in result["failures"]] == ["proxy_log_sha256"]
    assert result["summary"]["sha256_mismatches"] == 1


def test_unexplained_count_difference_fails(tmp_path: Path) -> None:
    root = make_root(tmp_path)
    entries = [entry("r1", main_body()), entry("r2", main_body())]
    requests = [{"request_id": "r1", "kind": "main", "status_class": "ok"}]
    add_attempt(root, entries=entries, record_requests=requests)
    result = tool.check(root)
    assert result["passed"] is False
    assert [f["check"] for f in result["failures"]] == ["count_difference"]
    assert result["failures"][0]["arm"] == "B"
    assert result["failures"][0]["log_count"] == 2
    assert result["failures"][0]["record_count"] == 1
    assert result["summary"]["count_differences_unexplained"] == 1
