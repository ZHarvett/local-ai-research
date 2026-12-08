from __future__ import annotations

import asyncio

from support import NONSTREAM_BODY, STREAM_BYTES, stack


def run(coro):
    return asyncio.run(coro)


def test_echo_forwards_request_and_response_bytes(tmp_path):
    async def go():
        payload = b'{"a": 1,  "b": "caf\xc3\xa9"}\n'
        async with (
            stack(tmp_path) as (client, proxy, _log),
            client.post(
                proxy.make_url("/echo"), data=payload, headers={"Content-Type": "application/json"}
            ) as response,
        ):
            assert response.status == 200
            assert await response.read() == payload

    run(go())


def test_nonstream_chat_bytes_identical(tmp_path):
    async def go():
        body = {"model": "m", "messages": [{"role": "user", "content": "hi"}]}
        async with (
            stack(tmp_path) as (client, proxy, _log),
            client.post(proxy.make_url("/v1/chat/completions"), json=body) as response,
        ):
            assert response.status == 200
            assert await response.read() == NONSTREAM_BODY

    run(go())


def test_stream_bytes_identical(tmp_path):
    async def go():
        body = {"model": "m", "messages": [{"role": "user", "content": "hi"}], "stream": True}
        async with (
            stack(tmp_path) as (client, proxy, _log),
            client.post(proxy.make_url("/v1/chat/completions"), json=body) as response,
        ):
            assert response.status == 200
            assert await response.read() == STREAM_BYTES

    run(go())


def test_two_concurrent_requests(tmp_path):
    async def go():
        async with stack(tmp_path) as (client, proxy, log):
            payloads = [f'{{"n": {i}}}'.encode() for i in range(2)]

            async def one(payload):
                async with client.post(proxy.make_url("/echo"), data=payload) as response:
                    return await response.read()

            got = await asyncio.gather(*(one(p) for p in payloads))
            assert got == payloads
            assert len(log.read_text().splitlines()) == 2

    run(go())
