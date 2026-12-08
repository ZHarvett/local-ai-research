from __future__ import annotations

import asyncio
import time

import pytest

from support import stack


@pytest.mark.slow
def test_silent_upstream_for_six_minutes_then_reply(tmp_path):
    """No read or total timeout upstream: 360 s of silence still delivers."""

    async def go():
        async with stack(tmp_path, silent_seconds=360.0) as (client, proxy, log):
            started = time.monotonic()
            async with client.get(proxy.make_url("/silent")) as response:
                assert response.status == 200
                assert await response.json() == {"ok": True}
            assert time.monotonic() - started >= 359.0
        assert len(log.read_text().splitlines()) == 1

    asyncio.run(go())
