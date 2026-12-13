"""The proxy server: forwarding, streaming, logging and request transforms."""

from __future__ import annotations

import asyncio
import copy
import json
import time
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from aiohttp import ClientError, ClientSession, ClientTimeout, web

from .policy import Policy, apply_policy
from .turns import canonical_json, request_kind, turn_class

SAMPLING_FIELDS = (
    "temperature",
    "top_p",
    "top_k",
    "min_p",
    "presence_penalty",
    "frequency_penalty",
    "repeat_penalty",
)
REQUEST_DROP = {
    "content-length",
    "transfer-encoding",
    "host",
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "upgrade",
    "expect",
}
RESPONSE_DROP = {
    "content-length",
    "transfer-encoding",
    "connection",
    "keep-alive",
    "proxy-authenticate",
    "proxy-authorization",
    "te",
    "trailers",
    "upgrade",
}
MAX_BODY = 64 * 1024 * 1024


@dataclass(frozen=True)
class ServeConfig:
    listen_host: str
    listen_port: int
    upstream: str
    mode: str
    log_path: Path
    policy: Policy | None = None
    reattach_reasoning: bool = False
    enforce_effort: str | None = None
    effort_field: str | None = None
    strip_sampling: bool = False


def assistant_fingerprint(content: Any, tool_calls: Any) -> str:
    if content == "":
        content = None
    return canonical_json({"content": content, "tool_calls": tool_calls or None})


class _State:
    def __init__(self, cfg: ServeConfig) -> None:
        self.cfg = cfg
        self.session: ClientSession | None = None
        self.log: Any = None
        self.lock = asyncio.Lock()
        self.reasoning: dict[str, str] = {}

    async def start(self, _app: web.Application) -> None:
        self.lock = asyncio.Lock()
        self.session = ClientSession(
            timeout=ClientTimeout(total=None, connect=10.0, sock_connect=10.0, sock_read=None),
            auto_decompress=False,
        )
        self.cfg.log_path.parent.mkdir(parents=True, exist_ok=True)
        self.log = self.cfg.log_path.open("a", encoding="utf-8")

    async def stop(self, _app: web.Application) -> None:
        if self.log is not None:
            self.log.close()
        if self.session is not None:
            await self.session.close()

    async def write(self, record: dict[str, Any]) -> None:
        line = json.dumps(record, ensure_ascii=False)
        async with self.lock:
            self.log.write(line + "\n")
            self.log.flush()


STATE_KEY: web.AppKey[_State] = web.AppKey("effortctl", _State)


class _StreamObserver:
    """Reads SSE data lines, records deltas and accumulates the assistant reply."""

    def __init__(self) -> None:
        self.buf = b""
        self.data_lines: list[str] = []
        self.usage: Any = None
        self.timings: Any = None
        self.first_reasoning: float | None = None
        self.first_non_reasoning: float | None = None
        self.last_delta: float | None = None
        self.reasoning = ""
        self.content = ""
        self._tool_calls: dict[int, dict[str, Any]] = {}

    def feed(self, chunk: bytes) -> list[str]:
        self.buf += chunk
        out: list[str] = []
        while b"\n" in self.buf:
            line, self.buf = self.buf.split(b"\n", 1)
            line = line.rstrip(b"\r")
            if line.startswith(b"data:"):
                payload = line[5:]
                if payload.startswith(b" "):
                    payload = payload[1:]
                text = payload.decode("utf-8", "replace")
                self.data_lines.append(text)
                out.append(text)
        return out

    def observe(self, payload: str, now: float) -> None:
        if payload.strip() == "[DONE]":
            return
        try:
            obj = json.loads(payload)
        except ValueError:
            return
        if not isinstance(obj, dict):
            return
        if isinstance(obj.get("usage"), dict):
            self.usage = obj["usage"]
        if isinstance(obj.get("timings"), dict):
            self.timings = obj["timings"]
        choices = obj.get("choices")
        if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
            return
        delta = choices[0].get("delta")
        if not isinstance(delta, dict) or not delta:
            return
        self.last_delta = now
        reasoning = delta.get("reasoning_content") or delta.get("reasoning")
        if reasoning:
            self.reasoning += reasoning
            if self.first_reasoning is None:
                self.first_reasoning = now
        content = delta.get("content")
        if content:
            self.content += content
            if self.first_non_reasoning is None:
                self.first_non_reasoning = now
        tool_calls = delta.get("tool_calls")
        if tool_calls:
            if self.first_non_reasoning is None:
                self.first_non_reasoning = now
            self._merge_tool_calls(tool_calls)

    def _merge_tool_calls(self, chunks: Any) -> None:
        for tc in chunks if isinstance(chunks, list) else ():
            if not isinstance(tc, dict):
                continue
            index = tc.get("index", 0)
            slot = self._tool_calls.setdefault(
                index,
                {"id": "", "type": "function", "function": {"name": "", "arguments": ""}},
            )
            if tc.get("id"):
                slot["id"] = tc["id"]
            if tc.get("type"):
                slot["type"] = tc["type"]
            function = tc.get("function") or {}
            if function.get("name"):
                slot["function"]["name"] += function["name"]
            if function.get("arguments"):
                slot["function"]["arguments"] += function["arguments"]

    def tool_calls(self) -> list[dict[str, Any]]:
        return [self._tool_calls[key] for key in sorted(self._tool_calls)]


def _parse_json(raw: bytes) -> Any:
    try:
        return json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        return None


def _elapsed(start: float) -> float:
    return round(time.monotonic() - start, 6)


def _utc_iso() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _is_chat(path: str) -> bool:
    return path.split("?", 1)[0] in ("/v1/chat/completions", "/chat/completions")


def _forward_request_headers(headers: Any) -> dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower() not in REQUEST_DROP}


def _forward_response_headers(headers: Any) -> dict[str, str]:
    return {k: v for k, v in headers.items() if k.lower() not in RESPONSE_DROP}


def _reattach(body: dict[str, Any], state: _State) -> bool:
    messages = body.get("messages")
    if not isinstance(messages, list):
        return False
    changed = False
    for message in messages:
        if not isinstance(message, dict) or message.get("role") != "assistant":
            continue
        if message.get("reasoning_content") or message.get("reasoning"):
            continue
        key = assistant_fingerprint(message.get("content"), message.get("tool_calls"))
        reasoning = state.reasoning.get(key)
        if reasoning:
            message["reasoning_content"] = reasoning
            changed = True
    return changed


def _transform(
    raw: bytes,
    parsed: Any,
    cfg: ServeConfig,
    state: _State,
    kind: str | None,
    turn: str | None,
) -> tuple[bytes, dict[str, Any] | None]:
    if not isinstance(parsed, dict):
        return raw, None
    active = (
        cfg.strip_sampling
        or cfg.reattach_reasoning
        or (cfg.enforce_effort is not None and kind in ("main", "compaction"))
        or (cfg.mode == "policy" and cfg.policy is not None and turn is not None)
    )
    if not active:
        return raw, parsed
    body = copy.deepcopy(parsed)
    changed = False
    if cfg.strip_sampling:
        for field in SAMPLING_FIELDS:
            if field in body:
                del body[field]
                changed = True
    if cfg.reattach_reasoning:
        changed = _reattach(body, state) or changed
    if cfg.enforce_effort is not None and cfg.effort_field and kind in ("main", "compaction"):
        body[cfg.effort_field] = cfg.enforce_effort
        changed = True
    if cfg.mode == "policy" and cfg.policy is not None and turn is not None:
        changed = apply_policy(body, turn, cfg.policy) or changed
    if not changed:
        return raw, parsed
    sent = json.dumps(body, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return sent, body


def _remember(state: _State, observer: _StreamObserver) -> None:
    if not observer.reasoning:
        return
    key = assistant_fingerprint(observer.content or None, observer.tool_calls() or None)
    state.reasoning[key] = observer.reasoning


def _remember_body(state: _State, body: dict[str, Any]) -> None:
    choices = body.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return
    message = choices[0].get("message")
    if not isinstance(message, dict):
        return
    reasoning = message.get("reasoning_content") or message.get("reasoning")
    if not reasoning:
        return
    key = assistant_fingerprint(message.get("content"), message.get("tool_calls"))
    state.reasoning[key] = reasoning


async def _health(_request: web.Request) -> web.Response:
    return web.json_response({"ok": True})


async def _handle(request: web.Request) -> web.StreamResponse:
    state: _State = request.app[STATE_KEY]
    cfg = state.cfg
    start = time.monotonic()
    received = _utc_iso()
    request_id = uuid.uuid4().hex
    raw = await request.read()
    parsed = _parse_json(raw)

    kind = None
    turn = None
    if isinstance(parsed, dict) and _is_chat(request.raw_path):
        purpose = cfg.policy.compaction_purpose if cfg.policy is not None else "compaction"
        patterns = cfg.policy.error_res if cfg.policy is not None else ()
        kind = request_kind(parsed, purpose)
        turn = turn_class(parsed, purpose, patterns)

    sent, sent_body = _transform(raw, parsed, cfg, state, kind, turn)

    upstream_status: int | None = None
    response_body: Any = None
    usage: Any = None
    timings: Any = None
    first_upstream: float | None = None
    first_downstream: float | None = None
    first_reasoning: float | None = None
    first_non_reasoning: float | None = None
    last_delta: float | None = None
    client_disconnected = False

    t_send = _elapsed(start)
    url = cfg.upstream.rstrip("/") + request.raw_path
    try:
        assert state.session is not None
        async with state.session.request(
            request.method,
            url,
            headers=_forward_request_headers(request.headers),
            data=sent if sent else None,
        ) as upstream:
            upstream_status = upstream.status
            out_headers = _forward_response_headers(upstream.headers)
            if "text/event-stream" in upstream.headers.get("Content-Type", ""):
                result = web.StreamResponse(status=upstream.status, headers=out_headers)
                observer = _StreamObserver()
                # Only a failed downstream write is a client disconnect; an upstream read
                # failure stays in the outer handler and is still a 502.
                try:
                    await result.prepare(request)
                except (ClientError, OSError):
                    client_disconnected = True
                if not client_disconnected:
                    async for chunk in upstream.content.iter_any():
                        now = _elapsed(start)
                        if first_upstream is None:
                            first_upstream = now
                        try:
                            await result.write(chunk)
                        except (ClientError, OSError):
                            client_disconnected = True
                            break
                        if first_downstream is None:
                            first_downstream = _elapsed(start)
                        for payload in observer.feed(chunk):
                            observer.observe(payload, _elapsed(start))
                    if not client_disconnected:
                        try:
                            await result.write_eof()
                            if first_downstream is None:
                                first_downstream = _elapsed(start)
                        except (ClientError, OSError):
                            client_disconnected = True
                response_body = observer.data_lines
                usage = observer.usage
                timings = observer.timings
                first_reasoning = observer.first_reasoning
                first_non_reasoning = observer.first_non_reasoning
                last_delta = observer.last_delta
                _remember(state, observer)
            else:
                body = await upstream.read()
                first_upstream = _elapsed(start)
                response_body = _parse_json(body)
                if response_body is None:
                    response_body = body.decode("utf-8", "replace")
                if isinstance(response_body, dict):
                    usage = response_body.get("usage")
                    timings = response_body.get("timings")
                    _remember_body(state, response_body)
                first_downstream = _elapsed(start)
                result = web.Response(body=body, status=upstream.status, headers=out_headers)
    except (ClientError, OSError) as exc:
        upstream_status = 502
        response_body = f"upstream error: {exc}"
        result = web.Response(status=502, text=response_body)

    effort_name = cfg.effort_field or (cfg.policy.effort_field if cfg.policy is not None else None)
    budget_name = cfg.policy.budget_field if cfg.policy is not None else None
    sent_fields = sent_body if isinstance(sent_body, dict) else {}
    record = {
        "request_id": request_id,
        "received_utc": received,
        "end_utc": _utc_iso(),
        "mode": cfg.mode,
        "method": request.method,
        "path": request.raw_path,
        "kind": kind,
        "turn_class": turn,
        "t_upstream_send": t_send,
        "t_upstream_first_byte": first_upstream,
        "t_downstream_first_byte": first_downstream,
        "t_first_reasoning_delta": first_reasoning,
        "t_first_non_reasoning_delta": first_non_reasoning,
        "t_last_delta": last_delta,
        "t_end": _elapsed(start),
        "upstream_status": upstream_status,
        "client_disconnected": client_disconnected,
        "usage": usage,
        "timings": timings,
        "effort_field": effort_name,
        "effort": sent_fields.get(effort_name) if effort_name else None,
        "budget_field": budget_name,
        "budget": sent_fields.get(budget_name) if budget_name else None,
        "request_body": parsed if parsed is not None else raw.decode("utf-8", "replace"),
        "response_body": response_body,
    }
    await state.write(record)
    return result


def create_app(cfg: ServeConfig) -> web.Application:
    app = web.Application(client_max_size=MAX_BODY)
    state = _State(cfg)
    app[STATE_KEY] = state
    app.on_startup.append(state.start)
    app.on_cleanup.append(state.stop)
    app.router.add_get("/effortctl/health", _health)
    app.router.add_route("*", "/{tail:.*}", _handle)
    return app
