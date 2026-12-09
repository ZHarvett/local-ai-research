"""Markdown table of the S4 quant-study rows (T-230 S2/S4)."""

from __future__ import annotations

COLUMNS = (
    "config",
    "files_gb",
    "expert_cache_mib",
    "decode_mtp_on",
    "decode_mtp_off",
    "prefill",
    "draft_acceptance",
    "min_free_vram_mib",
    "rss_gb",
    "page_faults",
    "swap_kb",
    "load_s",
    "mean_kld",
    "kld_99",
    "top_token_pct",
    "ppl_ratio",
    "crux_pct",
    "only_this_right",
    "only_c1_right",
    "minutes_per_100k",
)

HEADER = (
    "| config | files GB | cache MiB | decode MTP on tok/s | decode MTP off tok/s | "
    "prefill tok/s | draft acc | min free VRAM MiB | RSS GB | page faults | swap kB | load s | "
    "mean KLD | 99.0% KLD | top-token % | PPL ratio | CRUXEval-O % | only this right | "
    "only C1 right | min/100k tokens |"
)


def minutes_per_100k(decode_tok_s: float) -> float:
    return 100_000 / decode_tok_s / 60


def render_table(rows: list[dict]) -> str:
    lines = [HEADER, "|" + "---|" * len(COLUMNS)]
    for row in rows:
        row = dict(row)
        if row.get("minutes_per_100k") is None and row.get("decode_mtp_on"):
            row["minutes_per_100k"] = minutes_per_100k(row["decode_mtp_on"])
        values = []
        for column in COLUMNS:
            value = row.get(column)
            if value is None:
                values.append("-")
            elif isinstance(value, float):
                values.append(f"{value:.2f}")
            else:
                values.append(str(value))
        lines.append("| " + " | ".join(values) + " |")
    return "\n".join(lines)
