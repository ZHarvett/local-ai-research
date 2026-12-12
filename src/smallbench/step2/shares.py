"""D32 shares of pooled agent time (T-211 S3).

Every valid run of the series is split into the six shares D32 defines: reasoning (first
reasoning delta to first non-reasoning delta, or to the last delta), output (predicted_ms
minus reasoning), cache-miss prefill (a main request whose cache_n is below the previous
main request's whole prompt), other prefill, compaction and other auxiliary requests, and
non-server time (agent time minus every request's prompt_ms + predicted_ms). The shares are
pooled seconds over pooled agent time; nothing here is per arm.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path

from . import classify
from . import series as series_mod

KEEP_SHARE = 15.0
COMPONENTS = (
    "reasoning",
    "output",
    "cache_miss_prefill",
    "other_prefill",
    "compaction",
    "non_server",
)


def _reasoning_s(request: Mapping) -> float:
    first = request.get("t_first_reasoning_delta")
    if first is None:
        return 0.0
    end = request.get("t_first_non_reasoning_delta")
    if end is None:
        end = request.get("t_last_delta")
    if end is None or float(end) < float(first):
        return 0.0
    return float(end) - float(first)


def compute(records: list[dict]) -> dict:
    """D32's six shares, pooled over the series' valid runs."""
    seconds = dict.fromkeys(COMPONENTS, 0.0)
    agent_total = 0.0
    n_runs = 0
    for r in _valid_records(records):
        agent = float(r.get("agent_seconds") or 0.0)
        agent_total += agent
        n_runs += 1
        requests = r.get("requests") or []
        server = 0.0
        previous = None
        for request in requests:
            prompt_ms = float(request.get("prompt_ms") or 0.0)
            predicted_ms = float(request.get("predicted_ms") or 0.0)
            server += (prompt_ms + predicted_ms) / 1000.0
            kind = request.get("kind")
            if kind == "main":
                reasoning = _reasoning_s(request)
                seconds["reasoning"] += reasoning
                seconds["output"] += predicted_ms / 1000.0 - reasoning
                cache_miss = False
                if previous is not None:
                    prev_prompt = float(previous.get("prompt_n") or 0.0)
                    prev_cache = float(previous.get("cache_n") or 0.0)
                    cache_n = float(request.get("cache_n") or 0.0)
                    cache_miss = cache_n < prev_prompt + prev_cache
                if cache_miss:
                    seconds["cache_miss_prefill"] += prompt_ms / 1000.0
                else:
                    seconds["other_prefill"] += prompt_ms / 1000.0
                previous = request
            else:
                # D32: compaction requests and every auxiliary request (titles are kind other).
                seconds["compaction"] += (prompt_ms + predicted_ms) / 1000.0
        seconds["non_server"] += agent - server
    total = agent_total
    shares = {k: (v / total * 100.0 if total else 0.0) for k, v in seconds.items()}
    reasoning = shares["reasoning"]
    others = [shares[k] for k in COMPONENTS if k != "reasoning"]
    verdict = "KEEP" if reasoning >= max(others) and reasoning >= KEEP_SHARE else "ESCALATE"
    return {
        "schema": 1,
        "runs": n_runs,
        "pooled_agent_seconds": total,
        "seconds": seconds,
        "shares_percent": shares,
        "verdict": verdict,
    }


def _valid_records(records: list[dict]) -> list[dict]:
    units = series_mod.units_map(records)
    out = []
    for key in sorted(units):
        eff = series_mod.effective_attempt(units[key])
        if eff is not None:
            out.append(eff)
    return out


def print_line(result: Mapping) -> str:
    s = result["shares_percent"]
    return (
        f"SHARES reasoning={s['reasoning']:.1f} output={s['output']:.1f} "
        f"cache_miss_prefill={s['cache_miss_prefill']:.1f} "
        f"other_prefill={s['other_prefill']:.1f} compaction={s['compaction']:.1f} "
        f"non_server={s['non_server']:.1f} verdict={result['verdict']}"
    )


def analyze_series(
    series: str,
    *,
    root: Path,
    data_root: Path | None = None,
    reclassify: bool = False,
    out: Path | None = None,
) -> dict:
    data_root = Path(data_root or root)
    cfg = series_mod.load_series(root).get(series)
    campaigns = series_mod.campaigns_of(cfg, series) if cfg else [series]
    records = series_mod.load_records(data_root, campaigns)
    if reclassify:
        classify.reclassify(records, data_root)
    result = compute(records)
    out = Path(out) if out else Path(data_root) / f"data/bench/analysis/{series}-shares.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")
    print(print_line(result))
    return result
