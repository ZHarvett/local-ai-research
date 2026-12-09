"""Fixed corpus from the T-213 s2-scout proxy logs (T-230 S2).

The two pieces are the last main request of each scout run, rendered by the running
baseline server's /apply-template and cut to 16,384 tokens by /tokenize. A rendered
request shorter than 16,384 tokens has the run's replies appended in order. Standard
library only.
"""

from __future__ import annotations

import hashlib
import json
import pathlib
import urllib.request

PIECE_TOKENS = 16_384


def proxy_records(path: str | pathlib.Path) -> list[dict]:
    text = pathlib.Path(path).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


def chat_requests(records: list[dict]) -> list[dict]:
    return [
        r for r in records if r.get("method") == "POST" and r.get("path") == "/v1/chat/completions"
    ]


def last_main_request(records: list[dict]) -> dict:
    mains = [r for r in chat_requests(records) if r.get("kind") == "main"]
    if not mains:
        raise ValueError("no main request in the proxy log")
    return mains[-1]


def reply_texts(records: list[dict]) -> list[str]:
    """Assistant content of every chat reply in request order (reasoning excluded)."""
    out: list[str] = []
    for rec in chat_requests(records):
        parts: list[str] = []
        for chunk in rec.get("response_body") or []:
            try:
                data = json.loads(chunk) if isinstance(chunk, str) else chunk
            except (json.JSONDecodeError, TypeError):
                continue
            choices = data.get("choices") or []
            if not choices:
                continue
            delta = choices[0].get("delta") or {}
            if delta.get("content"):
                parts.append(delta["content"])
        if parts:
            out.append("".join(parts))
    return out


def corpus_text(pieces: list[str]) -> str:
    return "\n\n".join(piece.strip() for piece in pieces if piece.strip()) + "\n"


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def post_json(base: str, path: str, payload: dict, timeout: float = 600) -> dict:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        base + path, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read())


def tokenize(base: str, text: str) -> list[int]:
    return post_json(base, "/tokenize", {"content": text, "add_special": False})["tokens"]


def detokenize(base: str, tokens: list[int]) -> str:
    return post_json(base, "/detokenize", {"tokens": tokens})["content"]


def piece_from_request(
    base: str, request_body: dict, replies: list[str], limit: int = PIECE_TOKENS
) -> str:
    """Render one request and cut it to `limit` tokens, appending replies if short."""
    prompt = post_json(base, "/apply-template", request_body)["prompt"]
    tokens = tokenize(base, prompt)[:limit]
    if len(tokens) < limit:
        for reply in replies:
            tokens.extend(tokenize(base, "\n" + reply))
            if len(tokens) >= limit:
                break
        tokens = tokens[:limit]
    return detokenize(base, tokens)


def build_corpus(base: str, proxy_paths: list[str], out_path: str | pathlib.Path) -> dict:
    """Write the corpus and return {sha256, chars, pieces}."""
    pieces = []
    details = []
    for path in proxy_paths:
        records = proxy_records(path)
        request = last_main_request(records)
        piece = piece_from_request(base, request["request_body"], reply_texts(records))
        pieces.append(piece)
        details.append(
            {
                "proxy": str(path),
                "request_id": request.get("request_id"),
                "to_tokens": len(tokenize(base, piece)),
            }
        )
    text = corpus_text(pieces)
    out = pathlib.Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    return {
        "sha256": sha256_text(text),
        "chars": len(text),
        "tokens": sum(item["to_tokens"] for item in details),
        "pieces": details,
    }
