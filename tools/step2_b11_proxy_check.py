"""Read-only B11 check from the kept proxy logs (T-254, E-086).

For every attempt record in s2-milestone and s2-tierb (both arms, not-counted attempts
included) this reads the kept proxy log and checks:

- arm B: every main and compaction request body as sent carries reasoning_effort "high"
  (arms.toml effort_level) and no reasoning-budget field;
- both arms: no main or compaction request met a configuration error (R27);
- per attempt: the proxy log's main and compaction counts match the record's, with a
  difference allowed only for entries marked client_disconnected;
- the sha256 of each proxy log is recorded.

The request classifier and the R27 status definition are imported from the run-record
code, not re-implemented. Writes data/bench/analysis/s2-b11-proxy.json and
docs/bench/step2/b11-proxy-check.md. No GPU, no writes outside those two files.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import tomllib
from datetime import UTC, datetime
from pathlib import Path

from effortctl.policy import load_policy

from smallbench.step2 import series as series_mod
from smallbench.step2.record import classify_entry, classify_upstream, request_body

REPO_ROOT = Path(__file__).resolve().parents[1]
CAMPAIGNS = ("s2-milestone", "s2-tierb")
KINDS = ("main", "compaction")
# T-215/recon.md: the server reads reasoning_budget_tokens with thinking_budget_tokens as
# its fallback, so both count as a reasoning-budget field in arm B.
BUDGET_ALIASES = ("thinking_budget_tokens",)
# check_b11 (src/smallbench/step2/criteria.py) counts a configuration error as:
#     if q.get("status_class") == "configuration_error":
#         config_errors += 1
# build_requests sets status_class with is_client_closed() and classify_upstream(), both
# applied here to the proxy-log entry.
DEFAULT_OUT_JSON = "data/bench/analysis/s2-b11-proxy.json"
DEFAULT_OUT_MD = "docs/bench/step2/b11-proxy-check.md"


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _load_entries(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _load_policies(root: Path, arms: dict) -> dict[str, object]:
    policies: dict[str, object] = {}
    for arm in ("B", "E"):
        rel = ((arms.get("arms") or {}).get(arm) or {}).get("policy")
        policies[arm] = load_policy(root / rel) if rel else None
    return policies


def _count_difference(
    name: str, record: dict, maincomp: list[tuple[dict, str]]
) -> tuple[list[dict], list[dict]]:
    """Allowed client_disconnected differences and unexplained differences for one attempt."""
    allowed: list[dict] = []
    unexplained: list[dict] = []
    requests = record.get("requests") or []
    for kind in KINDS:
        log_entries = [e for e, k in maincomp if k == kind]
        record_ids = {q.get("request_id") for q in requests if q.get("kind") == kind}
        log_ids = {e.get("request_id") for e in log_entries}
        extra = [e for e in log_entries if e.get("request_id") not in record_ids]
        ok_extra = [e for e in extra if e.get("client_disconnected") is True]
        bad_extra = [e for e in extra if e.get("client_disconnected") is not True]
        missing = record_ids - log_ids
        delta = len(log_entries) - len(record_ids)
        for e in ok_extra:
            allowed.append(
                {
                    "attempt": name,
                    "arm": record.get("arm"),
                    "request_id": e.get("request_id"),
                    "kind": kind,
                    "upstream_status": e.get("upstream_status"),
                }
            )
        if delta != len(ok_extra) or bad_extra or missing:
            unexplained.append(
                {
                    "attempt": name,
                    "arm": record.get("arm"),
                    "kind": kind,
                    "record_count": len(record_ids),
                    "log_count": len(log_entries),
                    "allowed_client_disconnected": len(ok_extra),
                    "unallowed_extra_ids": sorted(e.get("request_id") for e in bad_extra),
                    "record_ids_missing_from_log": sorted(missing),
                }
            )
    return allowed, unexplained


def check(root: Path, data_root: Path | None = None) -> dict:
    root = Path(root)
    data_root = Path(data_root) if data_root is not None else root
    arms = tomllib.loads((root / "configs/bench/step2/arms.toml").read_text(encoding="utf-8"))
    effort_level = str(arms.get("effort_level") or "high")
    effort_field = str(arms.get("effort_field") or "reasoning_effort")
    budget_fields: list[str] = []
    for field in (arms.get("budget_field"), *BUDGET_ALIASES):
        if field and str(field) not in budget_fields:
            budget_fields.append(str(field))
    policies = _load_policies(root, arms)

    attempts: list[dict] = []
    failures: list[dict] = []
    all_allowed: list[dict] = []
    all_client_disconnected: list[dict] = []
    all_config_errors: list[dict] = []
    all_unexplained: list[dict] = []
    sha_mismatches: list[dict] = []
    proxy_hashes: dict[str, str] = {}
    arm_b_requests = 0
    by_campaign: dict[str, int] = {}
    by_arm: dict[str, int] = {}

    for campaign in CAMPAIGNS:
        for path in series_mod.attempt_files(data_root, campaign):
            record = json.loads(path.read_text(encoding="utf-8"))
            task, arm = record["task"], record["arm"]
            index, attempt = record["index"], record["attempt"]
            name = f"{task}__{arm}__{index}__a{attempt}"
            by_campaign[campaign] = by_campaign.get(campaign, 0) + 1
            by_arm[arm] = by_arm.get(arm, 0) + 1
            log_path = data_root / "data/bench/cache/runs" / campaign / name / "proxy.jsonl"
            log_rel = (
                str(log_path.relative_to(data_root))
                if log_path.is_relative_to(data_root)
                else str(log_path)
            )
            attempt_result = {
                "attempt": name,
                "campaign": campaign,
                "task": task,
                "arm": arm,
                "index": index,
                "attempt_no": attempt,
                "proxy_log": log_rel,
                "proxy_log_sha256": None,
                "record_proxy_log_sha256": record.get("proxy_log_sha256"),
                "sha256_matches": None,
                "record_counts": {"main": 0, "compaction": 0},
                "log_counts": {"main": 0, "compaction": 0},
                "arm_b_requests": 0,
                "arm_b_failures": [],
                "configuration_errors": [],
                "client_disconnected": [],
                "allowed_differences": [],
                "unexplained_differences": [],
            }
            if not log_path.exists():
                failure = {"check": "proxy_log_missing", "attempt": name, "path": log_rel}
                failures.append(failure)
                attempt_result["arm_b_failures"].append(failure)
                attempts.append(attempt_result)
                continue

            digest = _sha256(log_path)
            proxy_hashes[log_rel] = digest
            attempt_result["proxy_log_sha256"] = digest
            attempt_result["sha256_matches"] = digest == record.get("proxy_log_sha256")
            if not attempt_result["sha256_matches"]:
                mismatch = {
                    "attempt": name,
                    "proxy_log_sha256": digest,
                    "record_proxy_log_sha256": record.get("proxy_log_sha256"),
                }
                sha_mismatches.append(mismatch)
                failures.append({"check": "proxy_log_sha256", **mismatch})

            policy = policies.get(arm)
            maincomp: list[tuple[dict, str]] = []
            for entry in _load_entries(log_path):
                if not isinstance(entry, dict) or not entry.get("request_id"):
                    continue
                kind, _turn = classify_entry(entry, policy)
                if kind in KINDS:
                    maincomp.append((entry, kind))

            for kind in KINDS:
                attempt_result["log_counts"][kind] = sum(1 for _, k in maincomp if k == kind)
                attempt_result["record_counts"][kind] = sum(
                    1 for q in record.get("requests") or [] if q.get("kind") == kind
                )

            record_ids = {q.get("request_id") for q in record.get("requests") or []}
            for entry, kind in maincomp:
                if entry.get("client_disconnected") is True:
                    item = {
                        "attempt": name,
                        "arm": arm,
                        "request_id": entry.get("request_id"),
                        "kind": kind,
                        "in_record": entry.get("request_id") in record_ids,
                        "upstream_status": entry.get("upstream_status"),
                    }
                    attempt_result["client_disconnected"].append(item)
                    all_client_disconnected.append(item)

                if arm == "B":
                    arm_b_requests += 1
                    attempt_result["arm_b_requests"] += 1
                    body = request_body(entry)
                    if not isinstance(body, dict):
                        failure = {
                            "check": "arm_b_effort",
                            "attempt": name,
                            "request_id": entry.get("request_id"),
                            "detail": "request body missing or not an object",
                        }
                        attempt_result["arm_b_failures"].append(failure)
                        failures.append(failure)
                    else:
                        got = body.get(effort_field)
                        if got != effort_level:
                            failure = {
                                "check": "arm_b_effort",
                                "attempt": name,
                                "request_id": entry.get("request_id"),
                                "effort": got,
                                "expected": effort_level,
                            }
                            attempt_result["arm_b_failures"].append(failure)
                            failures.append(failure)
                        present = [f for f in budget_fields if f in body]
                        if present:
                            failure = {
                                "check": "arm_b_budget",
                                "attempt": name,
                                "request_id": entry.get("request_id"),
                                "budget_fields": present,
                            }
                            attempt_result["arm_b_failures"].append(failure)
                            failures.append(failure)

                status_class = (
                    "client-closed"
                    if series_mod.is_client_closed(entry)
                    else classify_upstream(
                        entry.get("upstream_status"), entry.get("response_body"), kind
                    )
                )
                if status_class == "configuration_error":
                    failure = {
                        "check": "configuration_error",
                        "attempt": name,
                        "arm": arm,
                        "request_id": entry.get("request_id"),
                        "kind": kind,
                        "upstream_status": entry.get("upstream_status"),
                    }
                    attempt_result["configuration_errors"].append(failure)
                    all_config_errors.append(failure)
                    failures.append(failure)

            allowed, unexplained = _count_difference(name, record, maincomp)
            attempt_result["allowed_differences"] = allowed
            attempt_result["unexplained_differences"] = unexplained
            all_allowed.extend(allowed)
            for item in unexplained:
                all_unexplained.append(item)
                failures.append({"check": "count_difference", **item})
            attempts.append(attempt_result)

    total_config_errors = len(all_config_errors)
    summary = {
        "attempts": len(attempts),
        "attempts_by_campaign": by_campaign,
        "attempts_by_arm": by_arm,
        "arm_b_main_compaction_requests": arm_b_requests,
        "arm_b_failures": sum(len(a["arm_b_failures"]) for a in attempts if a["arm"] == "B"),
        "configuration_errors": total_config_errors,
        "configuration_errors_by_arm": {
            arm: sum(1 for e in all_config_errors if e.get("arm") == arm) for arm in ("B", "E")
        },
        "count_differences_allowed": len(all_allowed),
        "count_differences_unexplained": len(all_unexplained),
        "client_disconnected_entries": len(all_client_disconnected),
        "sha256_mismatches": len(sha_mismatches),
    }
    return {
        "schema": 1,
        "generated_utc": datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "tool": "tools/step2_b11_proxy_check.py",
        "decision": "E-086",
        "campaigns": list(CAMPAIGNS),
        "arms_toml": "configs/bench/step2/arms.toml",
        "effort_level": effort_level,
        "effort_field": effort_field,
        "budget_fields": budget_fields,
        "summary": summary,
        "passed": not failures,
        "failures": failures,
        "allowed_differences": all_allowed,
        "client_disconnected": all_client_disconnected,
        "configuration_errors": all_config_errors,
        "unexplained_differences": all_unexplained,
        "sha256_mismatches": sha_mismatches,
        "proxy_log_sha256": proxy_hashes,
        "attempts": attempts,
    }


def render_markdown(result: dict) -> str:
    s = result["summary"]
    lines = [
        "# B11 proxy check (E-086)",
        "",
        "<!-- sources: data/bench/analysis/s2-b11-proxy.json, configs/bench/step2/arms.toml, "
        "docs/decisions.md -->",
        "",
        f"Generated {result['generated_utc']} by `tools/step2_b11_proxy_check.py` "
        f"(decision {result['decision']}, read-only, no GPU).",
        "",
        f"**Result: {'PASS' if result['passed'] else 'FAIL'}.** "
        f"Arm B: {s['arm_b_main_compaction_requests']} main and compaction requests in the kept "
        "proxy logs checked; every one carries "
        f"`{result['effort_field']}` = `{result['effort_level']}` and no reasoning-budget field "
        f"({', '.join(f'`{f}`' for f in result['budget_fields'])}). "
        f"Configuration errors in either arm: {s['configuration_errors']}.",
        "",
        "The B11 line printed by `step2 criteria check` is kept as printed; this check supplies "
        "the arm B request-body evidence because passthrough run records do not record the "
        "effort field (E-086; no record was edited).",
        "",
        "## Method",
        "",
        "- Requests are classified with `classify_entry` from the run-record code "
        "(`smallbench.step2.record`), using each arm's policy from "
        "`configs/bench/step2/arms.toml`.",
        "- A configuration error (R27) uses `check_b11`'s definition: `status_class == "
        '"configuration_error"`, computed from the proxy-log entry with the run-record code\'s '
        "`is_client_closed` and `classify_upstream`.",
        "- Per attempt the proxy log's main and compaction counts are compared with the run "
        "record's; a difference is allowed only for proxy-log entries marked "
        "`client_disconnected`.",
        "- Each proxy log's sha256 is recorded and compared with the record's `proxy_log_sha256`.",
        "",
        "## Summary",
        "",
        "| item | value |",
        "|---|---|",
        f"| attempts read (both campaigns, both arms, not-counted included) | {s['attempts']} |",
        f"| attempts by campaign | s2-milestone "
        f"{s['attempts_by_campaign'].get('s2-milestone', 0)}, "
        f"s2-tierb {s['attempts_by_campaign'].get('s2-tierb', 0)} |",
        f"| attempts by arm | B {s['attempts_by_arm'].get('B', 0)}, "
        f"E {s['attempts_by_arm'].get('E', 0)} |",
        f"| arm B main and compaction requests checked | {s['arm_b_main_compaction_requests']} |",
        f"| arm B effort/budget failures | {s['arm_b_failures']} |",
        f"| configuration errors (both arms) | {s['configuration_errors']} "
        f"(B {s['configuration_errors_by_arm'].get('B', 0)}, "
        f"E {s['configuration_errors_by_arm'].get('E', 0)}) |",
        f"| count differences allowed (client_disconnected) | {s['count_differences_allowed']} |",
        f"| count differences unexplained | {s['count_differences_unexplained']} |",
        f"| client_disconnected main/compaction entries | {s['client_disconnected_entries']} |",
        f"| proxy log sha256 mismatches against records | {s['sha256_mismatches']} |",
        "",
        "## Client-disconnected main/compaction entries",
        "",
        "| attempt | arm | request_id | kind | in record | upstream status |",
        "|---|---|---|---|---|---|",
    ]
    for item in result["client_disconnected"]:
        lines.append(
            f"| {item['attempt']} | {item['arm']} | {item['request_id']} | {item['kind']} | "
            f"{item['in_record']} | {item['upstream_status']} |"
        )
    if not result["client_disconnected"]:
        lines.append("| none | | | | | |")
    lines += [
        "",
        "## Count differences allowed by client_disconnected",
        "",
        "| attempt | arm | request_id | kind | upstream status |",
        "|---|---|---|---|---|",
    ]
    for item in result["allowed_differences"]:
        lines.append(
            f"| {item['attempt']} | {item['arm']} | {item['request_id']} | {item['kind']} | "
            f"{item['upstream_status']} |"
        )
    if not result["allowed_differences"]:
        lines.append("| none | | | | |")
    lines += ["", "## Failures", ""]
    if result["failures"]:
        lines += ["```json", json.dumps(result["failures"], indent=1), "```"]
    else:
        lines.append("None.")
    lines += [
        "",
        "## Proxy log sha256",
        "",
        "| attempt | sha256 | matches record |",
        "|---|---|---|",
    ]
    for a in result["attempts"]:
        lines.append(f"| {a['attempt']} | {a['proxy_log_sha256']} | {a['sha256_matches']} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=Path, default=REPO_ROOT)
    ap.add_argument("--data-root", type=Path, default=None)
    ap.add_argument("--out-json", type=Path, default=None)
    ap.add_argument("--out-md", type=Path, default=None)
    a = ap.parse_args(argv)
    root = a.root.resolve()
    data_root = a.data_root.resolve() if a.data_root else root
    result = check(root, data_root)
    out_json = a.out_json or (root / DEFAULT_OUT_JSON)
    out_md = a.out_md or (root / DEFAULT_OUT_MD)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    out_md.write_text(render_markdown(result), encoding="utf-8")
    s = result["summary"]
    print(
        f"B11-PROXY {'PASS' if result['passed'] else 'FAIL'} attempts={s['attempts']} "
        f"arm_b_requests={s['arm_b_main_compaction_requests']} "
        f"arm_b_failures={s['arm_b_failures']} config_errors={s['configuration_errors']} "
        f"allowed_diffs={s['count_differences_allowed']} "
        f"unexplained_diffs={s['count_differences_unexplained']} "
        f"sha256_mismatches={s['sha256_mismatches']}"
    )
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
