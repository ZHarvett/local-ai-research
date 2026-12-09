"""KLD summary parsing and base-logits size rule (T-230 S2). Standard library only."""

from __future__ import annotations

import re

CONTEXT = 4096
FLOOR_BYTES = 30 * 1024**3

MEAN_RE = re.compile(r"Mean\s+KLD:\s*([0-9]+\.[0-9]+)")
P99_RE = re.compile(r"99\.0%\s+KLD:\s*([0-9]+\.[0-9]+)")
TOP_RE = re.compile(r"Same top p:\s*([0-9]+\.[0-9]+)")
RATIO_RE = re.compile(r"Mean PPL\(Q\)/PPL\(base\)\s*:\s*([0-9]+\.[0-9]+)")


def parse_summary(text: str) -> dict:
    """Return mean_kld, kld_99, same_top_p and ppl_ratio from llama-perplexity output."""
    out = {}
    for key, regex in (
        ("mean_kld", MEAN_RE),
        ("kld_99", P99_RE),
        ("same_top_p", TOP_RE),
        ("ppl_ratio", RATIO_RE),
    ):
        match = regex.search(text)
        if match is None:
            raise ValueError(f"KLD summary has no {key}")
        out[key] = float(match.group(1))
    return out


def scored_tokens(n_tokens: int, context: int = CONTEXT) -> int:
    """Tokens llama-perplexity scores for n_tokens in whole context chunks.

    The tool scores the second half of each chunk (first = n_ctx/2), so each chunk
    contributes context/2 - 1 scored tokens.
    """
    return (n_tokens // context) * (context // 2 - 1)


def estimate_base_bytes(vocab: int, n_tokens: int, context: int = CONTEXT) -> int:
    return vocab * scored_tokens(n_tokens, context) * 2


def fit_tokens(
    n_tokens: int, vocab: int, free_bytes: int, floor_bytes: int = FLOOR_BYTES
) -> tuple[int, int, bool]:
    """Shorten by whole context chunks until the estimate leaves floor_bytes free.

    Returns (tokens, estimated_bytes, shortened).
    """
    shortened = False
    while n_tokens > CONTEXT and estimate_base_bytes(vocab, n_tokens) > free_bytes - floor_bytes:
        n_tokens -= CONTEXT
        shortened = True
    return n_tokens, estimate_base_bytes(vocab, n_tokens), shortened
