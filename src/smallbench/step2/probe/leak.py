"""The leak check: two conversations' canaries alternated 5 times with the prompt cache on."""

from __future__ import annotations

from pathlib import Path

from .base import (
    Deps,
    cache_n,
    chat,
    chat_body,
    client,
    content,
    d21_sampling,
    effort_field,
    read_config,
    server_session,
    utc_stamp,
    write_raw,
)

ALTERNATIONS = 5
EXPECTED_MINUTES = 8
CANARY_A = "CANARY-ALPHA-7f3c9d"
CANARY_B = "CANARY-BRAVO-2b8e40"


def _system(name: str, canary: str) -> dict:
    return {
        "role": "system",
        "content": (
            f"You are conversation {name}. End every reply with the exact token {canary}. "
            "Never repeat any other conversation's token."
        ),
    }


def run(*, server_config: Path, kind: str, deps: Deps) -> int:
    config = read_config(server_config)
    overrides = {}
    if int(config.get("cache_ram") or 0) <= 0:
        overrides["cache_ram"] = 2048  # the RAM prompt cache must be on
    effort = effort_field(deps)
    raw_dir = deps.raw_root / f"leak-{utc_stamp()}"
    conversations = {
        "A": {"canary": CANARY_A, "messages": [_system("A", CANARY_A)]},
        "B": {"canary": CANARY_B, "messages": [_system("B", CANARY_B)]},
    }
    other = {"A": CANARY_B, "B": CANARY_A}
    leaks = 0
    restores = 0
    reused = 0
    requests = []
    with server_session(
        deps,
        tool="leak-check",
        config_path=server_config,
        kind=kind,
        raw_dir=raw_dir,
        expected_minutes=EXPECTED_MINUTES,
        overrides=overrides or None,
    ) as session:
        http = client(session.base_url)
        try:
            for turn in range(1, ALTERNATIONS + 1):
                for name in ("A", "B"):
                    state = conversations[name]
                    state["messages"].append(
                        {"role": "user", "content": f"Turn {turn}: say hello and your token."}
                    )
                    body = chat_body(
                        state["messages"],
                        sampling=d21_sampling(deps),
                        effort_field=effort,
                        level="high",
                        max_tokens=64,
                        cache_prompt=True,
                        temperature=0,
                    )
                    response = chat(http, body)
                    reply = content(response)
                    state["messages"].append({"role": "assistant", "content": reply})
                    if other[name] in reply:
                        leaks += 1
                    if turn >= 2:
                        restores += 1
                        if cache_n(response) > 0:
                            reused += 1
                    requests.append(
                        {
                            "conversation": name,
                            "turn": turn,
                            "cache_n": cache_n(response),
                            "leak": other[name] in reply,
                        }
                    )
        finally:
            http.close()
    verdict = "PASS" if leaks == 0 and reused == restores else "FAIL"
    write_raw(
        raw_dir,
        "leak.json",
        {"leaks": leaks, "restores": restores, "reused": reused, "requests": requests},
    )
    print(
        f"LEAK alternations={ALTERNATIONS} leaks={leaks} "
        f"restores_reused={reused}/{restores} verdict={verdict}"
    )
    return 0
