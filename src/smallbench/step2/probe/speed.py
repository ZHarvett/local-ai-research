"""R32 speed measurement: the median of 5 decode speeds on the fixed prompt."""

from __future__ import annotations

from pathlib import Path

from .base import (
    Deps,
    chat,
    chat_body,
    client,
    d21_sampling,
    effort_field,
    load_speed_prompt,
    median,
    server_session,
    timings,
    utc_stamp,
    write_raw,
)

EXPECTED_MINUTES = 8


def run(*, server_config: Path, prompt: Path, repeats: int, kind: str, deps: Deps) -> int:
    if repeats < 1:
        raise ValueError("--repeats must be at least 1")
    text = load_speed_prompt(prompt)
    sampling = d21_sampling(deps)
    effort = effort_field(deps)
    raw_dir = deps.raw_root / f"speed-{utc_stamp()}"
    body = chat_body(
        [{"role": "user", "content": text}],
        sampling=sampling,
        effort_field=effort,
        level="high",
        max_tokens=1024,
        cache_prompt=False,  # R32: no earlier prompt is reused
    )
    with server_session(
        deps,
        tool="speed",
        config_path=server_config,
        kind=kind,
        raw_dir=raw_dir,
        expected_minutes=EXPECTED_MINUTES,
    ) as session:
        http = client(session.base_url)
        try:
            chat(http, body)  # the one warm-up request
            responses = [chat(http, body) for _ in range(repeats)]
        finally:
            http.close()
    speeds = [float(timings(response).get("predicted_per_second") or 0.0) for response in responses]
    write_raw(
        raw_dir,
        "speed.json",
        {"prompt": str(prompt), "repeats": repeats, "speeds": speeds, "sampling": sampling},
    )
    print(f"SPEED median_tps={median(speeds):.1f} n={len(speeds)}")
    return 0
