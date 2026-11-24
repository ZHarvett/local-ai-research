"""The recording endpoint bridge (D20): the host half of the T-106 unix-socket bridge.

The container side is unchanged (smallpc.netbridge, the Step 0 dsh template's
http://127.0.0.1:<port>/v1). This half speaks HTTP instead of forwarding bytes: it injects
the real key from the environment (the container only ever sees the dummy DSH_LOCAL_API_KEY),
talks http or https to the endpoint, streams the reply back as it arrives, and records each
response's `usage` fields and wall time. No Authorization header is stored (R19).
"""

from __future__ import annotations

import http.client
import json
import socketserver
import threading
import time
from http.server import BaseHTTPRequestHandler
from pathlib import Path
from urllib.parse import urlparse

# Hop-by-hop headers, plus the ones the bridge sets itself.
_DROP_REQUEST = {
    "host",
    "authorization",
    "connection",
    "content-length",
    "accept-encoding",
    "transfer-encoding",
    "keep-alive",
    "proxy-connection",
    "te",
    "trailer",
    "upgrade",
}
_DROP_RESPONSE = {"transfer-encoding", "content-length", "connection", "content-encoding"}


def response_usage(body: bytes) -> dict | None:
    """The response's usage: the JSON body's, or the last non-null one in an SSE stream."""
    text = body.decode("utf-8", "replace").strip()
    if text.startswith("{"):
        try:
            obj = json.loads(text)
        except json.JSONDecodeError:
            return None
        return obj.get("usage") if isinstance(obj, dict) else None
    usage = None
    for line in text.splitlines():
        if not line.startswith("data:"):
            continue
        payload = line[5:].strip()
        if not payload or payload == "[DONE]":
            continue
        try:
            obj = json.loads(payload)
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict) and isinstance(obj.get("usage"), dict):
            usage = obj["usage"]
    return usage


def cached_tokens(usage: dict) -> int:
    details = usage.get("prompt_tokens_details") or {}
    return int(details.get("cached_tokens") or 0)


def usage_totals(records: list[dict]) -> dict:
    """The record's usage_totals from the responses' usage fields (D20).

    input_tokens is the new (uncached) prompt tokens, as in the dsh step_end usages T-108
    sums; cache_read_tokens is the endpoint's cached_tokens.
    """
    usages = [r["usage"] for r in records if r.get("usage")]
    return {
        "steps": len(usages),
        "input_tokens": sum(int(u.get("prompt_tokens") or 0) - cached_tokens(u) for u in usages),
        "output_tokens": sum(int(u.get("completion_tokens") or 0) for u in usages),
        "cache_read_tokens": sum(cached_tokens(u) for u in usages),
    }


def request_record(
    usage: dict | None, *, time_ms: float, status: int, stream: bool, model, path: str, error=None
) -> dict:
    """One finished request in the run record's shape; prompt_ms/predicted_ms are not reported
    by an OpenAI-compatible endpoint, only the wall time the bridge measured."""
    total = int(usage.get("prompt_tokens") or 0) if usage else None
    cached = cached_tokens(usage) if usage else None
    return {
        "task": None,
        "slot": None,
        "prompt_n": total - cached if usage else 0,
        "cache_n": cached,
        "prompt_total": total,
        "predicted_n": int(usage.get("completion_tokens") or 0) if usage else 0,
        "prompt_ms": None,
        "predicted_ms": None,
        "time_ms": time_ms,
        "truncated": None,
        "usage": usage,
        "status": status,
        "stream": stream,
        "model": model,
        "path": path,
        "error": error,
    }


class _UnixServer(socketserver.ThreadingMixIn, socketserver.UnixStreamServer):
    daemon_threads = True
    allow_reuse_address = True

    def close(self) -> None:
        """The name harbor.py's teardown calls (it closes netbridge's listener the same way)."""
        self.shutdown()
        self.server_close()
        Path(self.server_address).unlink(missing_ok=True)  # 3.14 no longer unlinks AF_UNIX


class _Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"  # close-delimited body: the reply is streamed as it arrives

    def log_message(self, *args) -> None:
        pass  # no request logging: headers carry the key (R19)

    def do_GET(self) -> None:
        if self.path == "/health":
            # the bridge's own health, the same check T-108's container setup makes
            body = b'{"status": "ok"}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self._forward("GET")

    def do_POST(self) -> None:
        self._forward("POST")

    def _forward(self, method: str) -> None:
        bridge: EndpointBridge = self.server.bridge
        length = int(self.headers.get("Content-Length") or 0)
        body = self.rfile.read(length) if length else b""
        try:
            request = json.loads(body) if body else {}
        except json.JSONDecodeError:
            request = {}
        headers = {k: v for k, v in self.headers.items() if k.lower() not in _DROP_REQUEST}
        headers["Host"] = bridge.host
        headers["Authorization"] = f"Bearer {bridge.api_key}"
        headers["Accept-Encoding"] = "identity"  # the usage fields must stay readable
        target = bridge.target(self.path)
        conn_cls = (
            http.client.HTTPSConnection if bridge.scheme == "https" else http.client.HTTPConnection
        )
        conn = conn_cls(bridge.host, bridge.port, timeout=bridge.timeout_s)
        start = time.monotonic()
        status, chunks, error, sent = 502, [], None, False
        try:
            conn.request(method, target, body=body, headers=headers)
            resp = conn.getresponse()
            status = resp.status
            self.send_response(status)
            for k, v in resp.getheaders():
                if k.lower() not in _DROP_RESPONSE:
                    self.send_header(k, v)
            self.end_headers()
            sent = True
            while chunk := resp.read1(65536):
                chunks.append(chunk)
                self.wfile.write(chunk)
        except (OSError, http.client.HTTPException) as e:
            error = f"{type(e).__name__}: {e}"
            if not sent:
                payload = json.dumps({"error": {"message": error, "type": "bridge_error"}}).encode()
                chunks = [payload]
                self.send_response(502)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(payload)
        finally:
            conn.close()
        raw = b"".join(chunks)
        bridge.record(
            request_record(
                response_usage(raw) if status == 200 else None,
                time_ms=round((time.monotonic() - start) * 1000, 2),
                status=status,
                stream=bool(request.get("stream")),
                model=request.get("model"),
                path=target,
                error=error,
            )
        )


class EndpointBridge:
    """One attempt's host-side listener; `serve(sock)` returns what harbor.py closes."""

    def __init__(self, base_url: str, api_key: str, *, timeout_s: float = 600.0):
        url = urlparse(base_url)
        self.scheme = url.scheme
        self.host = url.hostname
        self.port = url.port or (443 if url.scheme == "https" else 80)
        self.base_path = url.path.rstrip("/")
        self.api_key = api_key
        self.timeout_s = timeout_s
        self.requests: list[dict] = []
        self._lock = threading.Lock()

    def target(self, path: str) -> str:
        """Map the container's /v1/... onto base_url, which may already end in /v1."""
        if path.startswith("/v1") and self.base_path.endswith("/v1"):
            path = path[len("/v1") :]
        return self.base_path + path

    def record(self, entry: dict) -> None:
        with self._lock:
            self.requests.append(entry)

    def serve(self, sock_path: Path) -> _UnixServer:
        sock_path = Path(sock_path)
        sock_path.parent.mkdir(parents=True, exist_ok=True)
        sock_path.unlink(missing_ok=True)
        server = _UnixServer(str(sock_path), _Handler)
        server.bridge = self
        threading.Thread(
            target=server.serve_forever, kwargs={"poll_interval": 0.2}, daemon=True
        ).start()
        return server
