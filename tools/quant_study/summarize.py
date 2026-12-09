"""Render the S4 table and notes from the S3 result files (T-230 S4)."""

from __future__ import annotations

import json
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from quant_study import report  # noqa: E402

PROBE = pathlib.Path("data/bench/probe/step2/quant")
D21_ENGRAM_BYTES = 11_520_258_240
FILES = {
    "C1": 36_239_364_384,
    "C2": 15_537_914_144 + D21_ENGRAM_BYTES,
    "C3": 15_537_914_144 + 21_760_487_616,
    "C4": 16_613_949_728 + D21_ENGRAM_BYTES,
    "C5": 14_462_927_136 + D21_ENGRAM_BYTES,
    "C6": 17_214_963_808 + D21_ENGRAM_BYTES,
    "C7": 19_360_743_520 + D21_ENGRAM_BYTES,
}
ORDER = ["C1", "C2", "C3", "C4", "C5", "C6", "C7"]


def crux_items(config: str) -> dict[str, bool]:
    path = PROBE / (config + "-crux.jsonl")
    if not path.exists():
        return {}
    return {
        record["id"]: record["correct"]
        for record in (json.loads(line) for line in path.read_text().splitlines() if line)
    }


def main() -> int:
    results = {}
    for cid in ORDER:
        path = PROBE / (cid + ".json")
        if path.exists():
            results[cid] = json.loads(path.read_text())
    c1_items = crux_items("C1")
    rows = []
    for cid in ORDER:
        result = results.get(cid)
        if result is None or not result.get("fit"):
            rows.append(dict(config=cid, files_gb=round(FILES[cid] / 1e9, 2)))
            continue
        items = crux_items(cid)
        only_this = sum(1 for key, value in items.items() if value and not c1_items.get(key))
        only_c1 = sum(1 for key, value in c1_items.items() if value and not items.get(key))
        speed = result.get("speed", [])
        prefill = [
            request["prompt_n"] / request["prompt_ms"] * 1000
            for request in speed
            if request.get("prompt_ms")
        ]
        kld = result.get("kld", {})
        vram = result.get("vram", {})
        crux = result.get("crux", {})
        prefill_median = sorted(prefill)[len(prefill) // 2] if prefill else None
        rows.append(
            dict(
                config=cid,
                files_gb=round(FILES[cid] / 1e9, 2),
                expert_cache_mib=result.get("cache_mib"),
                decode_mtp_on=result.get("decode_median"),
                decode_mtp_off=result.get("decode_median_mtp_off"),
                prefill=prefill_median,
                draft_acceptance=result.get("draft_acceptance_median"),
                min_free_vram_mib=vram.get("min_free_mib"),
                rss_gb=(
                    round(result["rss_kb_after_speed"] / 1024**2, 2)
                    if result.get("rss_kb_after_speed")
                    else None
                ),
                page_faults=result.get("majflt_delta"),
                swap_kb=result.get("swap_kb_delta"),
                load_s=result.get("load_s"),
                mean_kld=kld.get("mean_kld"),
                kld_99=kld.get("kld_99"),
                top_token_pct=kld.get("same_top_p"),
                ppl_ratio=kld.get("ppl_ratio"),
                crux_pct=round(crux.get("accuracy", 0) * 100, 2) if crux else None,
                only_this_right=only_this,
                only_c1_right=only_c1,
            )
        )
    print(report.render_table(rows))
    c1_decode = results.get("C1", {}).get("decode_median")
    if c1_decode:
        print("\nNotes for the choice (decode median ratio to C1):")
        for cid in ORDER:
            result = results.get(cid)
            if result and result.get("decode_median"):
                ratio = result["decode_median"] / c1_decode
                print(cid + ": " + format(ratio, ".3f"))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
