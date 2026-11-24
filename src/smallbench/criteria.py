"""B1-B6 success criteria checks (T-110 S4).

``check(name, campaign)`` returns (passed, reason). The CLI prints one line, ``B<n> PASS`` or
``B<n> FAIL <reason>``, and exits 0 or 1. B4 and B5 read the analysis JSON that ``report render``
writes; B1, B2, B3 and B6 read the run records, the set manifests, the admission records and the
GPU ledger directly.
"""

from __future__ import annotations

import json
from pathlib import Path

from . import ledger, report, stats

REPO_ROOT = Path(__file__).resolve().parents[2]
PER_SLOT_CTX = 65536
HARD_CAP_HOURS = 60.0
MAX_EXCLUDED_FRACTION = 0.05
WINDOW = (0.20, 0.80)
CHECKS = "abcdefg"


def _analysis(root: Path, campaign: str):
    p = root / "data" / "bench" / "analysis" / f"{campaign}.json"
    if not p.exists():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def _units(records: list[dict]) -> dict:
    units: dict = {}
    for r in records:
        units.setdefault((r["task"], r["arm"], r["index"]), []).append(r)
    return units


def _manifest_ids(root: Path, kind: str):
    p = root / "data" / "bench" / "sets" / f"{kind}.json"
    if not p.exists():
        return None
    return [t["id"] for t in json.loads(p.read_text(encoding="utf-8"))["tasks"]]


def _admission_latest(root: Path) -> dict:
    p = root / "data" / "bench" / "admission" / "records.jsonl"
    by_task: dict = {}
    if p.exists():
        for line in p.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                by_task[r["task"]] = r
    return by_task


def check_b1(campaign: str, root: Path):
    runs_dir = root / "data" / "bench" / "runs" / campaign
    try:
        scope = report.read_scope(runs_dir)
    except ValueError as e:
        return False, str(e)
    order = _manifest_ids(root, "milestone")
    if order is None:
        return False, "data/bench/sets/milestone.json missing (run sets write)"
    scope_tasks = order[: scope["n_tasks"]]
    units = _units(report.load_records(runs_dir))
    incomplete: list = []
    excluded = total = 0
    for task in scope_tasks:
        for arm in stats.ARMS:
            for index in (0, 1):
                total += 1
                attempts = units.get((task, arm, index), [])
                if stats.effective_attempt(attempts) is None:
                    if len(attempts) >= 2:
                        excluded += 1
                    else:
                        incomplete.append(f"{task}/{arm}/{index}")
    if incomplete:
        return (
            False,
            f"{len(incomplete)} unit(s) lack an effective result or R17 exclusion: "
            + ", ".join(incomplete[:8]),
        )
    if total and excluded / total > MAX_EXCLUDED_FRACTION:
        return False, f"{excluded}/{total} units excluded as infrastructure errors (> 5%)"
    return True, f"{total} units complete, {excluded} excluded"


def check_b2(campaign: str, root: Path):
    tasks: list = []
    for kind in ("dev", "milestone"):
        ids = _manifest_ids(root, kind)
        if ids is None:
            return False, f"data/bench/sets/{kind}.json missing (run sets write)"
        tasks += ids
    latest = _admission_latest(root)
    bad: list = []
    for t in tasks:
        r = latest.get(t)
        if (
            r is None
            or r.get("verdict") != "admitted"
            or not all(r.get("checks", {}).get(c, {}).get("pass") for c in CHECKS)
        ):
            bad.append(t)
    if bad:
        return False, f"{len(bad)} task(s) without a passing R15 admission: " + ", ".join(bad[:8])
    return True, f"{len(tasks)} dev+milestone tasks admitted"


def check_b3(campaign: str, root: Path):
    records = report.load_records(root / "data" / "bench" / "runs" / campaign)
    bad: list = []
    for r in records:
        props = r.get("props")
        name = f"{r['task']}/{r['arm']}/{r['index']} a{r['attempt']}"
        if r["outcome"] != "infrastructure-error":
            if not props or props.get("n_ctx_slot") != PER_SLOT_CTX:
                bad.append(name)
        elif props is not None and props.get("n_ctx_slot") != PER_SLOT_CTX:
            bad.append(name)
    if bad:
        return False, f"{len(bad)} record(s) without per-slot context 65536: " + ", ".join(bad[:8])
    return True, f"{len(records)} records show per-slot context 65536"


def check_b4(campaign: str, root: Path):
    a = _analysis(root, campaign)
    if a is None:
        return False, "analysis missing: run report render first"
    rate = a["comparison"]["arms"]["T"]["rate"]
    if rate is None:
        return False, "no included task: arm T resolved rate is not defined"
    if WINDOW[0] <= rate <= WINDOW[1]:
        return True, f"arm T resolved rate {rate:.1%} within 20-80%"
    return False, f"arm T resolved rate {rate:.1%} outside the 20-80% window"


def check_b5(campaign: str, root: Path):
    a = _analysis(root, campaign)
    if a is None:
        return False, "analysis missing: run report render first"
    if a["status"] != "COMPLETE":
        return False, f"campaign status is {a['status']}, not COMPLETE (R9 gates variance)"
    var = a["comparison"]["variance"]
    if var.get("gated"):
        return False, "variance components are gated (campaign not COMPLETE)"
    for scale in ("outcome", "ln_t"):
        c = var[scale]
        if c["estimable"]:
            if c.get("sdd_ach") is None or c.get("sdd_proj") is None:
                return False, f"{scale}: both SDD versions must be stated"
        elif not c.get("reason"):
            return False, f"{scale}: not estimable but no reason stated"
    return True, "variance components and both SDD versions stated for Δ and ln t"


def check_b6(campaign: str, root: Path):
    total = ledger.total_seconds(root / "data" / "bench" / "gpu-ledger.jsonl") / 3600.0
    if total <= HARD_CAP_HOURS:
        return True, f"ledger total {total:.2f} GPU hours <= 60.0"
    return False, f"ledger total {total:.2f} GPU hours exceeds the 60.0 hard cap"


CHECKS_FN = {
    "B1": check_b1,
    "B2": check_b2,
    "B3": check_b3,
    "B4": check_b4,
    "B5": check_b5,
    "B6": check_b6,
}


def check(name: str, campaign: str, root: Path | None = None):
    root = REPO_ROOT if root is None else root
    fn = CHECKS_FN.get(name)
    if fn is None:
        raise ValueError(f"unknown criterion {name!r}: choose from B1-B6")
    return fn(campaign, root)
