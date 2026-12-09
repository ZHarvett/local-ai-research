"""R29: the 3-turn effort-switching test and the budget-field check."""

from __future__ import annotations

from pathlib import Path

from .base import (
    Deps,
    Refusal,
    apply_template,
    budget_field,
    cache_n,
    chat,
    chat_body,
    client,
    content,
    d21_sampling,
    effort_field,
    server_session,
    utc_stamp,
    write_raw,
)

SWITCH_TURNS = 3
MIN_CACHE_RATIO = 0.95
BUDGET_TEST = 2048
EXPECTED_MINUTES = 12
USERS = (
    "Write a Python function that returns the sum of a list of numbers. Code only.",
    "Add a docstring and a type hint to that function. Code only.",
    "Now make it handle an empty list. Code only.",
)
X_LEVELS = ("high", "low", "high")
Y_LEVELS = ("high", "high", "high")


def _ratio(test: int, control: int) -> float | None:
    """R29's X/Y; None is inconclusive: the control read no cache while the test did."""
    if control > 0:
        return test / control
    return 1.0 if test == 0 else None


def _need(ratio: float | None, turn: str) -> float:
    if ratio is None:
        raise Refusal(f"R29: the control read no cache on {turn}; the switch ratio is inconclusive")
    return ratio


def _conversation(
    http,
    deps: Deps,
    effort: str,
    levels: tuple[str, ...],
    *,
    replies: list[str] | None = None,
    budget_name: str | None = None,
    budget_value: int | None = None,
) -> tuple[list[dict], list[str]]:
    """One conversation; ``replies`` replays given assistant turns so both sides match."""
    messages = [{"role": "system", "content": "You are a careful Python programmer."}]
    turns = []
    generated = []
    for index, level in enumerate(levels):
        messages.append({"role": "user", "content": USERS[index]})
        body = chat_body(
            messages,
            sampling=d21_sampling(deps),
            effort_field=effort,
            level=level,
            max_tokens=128,
            cache_prompt=True,
            temperature=0,
            budget_field=budget_name,
            budget=budget_value,
        )
        response = chat(http, body)
        turns.append(
            {
                "prompt_n": int(response.get("timings", {}).get("prompt_n") or 0),
                "cache_n": cache_n(response),
            }
        )
        reply = content(response)
        generated.append(reply)
        messages.append({"role": "assistant", "content": replies[index] if replies else reply})
    return turns, generated


def run(*, server_config: Path, kind: str, deps: Deps) -> int:
    effort = effort_field(deps)
    field = budget_field(deps)
    raw_dir = deps.raw_root / f"switch-{utc_stamp()}"
    with server_session(
        deps,
        tool="switch-test",
        config_path=server_config,
        kind=kind,
        raw_dir=raw_dir,
        expected_minutes=EXPECTED_MINUTES,
    ) as session:
        http = client(session.base_url)
        try:
            # R29's "same messages": Y runs first and its assistant turns are replayed in X
            # and in the budget conversation, so only the effort level differs.
            y, replies = _conversation(http, deps, effort, Y_LEVELS)
            x, _ = _conversation(http, deps, effort, X_LEVELS, replies=replies)
            ratios = [
                _need(_ratio(x[i]["cache_n"], y[i]["cache_n"]), f"turn {i + 1}") for i in (1, 2)
            ]
            if field in ("", "none"):
                budget = {"name": "none", "prompt_identical": True, "ratio": 1.0, "ok": True}
            else:
                messages = [
                    {"role": "system", "content": "You are a careful Python programmer."},
                    {"role": "user", "content": USERS[0]},
                ]
                plain = apply_template(http, {"messages": messages})
                with_field = apply_template(http, {"messages": messages, field: BUDGET_TEST})
                z, _ = _conversation(
                    http,
                    deps,
                    effort,
                    Y_LEVELS,
                    replies=replies,
                    budget_name=field,
                    budget_value=BUDGET_TEST,
                )
                ratio = min(
                    _need(_ratio(z[i]["cache_n"], y[i]["cache_n"]), f"budget turn {i + 1}")
                    for i in (1, 2)
                )
                budget = {
                    "name": field,
                    "prompt_identical": plain == with_field,
                    "ratio": ratio,
                    "ok": plain == with_field and ratio >= MIN_CACHE_RATIO,
                }
        finally:
            http.close()
    verdict = "SAFE" if all(value >= MIN_CACHE_RATIO for value in ratios) else "UNSAFE"
    write_raw(
        raw_dir,
        "switch.json",
        {"x": x, "y": y, "ratios": ratios, "budget": budget},
    )
    print(f"SWITCH verdict={verdict} turn2={ratios[0]:.2f} turn3={ratios[1]:.2f}")
    print(
        f"BUDGET-FIELD name={budget['name']} "
        f"prompt_identical={'yes' if budget['prompt_identical'] else 'no'} "
        f"cache_ratio={budget['ratio']:.2f} verdict={'OK' if budget['ok'] else 'FAIL'}"
    )
    return 0
