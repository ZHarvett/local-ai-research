from __future__ import annotations

import asyncio
import json
from pathlib import Path

from aiohttp import ClientSession, ClientTimeout
from aiohttp.test_utils import TestServer
from aiohttp.web_runner import AppRunner, TCPSite

from effortctl.proxy import ServeConfig, create_app
from support import read_log, stub_app


def run(coro):
    return asyncio.run(coro)


async def _wait_for_log(path: Path, timeout: float = 5.0) -> list[dict]:
    loop = asyncio.get_running_loop()
    deadline = loop.time() + timeout
    while loop.time() < deadline:
        records = read_log(path)
        if records:
            return records
        await asyncio.sleep(0.05)
    return read_log(path)


async def _serve(cfg: ServeConfig) -> tuple[AppRunner, int]:
    # scripts/effortctl serve uses web.run_app, whose handler_cancellation is False; a
    # TestServer would force it True and cancel the handler before it can log (T-252).
    runner = AppRunner(create_app(cfg), handler_cancellation=False)
    await runner.setup()
    site = TCPSite(runner, cfg.listen_host, 0)
    await site.start()
    port = site._server.sockets[0].getsockname()[1]
    return runner, port


def test_client_closing_mid_stream_is_not_an_upstream_failure(tmp_path):
    async def go():
        stub = TestServer(stub_app(delay=0.05))
        await stub.start_server()
        log = tmp_path / "proxy.jsonl"
        runner, port = await _serve(
            ServeConfig(
                listen_host="127.0.0.1",
                listen_port=0,
                upstream=str(stub.make_url("")).rstrip("/"),
                mode="passthrough",
                log_path=log,
            )
        )
        try:
            body = {
                "model": "m",
                "messages": [{"role": "user", "content": "hi"}],
                "stream": True,
            }
            payload = json.dumps(body).encode()
            reader, writer = await asyncio.open_connection("127.0.0.1", port)
            writer.write(
                b"POST /v1/chat/completions HTTP/1.1\r\n"
                b"Host: localhost\r\n"
                b"Content-Type: application/json\r\n"
                b"Content-Length: " + str(len(payload)).encode() + b"\r\n\r\n" + payload
            )
            await writer.drain()
            first = await asyncio.wait_for(reader.read(1024), timeout=5)
            assert first.split(b"\r\n", 1)[0] == b"HTTP/1.1 200 OK"

            writer.transport.abort()  # the cap kills dsh mid-stream
            records = await _wait_for_log(log)
            assert len(records) == 1
            assert records[0]["upstream_status"] == 200
            assert records[0]["client_disconnected"] is True
            assert records[0]["response_body"] != (
                "upstream error: Cannot write to closing transport"
            )
        finally:
            await runner.cleanup()
            await stub.close()

    run(go())


def test_upstream_connection_failure_is_still_a_502(tmp_path):
    async def go():
        stub = TestServer(stub_app())
        await stub.start_server()
        upstream = str(stub.make_url("")).rstrip("/")
        await stub.close()
        cfg = ServeConfig(
            listen_host="127.0.0.1",
            listen_port=0,
            upstream=upstream,
            mode="passthrough",
            log_path=tmp_path / "proxy.jsonl",
        )
        runner, port = await _serve(cfg)
        client = ClientSession(timeout=ClientTimeout(total=10))
        try:
            body = {"model": "m", "messages": [{"role": "user", "content": "hi"}], "stream": True}
            url = f"http://127.0.0.1:{port}/v1/chat/completions"
            async with client.post(url, json=body) as response:
                assert response.status == 502
            records = read_log(cfg.log_path)
            assert records[-1]["upstream_status"] == 502
            assert records[-1]["client_disconnected"] is False
        finally:
            await client.close()
            await runner.cleanup()

    run(go())
