"""Step 2 success criteria B8 to B14 (T-211 S4).

Each check returns (passed, reason); the CLI prints ``B<n> PASS`` or ``B<n> FAIL <reason>``
and exits 0 or 1. B8, B10 and B11 read the run records, B9 the admission records, B12 and
B13 the rendered analyses, and B14 the Step 2 ledger.
"""

from __future__ import annotations

import json
import tomllib
from pathlib import Path

from .. import ledger
from . import series as series_mod

PER_SLOT_CTX = 65536
WINDOW = (0.20, 0.80)
MAX_EXCLUDED_FRACTION = 0.05
TIER_A_CHECKS = "abcdefg"
TIER_B_CHECKS = "abcdefghi"
UNCOUNTED_FAIL = "unknown kind"


def _latest(path: Path) -> dict[str, dict]:
    by_task: dict[str, dict] = {}
    if not path.exists():
        return by_task
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.strip():
            record = json.loads(line)
            by_task[record.get("task") or record.get("id")] = record
    return by_task


def _all_pass(value) -> bool:
    """A check passes only when present and explicitly true."""
    if isinstance(value, dict):
        if "pass" in value:
            return bool(value["pass"])
        return bool(value) and all(_all_pass(v) for v in value.values())
    return value is True


def _manifest(root: Path, kind: str) -> list[str] | None:
    path = Path(root) / "data/bench/sets" / f"{kind}.json"
    if not path.exists():
        return None
    return [t["id"] for t in json.loads(path.read_text(encoding="utf-8"))["tasks"]]


def _records(data_root: Path, campaigns: list[str]) -> list[dict]:
    return series_mod.load_records(data_root, campaigns)


def _scope(root: Path, data_root: Path):
    cfg = series_mod.load_series(root)["s2-measured"]
    plan = series_mod.read_plan("s2-measured", cfg, code_root=root, data_root=data_root)
    blocks = series_mod.in_scope_blocks("s2-measured", cfg, plan, data_root)
    tierb_r = series_mod.scope_tierb_runs(data_root, cfg)
    return cfg, blocks, tierb_r


def check_b8(series: str, root: Path, data_root: Path):
    cfg, blocks, tierb_r = _scope(root, data_root)
    records = _records(data_root, series_mod.campaigns_of(cfg, series))
    units = series_mod.units_map(records)
    status = series_mod.read_json(series_mod.sessions.status_path(data_root, series))
    excluded_units = [list(u) for u in status.get("excluded_units", [])]
    incomplete = []
    excluded = total = 0
    for block in blocks:
        for arm, index in series_mod.units_of(block, tierb_r):
            total += 1
            key = (block["task"], arm, index)
            attempts = units.get(key, [])
            if series_mod.effective_attempt(attempts) is None:
                if series_mod.unit_settled(attempts, excluded_units, key):
                    excluded += 1
                else:
                    incomplete.append("/".join(str(x) for x in key))
    if incomplete:
        return False, (
            f"{len(incomplete)} unit(s) lack an effective result or R27 exclusion: "
            + ", ".join(incomplete[:8])
        )
    if total and excluded / total > MAX_EXCLUDED_FRACTION:
        return False, f"{excluded}/{total} units excluded as infrastructure errors (> 5%)"
    return True, f"{total} units complete, {excluded} excluded"


def check_b9(series: str, root: Path, data_root: Path):
    milestones = _manifest(root, "milestone")
    tierb = _manifest(root, "tierb")
    if milestones is None:
        return False, "data/bench/sets/milestone.json missing (run sets write first)"
    if tierb is None:
        return False, "data/bench/sets/tierb.json missing (T-220 writes it)"
    tier_a = _latest(Path(data_root) / "data/bench/admission/records.jsonl")
    tier_b = _latest(Path(data_root) / "data/bench/admission/tierb-records.jsonl")
    bad = []
    for task in milestones:
        record = tier_a.get(task)
        if (
            record is None
            or record.get("verdict") != "admitted"
            or not all(_all_pass((record.get("checks") or {}).get(c)) for c in TIER_A_CHECKS)
        ):
            bad.append(f"A:{task}")
    for task in tierb:
        record = tier_b.get(task)
        verdict = (record or {}).get("verdict") or (record or {}).get("status")
        if (
            record is None
            or verdict != "admitted"
            or not all(_all_pass((record.get("checks") or {}).get(c)) for c in TIER_B_CHECKS)
        ):
            bad.append(f"B:{task}")
    if bad:
        return False, f"{len(bad)} task(s) without a passing admission: " + ", ".join(bad[:8])
    return True, f"{len(milestones)} Tier A and {len(tierb)} Tier B tasks admitted"


def check_b10(series: str, root: Path, data_root: Path):
    cfg = series_mod.load_series(root)["s2-measured"]
    records = _records(data_root, series_mod.campaigns_of(cfg, series))
    bad = []
    for r in records:
        props = r.get("props")
        name = f"{r['task']}/{r['arm']}/{r['index']} a{r['attempt']}"
        if r.get("outcome") != "infrastructure-error":
            if not props or props.get("n_ctx_slot") != PER_SLOT_CTX:
                bad.append(name)
        elif props is not None and props.get("n_ctx_slot") != PER_SLOT_CTX:
            bad.append(name)
    if bad:
        return False, f"{len(bad)} record(s) without per-slot context 65536: " + ", ".join(bad[:8])
    return True, f"{len(records)} records show per-slot context 65536"


def _policy(root: Path, arms: dict):
    from .devcheck import load_policy_file

    return load_policy_file(Path(root) / arms["arms"]["E"]["policy"])


def check_b11(series: str, root: Path, data_root: Path):
    cfg = series_mod.load_series(root)["s2-measured"]
    records = _records(data_root, series_mod.campaigns_of(cfg, series))
    arms = tomllib.loads((Path(root) / "configs/bench/step2/arms.toml").read_text())
    effort_field = str(arms.get("effort_field") or "")
    policy = _policy(root, arms) if arms["arms"]["E"].get("policy") else None
    level = str(arms.get("effort_level") or "high")
    bad = []
    config_errors = 0
    for r in records:
        for q in r.get("requests") or []:
            if q.get("kind") not in ("main", "compaction"):
                continue
            if q.get("status_class") == "configuration_error":
                config_errors += 1
                continue
            if not effort_field:
                bad.append("no effort field recorded in arms.toml")
                continue
            if r["arm"] == "B":
                if q.get("effort") != level:
                    bad.append(f"{r['task']}/{r['arm']}: effort {q.get('effort')!r} != {level}")
            elif policy is not None:
                expected_level, expected_budget = policy.classes.get(
                    q.get("turn_class"), (None, None)
                )
                if q.get("effort") != expected_level:
                    bad.append(
                        f"{r['task']}/{r['arm']}: effort {q.get('effort')!r} != {expected_level!r}"
                    )
                budget = q.get("budget")
                if expected_budget == "none":
                    if budget is not None:
                        bad.append(f"{r['task']}/{r['arm']}: budget {budget!r} != none")
                elif budget != expected_budget:
                    bad.append(f"{r['task']}/{r['arm']}: budget {budget!r} != {expected_budget!r}")
    if config_errors:
        return False, f"{config_errors} main/compaction request(s) met a configuration error"
    if bad:
        return False, f"{len(bad)} request(s) not at the prescribed effort/budget: " + "; ".join(
            bad[:5]
        )
    return True, "every main/compaction request carries the prescribed effort and budget"


def _analysis(data_root: Path, campaign: str):
    path = Path(data_root) / "data/bench/analysis" / f"{campaign}.json"
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def check_b12(series: str, root: Path, data_root: Path):
    analysis = _analysis(data_root, "s2-milestone")
    if analysis is None:
        return False, "s2-milestone analysis missing: run report render first"
    rate = (analysis["comparison"]["arms"].get("B") or {}).get("rate")
    if rate is None:
        return False, "no included task: arm B's resolved rate is not defined"
    rate_e = (analysis["comparison"]["arms"].get("E") or {}).get("rate")
    if rate_e is None:
        e_note = "arm E's resolved rate is not defined"
    elif WINDOW[0] <= rate_e <= WINDOW[1]:
        e_note = f"arm E's resolved rate {rate_e:.1%} within 20-80%"
    else:
        e_note = f"arm E's resolved rate {rate_e:.1%} outside 20-80% (flagged)"
    if WINDOW[0] <= rate <= WINDOW[1]:
        return True, f"arm B resolved rate {rate:.1%} within 20-80%; {e_note}"
    return False, f"arm B resolved rate {rate:.1%} outside the 20-80% window; {e_note}"


def check_b13(series: str, root: Path, data_root: Path):
    for campaign in ("s2-milestone", "s2-tierb"):
        analysis = _analysis(data_root, campaign)
        if analysis is None:
            return False, f"{campaign} analysis missing: run report render first"
        variance = analysis["comparison"].get("variance") or {}
        for scale in ("outcome", "ln_t"):
            comp = variance.get(scale) or {"estimable": False, "reason": None}
            if comp.get("estimable"):
                if comp.get("sdd_ach") is None or comp.get("sdd_proj") is None:
                    return False, f"{campaign}/{scale}: both SDD versions must be stated"
            elif not comp.get("reason"):
                return False, f"{campaign}/{scale}: not estimable but no reason stated"
    return True, "Tier A and Tier B state both SDD versions for Δ and the time ratio"


def check_b14(series: str, root: Path, data_root: Path):
    budget = tomllib.loads((Path(root) / "configs/bench/step2/budget.toml").read_text())
    path = series_mod.ledger_path(data_root)
    counted = (
        ledger.total_seconds(path, counted=True, counted_kinds=list(budget["counted"])) / 3600.0
    )
    if counted > float(budget["hard_cap_hours"]):
        return False, (
            f"counted total {counted:.2f} GPU hours exceeds the "
            f"{float(budget['hard_cap_hours']):.1f} hard cap"
        )
    for kind, seconds in ledger.kinds_seconds(path).items():
        if kind in budget["counted"]:
            continue
        cap = (budget.get("uncounted") or {}).get(kind)
        if cap is None:
            return False, f"{UNCOUNTED_FAIL} {kind!r} in the Step 2 ledger"
        hours = seconds / 3600.0
        if hours > float(cap):
            return False, (
                f"uncounted kind {kind} is {hours:.2f} GPU hours, above its {float(cap):.1f} cap"
            )
    return True, (
        f"counted total {counted:.2f} GPU hours within "
        f"{float(budget['hard_cap_hours']):.1f}; every uncounted kind within its cap"
    )


CHECKS_FN = {
    "B8": check_b8,
    "B9": check_b9,
    "B10": check_b10,
    "B11": check_b11,
    "B12": check_b12,
    "B13": check_b13,
    "B14": check_b14,
}


def check(name: str, series: str, root: Path, data_root: Path | None = None):
    fn = CHECKS_FN.get(name)
    if fn is None:
        raise ValueError(f"unknown criterion {name!r}: choose from B8 to B14")
    return fn(series, root, Path(data_root or root))
