"""The endpoint TOML (D20): base_url, model, api_key_env, context_tokens, [llama_server].

Without [llama_server] smallbench starts no server: the harness context comes from
context_tokens and the token counts from the responses' usage fields. With it, the named
server config is started and stopped by smallbench and the run is a T-108 run.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlparse


@dataclass(frozen=True)
class EndpointConfig:
    server_config: Path | None = None  # [llama_server] config: smallbench starts and stops it
    base_url: str | None = None
    model: str | None = None
    api_key_env: str | None = None
    context_tokens: int | None = None

    @property
    def starts_server(self) -> bool:
        return self.server_config is not None

    def api_key(self) -> str:
        """The key is read from the environment at run time, never stored (R19)."""
        value = os.environ.get(self.api_key_env or "")
        if not value:
            raise ValueError(f"environment variable {self.api_key_env} is not set or empty")
        return value


def load_endpoint(path: Path, root: Path) -> EndpointConfig:
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    server = data.get("llama_server")
    if server is not None:
        if not isinstance(server, dict) or not server.get("config"):
            raise ValueError("[llama_server] needs config = the path of a server TOML")
        config = Path(server["config"])
        config = config if config.is_absolute() else root / config
        if not config.is_file():
            raise ValueError(f"[llama_server] config {config} does not exist")
        return EndpointConfig(server_config=config)

    base_url, model = data.get("base_url"), data.get("model")
    key_env, context = data.get("api_key_env"), data.get("context_tokens")
    for name, value in (("base_url", base_url), ("model", model), ("api_key_env", key_env)):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name} must be a non-empty string")
    url = urlparse(base_url)
    if url.scheme not in ("http", "https") or not url.hostname:
        raise ValueError(f"base_url {base_url!r} is not an http(s) URL with a host")
    if not isinstance(context, int) or isinstance(context, bool) or context <= 0:
        raise ValueError("context_tokens must be a positive integer")
    return EndpointConfig(
        base_url=base_url.rstrip("/"),
        model=model,
        api_key_env=key_env,
        context_tokens=context,
    )
