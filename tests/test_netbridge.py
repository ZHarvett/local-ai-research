"""smallpc.netbridge: the dial's timeout bounds only the connect (E-023 rule 1a)."""

from __future__ import annotations

import socket
import threading
import time

from smallpc import netbridge


def _listener() -> socket.socket:
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen(1)
    return srv


def _recv_all(sock: socket.socket, size: int) -> bytes:
    data = b""
    while len(data) < size:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data += chunk
    return data


def test_reply_after_twelve_silent_seconds_arrives_intact(tmp_path):
    reply = b"reply after 12 s of silence"
    srv = _listener()
    got: dict[str, bytes] = {}

    def server() -> None:
        conn, _ = srv.accept()
        with conn:
            got["request"] = conn.recv(4)
            time.sleep(12)
            conn.sendall(reply)

    threading.Thread(target=server, daemon=True).start()
    bridge = netbridge.serve_unix_to_tcp(
        tmp_path / "bridge.sock", "127.0.0.1", srv.getsockname()[1]
    )
    try:
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(25)
            client.connect(str(tmp_path / "bridge.sock"))
            client.sendall(b"ping")
            assert _recv_all(client, len(reply)) == reply
        assert got["request"] == b"ping"
    finally:
        bridge.close()
        srv.close()


def test_dial_uses_ten_seconds_and_connected_socket_is_blocking(tmp_path, monkeypatch):
    seen: dict[str, object] = {}
    real = socket.create_connection

    def spy(address, timeout=None, *args, **kwargs):
        seen["timeout"] = timeout
        sock = real(address, timeout, *args, **kwargs)
        seen["sock"] = sock
        return sock

    monkeypatch.setattr(socket, "create_connection", spy)
    srv = _listener()

    def server() -> None:
        conn, _ = srv.accept()
        with conn:
            conn.sendall(conn.recv(4))

    threading.Thread(target=server, daemon=True).start()
    bridge = netbridge.serve_unix_to_tcp(
        tmp_path / "bridge.sock", "127.0.0.1", srv.getsockname()[1]
    )
    try:
        with socket.socket(socket.AF_UNIX) as client:
            client.settimeout(5)
            client.connect(str(tmp_path / "bridge.sock"))
            client.sendall(b"ping")
            assert _recv_all(client, 4) == b"ping"
        deadline = time.monotonic() + 5
        while "sock" not in seen and time.monotonic() < deadline:
            time.sleep(0.01)
        assert seen["timeout"] == 10
        up = seen["sock"]
        while up.gettimeout() is not None and time.monotonic() < deadline:
            time.sleep(0.01)
        assert up.gettimeout() is None
    finally:
        bridge.close()
        srv.close()
