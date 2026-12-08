"""Re-match Step 1's dsh step usages to llama-server requests by exact token counts (T-204).

Step 1 attached the step usages positionally after a classifier that degenerated when
``prompt_total`` was null (``src/smallpc/requests.py:98-106``): 166 of the 172 effective
records carry at least one wrong attachment (``docs/recon/usage-attachment.md``). The
analysis's re-match is exact: a usage's ``(inputTokens, outputTokens)`` equals the request's
uncached ``(prompt_n, predicted_n)`` (``docs/recon/step1-agent-time-analysis.md``, Method).
"""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path

from .agents.dsh import parse_events

REPO_ROOT = Path(__file__).resolve().parents[2]
RUNS_DIR = REPO_ROOT / "data" / "bench" / "runs" / "milestone"
OUT_FILE = REPO_ROOT / "data" / "bench" / "analysis" / "step1-usage-rematched.jsonl"


def match_requests(requests: list[dict], usages: list[dict]) -> list[dict]:
    """Pair each request with the step usage that has its ``(prompt_n, predicted_n)``.

    A request with no candidate is ``unmatched``; one with more than one is ``ambiguous``
    (its ``usage`` is null in both cases). Step 1's stored attachment is not read.
    """
    by_key: dict[tuple, list[dict]] = defaultdict(list)
    for u in usages:
        by_key[(u.get("inputTokens"), u.get("outputTokens"))].append(u)
    rows = []
    for i, q in enumerate(requests, 1):
        candidates = by_key.get((q.get("prompt_n"), q.get("predicted_n")), [])
        if len(candidates) == 1:
            status, usage = "matched", candidates[0]
        elif candidates:
            status, usage = "ambiguous", None
        else:
            status, usage = "unmatched", None
        rows.append(
            {
                "request": q.get("order", i),
                "kind": q.get("kind"),
                "status": status,
                "candidates": len(candidates),
                "usage": usage,
            }
        )
    return rows


def rematch(runs_dir: Path = RUNS_DIR, out_file: Path = OUT_FILE) -> dict:
    """Re-match a campaign's records and write one JSON line per request.

    Records without a transcript are infrastructure-error attempts and are skipped; the
    step usage count is checked against the record's ``usage_totals.steps`` so a truncated
    events file fails loudly instead of silently downgrading matches to ``unmatched``.
    """
    counts: Counter = Counter()
    rows: list[dict] = []
    records = skipped = 0
    for path in sorted(runs_dir.glob("*__*__*__a*.json")):
        record = json.loads(path.read_text())
        transcript = record.get("transcript")
        if not transcript:
            skipped += 1
            continue
        events_path = Path(transcript)
        if not events_path.is_file():
            raise FileNotFoundError(f"{path.name}: transcript not found: {transcript}")
        usages = parse_events(events_path.read_text())["usages"]
        expected = (record.get("usage_totals") or {}).get("steps")
        if expected is not None and expected != len(usages):
            raise ValueError(
                f"{path.name}: {len(usages)} step usages, usage_totals says {expected}"
            )
        for row in match_requests(record.get("requests", []), usages):
            row["record"] = path.name
            rows.append(row)
            counts[row["status"]] += 1
        records += 1
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with out_file.open("w") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True) + "\n")
    return {
        "records": records,
        "skipped": skipped,
        "requests": len(rows),
        "matched": counts["matched"],
        "unmatched": counts["unmatched"],
        "ambiguous": counts["ambiguous"],
    }
