"""Command-line entry point."""

from __future__ import annotations

import argparse
from pathlib import Path

from aiohttp import web

from .policy import load_policy
from .proxy import ServeConfig, create_app


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Logging, policy-driven proxy for llama-server")
    sub = parser.add_subparsers(dest="command", required=True)
    serve = sub.add_parser("serve", help="run the proxy")
    serve.add_argument("--listen", required=True, metavar="HOST:PORT")
    serve.add_argument("--upstream", required=True, metavar="URL")
    serve.add_argument("--mode", required=True, choices=("passthrough", "policy"))
    serve.add_argument("--policy", metavar="FILE")
    serve.add_argument("--log", required=True, metavar="FILE")
    serve.add_argument(
        "--reattach-reasoning",
        action="store_true",
        help="put earlier replies' reasoning back into assistant messages that lack it (R30)",
    )
    serve.add_argument("--enforce-effort", metavar="LEVEL")
    serve.add_argument("--effort-field", metavar="NAME")
    serve.add_argument(
        "--strip-sampling",
        action="store_true",
        help="remove D21 sampling fields so the server defaults apply (D23)",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)

    host, _, port_text = args.listen.rpartition(":")
    if not host or not port_text.isdigit():
        parser.error("--listen must be HOST:PORT with a numeric port")
    if args.mode == "policy" and not args.policy:
        parser.error("--mode policy requires --policy FILE")
    if bool(args.enforce_effort) != bool(args.effort_field):
        parser.error("--enforce-effort and --effort-field are used together")

    policy = load_policy(args.policy) if args.policy else None
    cfg = ServeConfig(
        listen_host=host,
        listen_port=int(port_text),
        upstream=args.upstream,
        mode=args.mode,
        log_path=Path(args.log),
        policy=policy,
        reattach_reasoning=args.reattach_reasoning,
        enforce_effort=args.enforce_effort,
        effort_field=args.effort_field,
        strip_sampling=args.strip_sampling,
    )
    web.run_app(create_app(cfg), host=cfg.listen_host, port=cfg.listen_port, print=None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
