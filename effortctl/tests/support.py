"""Shared test helpers: a stub upstream, a proxy and a log reader."""

from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from aiohttp import ClientSession, ClientTimeout, web
from aiohttp.test_utils import TestServer

from effortctl.policy import Policy, load_policy
from effortctl.proxy import ServeConfig, create_app

NONSTREAM_BODY = (
    b'{"choices":[{"message":{"role":"assistant","content":"answer",'
    b'"reasoning_content":"R1"}}],'
    b'"usage":{"prompt_tokens":10,"completion_tokens":2,"total_tokens":12,'
    b'"prompt_tokens_details":{"cached_tokens":1234}},'
    b'"timings":{"prompt_n":10,"cache_n":1234,"predicted_n":2,'
    b'"prompt_ms":1.5,"predicted_ms":2.5}}'
)

STREAM_CHUNKS = [
    b'data: {"choices":[{"delta":{"role":"assistant","reasoning_content":"think "}}]}\n\n',
    b'data: {"choices":[{"delta":{"reasoning_content":"hard"}}]}\n\n',
    b'data: {"choices":[{"delta":{"content":"Hello"}}]}\n\n',
    b'data: {"choices":[{"delta":{"content":" world"}}],"timings":'
    b'{"prompt_n":10,"cache_n":1234,"predicted_n":2,"prompt_ms":1.5,'
    b'"predicted_ms":2.5}}\n\n',
    b'data: {"choices":[],"usage":{"prompt_tokens":10,"completion_tokens":2,'
    b'"total_tokens":12,"prompt_tokens_details":{"cached_tokens":1234}}}\n\n',
    b"data: [DONE]\n\n",
]
STREAM_BYTES = b"".join(STREAM_CHUNKS)


def stub_app(delay: float = 0.0, silent_seconds: float = 0.0) -> web.Application:
    async def chat(request: web.Request) -> web.StreamResponse:
        body = await request.json()
        if request.query.get("echo"):
            return web.json_response(body)
        if body.get("stream"):
            response = web.StreamResponse(headers={"Content-Type": "text/event-stream"})
            await response.prepare(request)
            for chunk in STREAM_CHUNKS:
                await response.write(chunk)
                if delay:
                    await asyncio.sleep(delay)
            await response.write_eof()
            return response
        return web.Response(body=NONSTREAM_BODY, content_type="application/json")

    async def echo(request: web.Request) -> web.Response:
        return web.Response(body=await request.read(), content_type="application/octet-stream")

    async def plain(_request: web.Request) -> web.Response:
        return web.json_response({"ok": True})

    async def silent(_request: web.Request) -> web.Response:
        await asyncio.sleep(silent_seconds)
        return web.json_response({"ok": True})

    app = web.Application()
    app.router.add_post("/v1/chat/completions", chat)
    app.router.add_post("/echo", echo)
    app.router.add_get("/plain", plain)
    app.router.add_get("/silent", silent)
    return app


def sample_policy() -> Policy:
    return load_policy(Path(__file__).parent.parent / "policies" / "example.toml")


@asynccontextmanager
async def stack(
    tmp_path: Path,
    *,
    policy: Policy | None = None,
    mode: str = "passthrough",
    delay: float = 0.0,
    silent_seconds: float = 0.0,
    **kwargs: Any,
):
    stub = TestServer(stub_app(delay=delay, silent_seconds=silent_seconds))
    await stub.start_server()
    cfg = ServeConfig(
        listen_host="127.0.0.1",
        listen_port=0,
        upstream=str(stub.make_url("")).rstrip("/"),
        mode=mode,
        log_path=tmp_path / "proxy.jsonl",
        policy=policy,
        **kwargs,
    )
    proxy = TestServer(create_app(cfg))
    await proxy.start_server()
    client = ClientSession(timeout=ClientTimeout(total=None))
    try:
        yield client, proxy, cfg.log_path
    finally:
        await client.close()
        await proxy.close()
        await stub.close()


def read_log(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines()]
