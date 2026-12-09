"""Proxy overhead: 20 identical short requests direct and through a pass-through proxy."""

from __future__ import annotations

import time
from pathlib import Path

from .base import (
    Deps,
    Refusal,
    chat,
    chat_body,
    client,
    d21_sampling,
    effort_field,
    median,
    percentile,
    server_session,
    utc_stamp,
    write_raw,
)

SAMPLES = 20
EXPECTED_MINUTES = 8


def run(*, server_config: Path, kind: str, deps: Deps) -> int:
    policy = deps.root / "effortctl/policies/passthrough.toml"
    if not policy.exists():
        raise Refusal(f"missing {policy}")
    effort = effort_field(deps)
    raw_dir = deps.raw_root / f"overhead-{utc_stamp()}"
    body = chat_body(
        [{"role": "user", "content": "Reply with the word ok."}],
        sampling=d21_sampling(deps),
        effort_field=effort,
        level="high",
        max_tokens=16,
    )
    with server_session(
        deps,
        tool="overhead",
        config_path=server_config,
        kind=kind,
        raw_dir=raw_dir,
        expected_minutes=EXPECTED_MINUTES,
    ) as session:
        proxy_port = session.port + 1  # explicit: one port above the server's explicit port
        info = deps.proxy.start(
            listen_port=proxy_port,
            upstream=session.base_url,
            mode="passthrough",
            policy=policy,
            log_path=raw_dir / "proxy.jsonl",
        )
        if not info:
            raise Refusal("the pass-through proxy did not start")
        direct = client(session.base_url)
        proxied = client(f"http://127.0.0.1:{proxy_port}")
        try:
            chat(direct, body)  # one warm-up each
            chat(proxied, body)
            overheads = []
            for _ in range(SAMPLES):
                start = time.perf_counter()
                chat(direct, body)
                direct_ms = (time.perf_counter() - start) * 1000.0
                start = time.perf_counter()
                chat(proxied, body)
                proxied_ms = (time.perf_counter() - start) * 1000.0
                overheads.append(proxied_ms - direct_ms)
        finally:
            direct.close()
            proxied.close()
            deps.proxy.stop()
    write_raw(raw_dir, "overhead.json", {"overheads_ms": overheads})
    print(
        f"OVERHEAD median_ms={median(overheads):.1f} "
        f"p95_ms={percentile(overheads, 0.95):.1f} n={len(overheads)}"
    )
    return 0
