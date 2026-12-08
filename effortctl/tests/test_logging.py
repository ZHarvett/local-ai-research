from __future__ import annotations

import asyncio

from support import NONSTREAM_BODY, STREAM_CHUNKS, read_log, stack

REQUIRED = {
    "request_id",
    "received_utc",
    "end_utc",
    "mode",
    "method",
    "path",
    "kind",
    "turn_class",
    "t_upstream_send",
    "t_upstream_first_byte",
    "t_downstream_first_byte",
    "t_first_reasoning_delta",
    "t_first_non_reasoning_delta",
    "t_last_delta",
    "t_end",
    "upstream_status",
    "usage",
    "timings",
    "effort_field",
    "effort",
    "budget_field",
    "budget",
    "request_body",
    "response_body",
}


def run(coro):
    return asyncio.run(coro)


def test_log_schema_and_stream_timings(tmp_path):
    async def go():
        body = {"model": "m", "messages": [{"role": "user", "content": "hi"}], "stream": True}
        async with (
            stack(tmp_path, delay=0.03) as (client, proxy, log),
            client.post(proxy.make_url("/v1/chat/completions"), json=body) as response,
        ):
            await response.read()
        records = read_log(log)
        assert len(records) == 1
        record = records[0]
        assert set(record) >= REQUIRED
        assert record["mode"] == "passthrough"
        assert record["method"] == "POST"
        assert record["path"] == "/v1/chat/completions"
        assert record["kind"] == "main"
        assert record["turn_class"] == "first"
        assert record["upstream_status"] == 200
        assert record["request_body"] == body
        assert record["response_body"] == [
            chunk.decode().removeprefix("data: ").strip() for chunk in STREAM_CHUNKS
        ]
        assert record["usage"]["prompt_tokens_details"]["cached_tokens"] == 1234
        assert record["timings"]["cache_n"] == 1234
        first_reasoning = record["t_first_reasoning_delta"]
        first_other = record["t_first_non_reasoning_delta"]
        last = record["t_last_delta"]
        assert first_reasoning is not None and first_other is not None and last is not None
        assert first_reasoning < first_other <= last
        assert record["t_upstream_first_byte"] <= record["t_downstream_first_byte"]

    run(go())


def test_usage_and_timings_nonstream(tmp_path):
    async def go():
        body = {"model": "m", "messages": [{"role": "user", "content": "hi"}]}
        async with (
            stack(tmp_path) as (client, proxy, log),
            client.post(proxy.make_url("/v1/chat/completions"), json=body) as response,
        ):
            assert await response.read() == NONSTREAM_BODY
        record = read_log(log)[0]
        assert record["usage"]["prompt_tokens_details"]["cached_tokens"] == 1234
        assert record["timings"] == {
            "prompt_n": 10,
            "cache_n": 1234,
            "predicted_n": 2,
            "prompt_ms": 1.5,
            "predicted_ms": 2.5,
        }
        assert record["t_first_reasoning_delta"] is None
        assert record["t_last_delta"] is None

    run(go())


def test_authorization_never_logged(tmp_path):
    async def go():
        async with (
            stack(tmp_path) as (client, proxy, log),
            client.post(
                proxy.make_url("/echo"),
                data=b'{"x": 1}',
                headers={"Authorization": "Bearer secret-token-xyz"},
            ) as response,
        ):
            await response.read()
        text = log.read_text()
        assert "secret-token-xyz" not in text
        assert "authorization" not in text.lower()

    run(go())


def test_health_endpoint_is_local_and_unlogged(tmp_path):
    async def go():
        async with (
            stack(tmp_path) as (client, proxy, log),
            client.get(proxy.make_url("/effortctl/health")) as response,
        ):
            assert response.status == 200
            assert await response.json() == {"ok": True}
        assert log.read_text() == ""

    run(go())
