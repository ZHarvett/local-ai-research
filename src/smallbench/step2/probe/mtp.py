"""R33: the MTP output check and its generation soak."""

from __future__ import annotations

import os
import re
from pathlib import Path

from .base import (
    DEFAULT_SPEED_PROMPT,
    Deps,
    chat,
    chat_body,
    client,
    d21_sampling,
    effort_field,
    load_prompts,
    load_speed_prompt,
    mtp_head_path,
    server_session,
    timings,
    token_logprobs,
    utc_stamp,
    write_raw,
)

GENERATIONS = 10
SOAK_TOKENS = 2048
MTP_TOKENS = 256
CHECK_PROMPTS = 20
MIN_IDENTICAL = 18
DIVERGENCE_AFTER = 32  # the first 32 tokens may not be where a divergent output starts
MAX_GAP_NATS = 0.5
CRASH_RE = re.compile(r"(?i)(cuda error|illegal[- ]memory[- ]access|illegal[- ]memory[- ]address)")
MTP_EXPECTED_MINUTES = 25
SOAK_EXPECTED_MINUTES = 30


def _head_env(deps: Deps, head: str) -> dict:
    # None clears the variable, so an inherited draft model cannot leak into the MTP-off run
    if head == "q8":
        return {"LLAMA_ARG_SPEC_DRAFT_MODEL": str(mtp_head_path(deps))}
    return {"LLAMA_ARG_SPEC_DRAFT_MODEL": None}


def _on_overrides(depth: int) -> dict:
    return {"spec_type": "draft-mtp", "spec_draft_n_max": depth}


def _off_overrides() -> dict:
    return {"spec_type": "none", "spec_draft_n_max": None}


def _generation(http, prompt: str, deps: Deps, effort: str) -> dict:
    body = chat_body(
        [{"role": "user", "content": prompt}],
        sampling=d21_sampling(deps),
        effort_field=effort,
        level="high",
        max_tokens=MTP_TOKENS,
        temperature=0,
        top_k=1,
        logprobs=True,
    )
    response = chat(http, body)
    entries = token_logprobs(response)
    return {
        "content": str(
            (response.get("choices") or [{}])[0].get("message", {}).get("content") or ""
        ),
        "tokens": [str(entry.get("token") or "") for entry in entries],
        "logprobs": entries,
    }


def _gap(entry: dict) -> float | None:
    values = sorted(
        (float(item.get("logprob", float("-inf"))) for item in entry.get("top_logprobs") or []),
        reverse=True,
    )
    return values[0] - values[1] if len(values) >= 2 else None


def _first_divergence(on: dict, off: dict) -> int | None:
    left, right = on["tokens"], off["tokens"]
    if not left or not right:
        return None
    for i, (a, b) in enumerate(zip(left, right, strict=False)):
        if a != b:
            return i
    if len(left) != len(right):
        return min(len(left), len(right))
    return None


def compare(on: list[dict], off: list[dict]) -> tuple[int, bool]:
    """R33: >=18 identical outputs; every divergence after token 32 on a <0.5-nat near-tie.

    Identity is the generated token stream (``logprobs.content``), the same representation
    the divergence rule uses; a reasoning model's final ``content`` can match while its
    reasoning tokens diverge. An empty token stream cannot prove identity and is not counted.
    """
    identical = 0
    divergences_ok = True
    for a, b in zip(on, off, strict=False):
        if a["tokens"] and a["tokens"] == b["tokens"]:
            identical += 1
            continue
        index = _first_divergence(a, b)
        if index is None or index < DIVERGENCE_AFTER:
            divergences_ok = False
            continue
        entry = b["logprobs"][index] if index < len(b["logprobs"]) else None
        gap = _gap(entry) if entry else None
        if gap is None or gap >= MAX_GAP_NATS:
            divergences_ok = False
    return identical, divergences_ok


def check(
    *, server_config: Path, prompts: Path, depth: int, head: str, kind: str, deps: Deps
) -> int:
    texts = load_prompts(prompts)
    if len(texts) != CHECK_PROMPTS:
        raise ValueError(f"R33 needs {CHECK_PROMPTS} prompts, {prompts} has {len(texts)}")
    effort = effort_field(deps)
    raw_dir = deps.raw_root / f"mtp-{utc_stamp()}"
    with server_session(
        deps,
        tool="mtp-on",
        config_path=server_config,
        kind=kind,
        raw_dir=raw_dir,
        expected_minutes=MTP_EXPECTED_MINUTES,
        overrides=_on_overrides(depth),
        extra_env=_head_env(deps, head),
    ) as session:
        http = client(session.base_url)
        try:
            on = [_generation(http, text, deps, effort) for text in texts]
        finally:
            http.close()
    with server_session(
        deps,
        tool="mtp-off",
        config_path=server_config,
        kind=kind,
        raw_dir=raw_dir,
        expected_minutes=MTP_EXPECTED_MINUTES,
        overrides=_off_overrides(),
        extra_env=_head_env(deps, "builtin"),
    ) as session:
        http = client(session.base_url)
        try:
            off = [_generation(http, text, deps, effort) for text in texts]
        finally:
            http.close()
    identical, divergences_ok = compare(on, off)
    verdict = "PASS" if identical >= MIN_IDENTICAL and divergences_ok else "FAIL"
    write_raw(
        raw_dir,
        "mtp-check.json",
        {
            "depth": depth,
            "head": head,
            "identical": identical,
            "divergences_ok": divergences_ok,
            "on": on,
            "off": off,
        },
    )
    print(
        f"MTP-CHECK depth={depth} head={head} identical={identical}/{CHECK_PROMPTS} "
        f"divergences_ok={'yes' if divergences_ok else 'no'} verdict={verdict}"
    )
    return 0


def soak(
    *,
    server_config: Path,
    depth: int,
    head: str,
    kind: str,
    deps: Deps,
    prompt: Path = DEFAULT_SPEED_PROMPT,
) -> int:
    text = load_speed_prompt(prompt)
    sampling = d21_sampling(deps)
    effort = effort_field(deps)
    raw_dir = deps.raw_root / f"soak-{utc_stamp()}"
    generations = 0
    errors = 0
    speeds: list[float] = []
    with server_session(
        deps,
        tool="soak",
        config_path=server_config,
        kind=kind,
        raw_dir=raw_dir,
        expected_minutes=SOAK_EXPECTED_MINUTES,
        overrides=_on_overrides(depth),
        extra_env=_head_env(deps, head),
    ) as session:
        body = chat_body(
            [{"role": "user", "content": text}],
            sampling=sampling,
            effort_field=effort,
            level="high",
            max_tokens=SOAK_TOKENS,
            cache_prompt=True,
        )
        http = client(session.base_url)
        try:
            for _ in range(GENERATIONS):
                try:
                    response = chat(http, body)
                    speed = float(timings(response).get("predicted_per_second") or 0.0)
                    generations += 1
                    speeds.append(speed)
                except Exception:
                    errors += 1
        finally:
            http.close()
        alive = _alive(session.pid)
        try:
            log = deps.server.log(session.run_dir)
        except Exception:
            log = ""
    crash = bool(CRASH_RE.search(log)) or not alive
    verdict = "PASS" if generations == GENERATIONS and errors == 0 and not crash else "FAIL"
    write_raw(
        raw_dir,
        "soak.json",
        {
            "depth": depth,
            "head": head,
            "generations": generations,
            "errors": errors,
            "crash": crash,
            "speeds": speeds,
        },
    )
    print(
        f"SOAK depth={depth} head={head} generations={generations} "
        f"errors={errors} verdict={verdict}"
    )
    return 0


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False
