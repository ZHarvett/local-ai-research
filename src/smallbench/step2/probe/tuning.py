"""S2: the tuning probe, T-216's knobs in plan order with the stated metric and tie rule."""

from __future__ import annotations

import tomllib
from pathlib import Path

from ..preflight import PreflightError
from .base import (
    DEFAULT_SPEED_PROMPT,
    Deps,
    Refusal,
    cache_n,
    chat,
    chat_body,
    client,
    d21_sampling,
    effort_field,
    load_speed_prompt,
    prepare_config,
    run_token,
    safe_label,
    server_session,
    timings,
    utc_stamp,
    write_raw,
)

TOLERANCE = 0.02
EXPECTED_MINUTES = 20  # per candidate server start (the paging check runs two suites)
METRIC_KEYS = {
    "decode": "decode",
    "decode_paging": "decode_paging",
    "prefill": "prefill",
    "paging": "decode_paging",
    "start": "ok",
}


def load_plan(path: Path) -> dict:
    plan = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    if not plan.get("knobs"):
        raise Refusal(f"{path} has no [[knobs]]")
    return plan


def knob_candidates(knob: dict, plan: dict) -> list[dict]:
    lazy_flag = (plan.get("ple") or {}).get("lazy_mode_flag", "")
    return [
        candidate
        for candidate in knob.get("candidates", [])
        if not candidate.get("requires_lazy") or lazy_flag
    ]


def apply_choice(current: dict, candidate: dict) -> dict:
    out = dict(current)
    for key in candidate.get("unset", []):
        out[key] = None
    out.update(candidate.get("set") or {})
    return out


def choose_best(knob: dict, results: list[tuple[str, dict | None]]) -> str | None:
    """The stated metric; ties within 2% go to the candidate closest to the default."""
    ok = [(name, metrics) for name, metrics in results if metrics and metrics.get("ok")]
    if not ok:
        return None
    if knob.get("rule") == "within_2pct_largest":
        max_swap = float(knob.get("max_swap_mib", 256))
        kept = [(n, m) for n, m in ok if m["swap_growth_mib"] <= max_swap]
        if not kept:
            return None
        best = max(m["decode_paging"] for _, m in kept)
        near = [(n, m) for n, m in kept if m["decode_paging"] >= best * (1 - TOLERANCE)]
        return max(near, key=lambda item: _as_number(item[0]))[0]
    key = METRIC_KEYS[knob["metric"]]
    if key == "ok":
        return ok[0][0]
    direction = knob.get("direction", "max")
    values = [float(metrics[key]) for _, metrics in ok]
    best = max(values) if direction == "max" else min(values)
    near = [(n, m) for n, m in ok if abs(float(m[key]) - best) <= abs(best) * TOLERANCE]
    default = knob.get("default")
    for name, _ in near:
        if name == default:
            return name
    return near[0][0]


def _as_number(value: str) -> float:
    try:
        return float(value)
    except ValueError:
        return 0.0


def measure_candidate(
    deps: Deps,
    base_config: Path,
    choice: dict,
    kind: str,
    raw_dir: Path,
    label: str,
    *,
    need_paging: bool = True,
) -> dict:
    """One candidate: decode, prefill, 64K VRAM and the paging check.

    A candidate that cannot start (for example an expert cache that does not fit) is recorded
    as ok=False so the scan can step down; a Refusal (the budget) or a PreflightError (the GPU
    lock, the gates) stops the probe.
    """
    safe = safe_label(label)
    try:
        with server_session(
            deps,
            tool=safe,
            config_path=base_config,
            kind=kind,
            raw_dir=raw_dir,
            expected_minutes=EXPECTED_MINUTES,
            overrides=choice or None,
            run_id=f"probe-{safe}-{run_token()}",
        ) as session:
            sampling = d21_sampling(deps)
            effort = effort_field(deps)
            prompt = load_speed_prompt(DEFAULT_SPEED_PROMPT)
            http = client(session.base_url)
            try:
                decode = chat(
                    http,
                    chat_body(
                        [{"role": "user", "content": prompt}],
                        sampling=sampling,
                        effort_field=effort,
                        max_tokens=256,
                    ),
                )
                base_text = prompt[:4000]
                warm = _text_of_tokens(http, base_text, 24576)
                deep = _text_of_tokens(http, base_text, 32768)
                chat(
                    http,
                    chat_body(
                        [{"role": "user", "content": warm}],
                        sampling=sampling,
                        effort_field=effort,
                        max_tokens=1,
                        cache_prompt=True,
                    ),
                )
                prefill = chat(
                    http,
                    chat_body(
                        [{"role": "user", "content": deep}],
                        sampling=sampling,
                        effort_field=effort,
                        max_tokens=1,
                        cache_prompt=True,
                    ),
                )
                context = _context(deps, base_config)
                whole = _text_of_tokens(http, base_text, context - 256)
                peak, min_free, _ = deps.vram.run(
                    lambda: chat(
                        http,
                        chat_body(
                            [{"role": "user", "content": whole}],
                            sampling=sampling,
                            effort_field=effort,
                            max_tokens=1,
                        ),
                    )
                )
                paging = (
                    deps.paging(deps, session, sampling, effort)
                    if need_paging
                    else {"decode_paging": 0.0, "swap_growth_mib": 0.0, "major_faults": 0}
                )
            finally:
                http.close()
    except (Refusal, PreflightError):
        raise
    except Exception as e:  # a candidate that fails is skipped, not fatal
        write_raw(raw_dir, f"{safe}.json", {"choice": choice, "ok": False, "error": str(e)})
        return {"ok": False, "error": str(e)}
    metrics = {
        "ok": True,
        "decode": float(timings(decode).get("predicted_per_second") or 0.0),
        "prefill": float(timings(prefill).get("prompt_per_second") or 0.0),
        # the 8,192-token depth is approximate (whole speed-prompt copies); record the actuals
        "prefill_prompt_n": int(timings(prefill).get("prompt_n") or 0),
        "prefill_cache_n": cache_n(prefill),
        "peak_vram_mib": peak,
        "min_free_mib": min_free,
        "paging_decode": float(paging.get("decode_paging") or 0.0),
        "decode_paging": float(paging.get("decode_paging") or 0.0),
        "swap_growth_mib": float(paging.get("swap_growth_mib") or 0.0),
        "major_faults": int(paging.get("major_faults") or 0),
        "context": _context(deps, base_config),
    }
    write_raw(raw_dir, f"{safe}.json", {"choice": choice, "metrics": metrics})
    return metrics


def _context(deps: Deps, config_path: Path) -> int:
    config = tomllib.loads(Path(config_path).read_text(encoding="utf-8"))
    return int(config.get("context") or 65536)


def _text_of_tokens(http, base: str, wanted: int) -> str:
    text = base
    while True:
        count = _tokenize(http, text)
        if count >= wanted:
            return text
        text += "\n" + base
        if len(text) > 8_000_000:
            raise Refusal(f"cannot build a {wanted}-token prompt")


def _tokenize(http, text: str) -> int:
    response = http.post("/tokenize", json={"content": text})
    response.raise_for_status()
    data = response.json()
    tokens = data.get("tokens")
    return len(tokens) if isinstance(tokens, list) else int(data.get("n_tokens") or 0)


def _scan(
    knob: dict,
    deps: Deps,
    base_config: Path,
    current: dict,
    kind: str,
    raw_dir: Path,
    measure,
) -> tuple[int | None, list[tuple[int, dict]]]:
    scan = knob["scan"]
    step = int(scan["step_mib"])
    values = list(range(int(scan["min_mib"]), int(scan["max_mib"]) + step, step))
    min_free = int(scan["min_free_mib"])
    results: list[tuple[int, dict]] = []
    known: dict[int, bool] = {}

    def fitting(value: int) -> bool:
        if value in known:
            return known[value]
        label = f"{knob['name']}-{value}"
        choice = {**current, "moe_cache_mib": value}
        metrics = measure(deps, base_config, choice, kind, raw_dir, label)
        results.append((value, metrics))
        known[value] = bool(metrics.get("ok")) and metrics.get("min_free_mib", 0) >= min_free
        return known[value]

    if fitting(values[-1]):
        return values[-1], results
    if not fitting(values[0]):
        return None, results
    lo, hi = 0, len(values) - 1
    while lo < hi:
        mid = (lo + hi + 1) // 2
        if fitting(values[mid]):
            lo = mid
        else:
            hi = mid - 1
    return values[lo], results


def recheck_headroom(
    knob: dict,
    deps: Deps,
    base_config: Path,
    current: dict,
    kind: str,
    raw_dir: Path,
    measure,
) -> int:
    """Lower the expert cache in 256 MiB steps until 512 MiB stays free at full 64K."""
    scan = knob["scan"]
    value = int(current.get("moe_cache_mib", scan["max_mib"]))
    value -= value % int(scan["step_mib"])
    while value >= int(scan["min_mib"]):
        choice = {**current, "moe_cache_mib": value}
        metrics = measure(
            deps, base_config, choice, kind, raw_dir, f"{knob['name']}-recheck-{value}"
        )
        if metrics.get("ok") and metrics.get("min_free_mib", 0) >= int(scan["min_free_mib"]):
            return value
        value -= int(scan["step_mib"])
    raise Refusal(
        f"expert cache does not fit 64K with {scan['min_free_mib']} MiB free", escalate=True
    )


def run_probe(
    *,
    plan_path: Path,
    out: Path,
    kind: str,
    deps: Deps,
    server_config: Path,
    measure=None,
) -> int:
    plan = load_plan(plan_path)
    measure = measure or measure_candidate
    raw_dir = deps.raw_root / f"probe-{utc_stamp()}"
    current: dict = {}
    lines: list[tuple[str, str]] = []
    expert_knob = None
    for knob in plan["knobs"]:
        if "scan" in knob:
            expert_knob = knob
            value, results = _scan(knob, deps, server_config, current, kind, raw_dir, measure)
            if value is None:
                raise Refusal(
                    f"no expert cache fits 64K with {knob['scan']['min_free_mib']} MiB free",
                    escalate=True,
                )
            current["moe_cache_mib"] = value
            lines.append((knob["name"], str(value)))
            continue
        results = []
        candidates = knob_candidates(knob, plan)
        for candidate in candidates:
            if candidate.get("only_if_fail") and any(m and m.get("ok") for _, m in results):
                continue
            choice = apply_choice(current, candidate)
            metrics = measure(
                deps,
                server_config,
                choice,
                kind,
                raw_dir,
                f"{knob['name']}-{candidate['name']}",
            )
            results.append((candidate["name"], metrics))
        chosen_name = choose_best(knob, results)
        if chosen_name is None:
            raise Refusal(f"knob {knob['name']}: no candidate started", escalate=True)
        chosen = next(c for c in candidates if c["name"] == chosen_name)
        current = apply_choice(current, chosen)
        lines.append((knob["name"], chosen_name))
    if expert_knob is not None:
        final = recheck_headroom(expert_knob, deps, server_config, current, kind, raw_dir, measure)
        current["moe_cache_mib"] = final
        lines = [
            (name, str(final) if name == expert_knob["name"] else value) for name, value in lines
        ]
    prepare_config(server_config, current, out)
    write_raw(raw_dir, "probe.json", {"chosen": dict(current), "lines": lines})
    for name, value in lines:
        print(f"PROBE {name} chosen={value}")
    return 0
