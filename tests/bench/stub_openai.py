"""A standard-library OpenAI-compatible stub (T-109 S2): the interface dsh uses.

Serves POST /v1/chat/completions from a scripted list of replies, streaming (SSE) when the
request asks for it and a single JSON body otherwise, each reply carrying `usage`. A reply may
be a tool call in the form dsh uses (an OpenAI `tool_calls` array whose function name is one of
dsh's own tools, e.g. bash, with a JSON-string arguments object). GET /v1/models is served too.
Once the script is exhausted the default reply (a plain "stop" text) is served, so an agent
always terminates. Everything the stub saw is kept in memory only, never written (R19).
"""

from __future__ import annotations

import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

MODEL = "stub-model"


def reply(content: str, *, prompt: int, completion: int, cached: int = 0, tool_calls=None) -> dict:
    """One scripted reply; the usage fields are the stub's own numbers."""
    return {
        "content": content,
        "tool_calls": tool_calls or [],
        "finish_reason": "tool_calls" if tool_calls else "stop",
        "usage": {
            "prompt_tokens": prompt,
            "completion_tokens": completion,
            "total_tokens": prompt + completion,
            "prompt_tokens_details": {"cached_tokens": cached},
        },
    }


def tool_call(name: str, arguments: dict) -> dict:
    return {"name": name, "arguments": arguments}


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"  # close-delimited, as an SSE stream must be

    def log_message(self, *args) -> None:
        pass

    def _send(self, code: int, body: bytes, content_type: str) -> None:
        self.send_response(code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:
        if self.path == "/v1/models":
            self._send(
                200,
                json.dumps({"object": "list", "data": [{"id": MODEL, "object": "model"}]}).encode(),
                "application/json",
            )
        else:
            self._send(404, b'{"error": {"message": "not found"}}', "application/json")

    def do_POST(self) -> None:
        length = int(self.headers.get("Content-Length") or 0)
        request = json.loads(self.rfile.read(length) or b"{}")
        if self.path != "/v1/chat/completions":
            self._send(404, b'{"error": {"message": "not found"}}', "application/json")
            return
        stub: StubOpenAI = self.server.stub
        scripted = stub.take(request)
        message = {"role": "assistant", "content": scripted["content"]}
        if scripted["tool_calls"]:
            message["tool_calls"] = [
                {
                    "id": f"call_{stub.calls}",
                    "type": "function",
                    "function": {
                        "name": tc["name"],
                        "arguments": json.dumps(tc["arguments"]),
                    },
                }
                for tc in scripted["tool_calls"]
            ]
        stub.served.append(
            {
                "authorization": self.headers.get("Authorization"),
                "model": request.get("model"),
                "stream": bool(request.get("stream")),
                "usage": scripted["usage"],
                "tools": [t.get("function", {}).get("name") for t in request.get("tools") or []],
            }
        )
        if request.get("stream"):
            self._stream(scripted, message, request.get("model"))
        else:
            body = {
                "id": f"chatcmpl-stub-{stub.calls}",
                "object": "chat.completion",
                "created": 0,
                "model": request.get("model"),
                "choices": [
                    {"index": 0, "message": message, "finish_reason": scripted["finish_reason"]}
                ],
                "usage": scripted["usage"],
            }
            self._send(200, json.dumps(body).encode(), "application/json")

    def _stream(self, scripted: dict, message: dict, model) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        base = {"id": f"chatcmpl-stub-{self.server.stub.calls}", "object": "chat.completion.chunk"}

        def chunk(delta: dict, finish=None, usage=None) -> None:
            body = dict(
                base, model=model, choices=[{"index": 0, "delta": delta, "finish_reason": finish}]
            )
            if usage is not None:
                body["choices"] = []
                body["usage"] = usage
            self.wfile.write(f"data: {json.dumps(body)}\n\n".encode())

        chunk({"role": "assistant", "content": ""})
        text = scripted["content"]
        for i in range(0, len(text), 16):  # several deltas: the reply really is streamed
            chunk({"content": text[i : i + 16]})
        for i, tc in enumerate(message.get("tool_calls") or []):
            chunk(
                {
                    "tool_calls": [
                        {
                            "index": i,
                            "id": tc["id"],
                            "type": "function",
                            "function": {"name": tc["function"]["name"], "arguments": ""},
                        }
                    ]
                }
            )
            chunk(
                {
                    "tool_calls": [
                        {"index": i, "function": {"arguments": tc["function"]["arguments"]}}
                    ]
                }
            )
        chunk({}, finish=scripted["finish_reason"])
        # the stub always ends with a usage chunk (OpenAI sends it on stream_options.include_usage)
        chunk({}, usage=scripted["usage"])
        self.wfile.write(b"data: [DONE]\n\n")


class StubOpenAI:
    """Run with `with StubOpenAI([...]) as stub:`; stub.base_url is the endpoint TOML's base_url."""

    def __init__(self, replies: list[dict], *, default: dict | None = None):
        self.script = list(replies)
        self.default = (
            default if default is not None else reply("Stub run complete.", prompt=7, completion=3)
        )
        self.served: list[dict] = []
        self.calls = 0
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.httpd.stub = self
        self.thread = threading.Thread(target=self.httpd.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        return f"http://127.0.0.1:{self.httpd.server_address[1]}/v1"

    def take(self, request: dict) -> dict:
        self.calls += 1
        # dsh's auxiliary (title) request carries no tools (smallpc.requests' dsh rule): it gets
        # the plain reply, so a scripted tool call always reaches the main loop
        if self.script and self.script[0]["tool_calls"] and not request.get("tools"):
            return self.default
        return self.script.pop(0) if self.script else self.default

    def usage_totals(self) -> dict:
        """What the record must show: new prompt tokens, completion tokens, cached tokens."""
        return {
            "steps": len(self.served),
            "input_tokens": sum(
                r["usage"]["prompt_tokens"] - r["usage"]["prompt_tokens_details"]["cached_tokens"]
                for r in self.served
            ),
            "output_tokens": sum(r["usage"]["completion_tokens"] for r in self.served),
            "cache_read_tokens": sum(
                r["usage"]["prompt_tokens_details"]["cached_tokens"] for r in self.served
            ),
        }

    def __enter__(self) -> StubOpenAI:
        self.thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self.httpd.shutdown()
        self.httpd.server_close()
        self.thread.join(timeout=5)
