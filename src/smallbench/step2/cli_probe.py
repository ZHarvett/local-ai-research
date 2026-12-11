"""``smallbench step2 speed|mtp-check|soak|switch-test|leak-check|overhead|probe`` (T-212)."""

from __future__ import annotations

import sys
from pathlib import Path

import httpx

from .preflight import PreflightError
from .probe import base, leak, mtp, overhead, speed, switching, tuning
from .proxy import ProxyError
from .server import ServerError


def register_step2(subparsers) -> None:
    p = subparsers.add_parser("speed", help="R32: median decode speed on the fixed prompt")
    p.add_argument("--server-config", type=Path, required=True)
    p.add_argument("--prompt", type=Path, required=True)
    p.add_argument("--repeats", type=int, default=5)
    p.add_argument("--kind", required=True)
    p.set_defaults(func=_speed)

    p = subparsers.add_parser("mtp-check", help="R33: the MTP output check")
    p.add_argument("--server-config", type=Path, required=True)
    p.add_argument("--prompts", type=Path, required=True)
    p.add_argument("--depth", type=int, required=True)
    p.add_argument("--head", choices=["builtin"], required=True)
    p.add_argument("--kind", required=True)
    p.set_defaults(func=_mtp_check)

    p = subparsers.add_parser("mtp-compare", help="T-240: compare two configs on the MTP prompts")
    p.add_argument("--label", required=True)
    p.add_argument("--reference-config", type=Path, required=True)
    p.add_argument("--other-config", type=Path, required=True)
    p.add_argument("--prompts", type=Path, required=True)
    p.add_argument("--out-dir", type=Path, default=None)
    p.add_argument("--kind", required=True)
    p.set_defaults(func=_mtp_compare)

    p = subparsers.add_parser("soak", help="R33: the generation soak")
    p.add_argument("--server-config", type=Path, required=True)
    p.add_argument("--depth", type=int, required=True)
    p.add_argument("--head", choices=["builtin"], required=True)
    p.add_argument("--kind", required=True)
    p.add_argument("--prompt", type=Path, default=base.DEFAULT_SPEED_PROMPT)
    p.set_defaults(func=_soak)

    p = subparsers.add_parser("switch-test", help="R29: switching and the budget field")
    p.add_argument("--server-config", type=Path, required=True)
    p.add_argument("--kind", required=True)
    p.set_defaults(func=_switch)

    p = subparsers.add_parser("leak-check", help="two conversations' canaries in the cache")
    p.add_argument("--server-config", type=Path, required=True)
    p.add_argument("--kind", required=True)
    p.set_defaults(func=_leak)

    p = subparsers.add_parser("overhead", help="proxy overhead per request")
    p.add_argument("--server-config", type=Path, required=True)
    p.add_argument("--kind", required=True)
    p.set_defaults(func=_overhead)

    p = subparsers.add_parser("probe", help="S2: T-216's knobs in plan order")
    p.add_argument("--plan", type=Path, required=True)
    p.add_argument("--kind", required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--server-config", type=Path, default=base.DEFAULT_SERVER_CONFIG)
    p.set_defaults(func=_probe)


def _speed(args) -> int:
    return _guard(
        "speed",
        lambda: speed.run(
            server_config=args.server_config,
            prompt=args.prompt,
            repeats=args.repeats,
            kind=args.kind,
            deps=base.Deps(),
        ),
    )


def _mtp_check(args) -> int:
    return _guard(
        "mtp-check",
        lambda: mtp.check(
            server_config=args.server_config,
            prompts=args.prompts,
            depth=args.depth,
            head=args.head,
            kind=args.kind,
            deps=base.Deps(),
        ),
    )


def _mtp_compare(args) -> int:
    return _guard(
        "mtp-compare",
        lambda: mtp.compare_configs(
            reference_config=args.reference_config,
            other_config=args.other_config,
            prompts=args.prompts,
            label=args.label,
            out_dir=args.out_dir,
            kind=args.kind,
            deps=base.Deps(),
        ),
    )


def _soak(args) -> int:
    return _guard(
        "soak",
        lambda: mtp.soak(
            server_config=args.server_config,
            depth=args.depth,
            head=args.head,
            kind=args.kind,
            deps=base.Deps(),
            prompt=args.prompt,
        ),
    )


def _switch(args) -> int:
    return _guard(
        "switch-test",
        lambda: switching.run(server_config=args.server_config, kind=args.kind, deps=base.Deps()),
    )


def _leak(args) -> int:
    return _guard(
        "leak-check",
        lambda: leak.run(server_config=args.server_config, kind=args.kind, deps=base.Deps()),
    )


def _overhead(args) -> int:
    return _guard(
        "overhead",
        lambda: overhead.run(server_config=args.server_config, kind=args.kind, deps=base.Deps()),
    )


def _probe(args) -> int:
    return _guard(
        "probe",
        lambda: tuning.run_probe(
            plan_path=args.plan,
            out=args.out,
            kind=args.kind,
            deps=base.Deps(),
            server_config=args.server_config,
        ),
    )


def _guard(name: str, call) -> int:
    try:
        return call()
    except base.Refusal as e:
        print(f"{'ESCALATE' if e.escalate else 'REFUSE'} {e}", file=sys.stderr)
        return 3 if e.escalate else 2
    except PreflightError as e:
        print(f"{'ESCALATE' if e.escalate else 'REFUSE'} {e}", file=sys.stderr)
        return 3 if e.escalate else 2
    except (ValueError, RuntimeError, OSError, httpx.HTTPError, ProxyError, ServerError) as e:
        print(f"{name}: {e}", file=sys.stderr)
        return 2
