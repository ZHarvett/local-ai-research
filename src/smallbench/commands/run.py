"""``smallbench run unit | check-record | baseline`` (T-108, T-109's --endpoint)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..endpoint.config import load_endpoint
from ..endpoint.run import run_endpoint_unit
from ..images import ImageManager
from ..run import env, record, unit


def register(subparsers) -> None:
    parser = subparsers.add_parser("run", help="run executor (R8/R11/D14/R17)")
    sub = parser.add_subparsers(dest="run_command", required=True)

    p = sub.add_parser("unit", help="one attempt: run unit --campaign C --task T --arm A --index K")
    p.add_argument("--campaign", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--arm", required=True, choices=["S", "T"])
    p.add_argument("--index", type=int, required=True)
    p.add_argument("--cap-minutes", type=float)
    p.add_argument("--block-position", type=int)
    p.add_argument(
        "--out-root",
        type=Path,
        help="write the bench's data (runs, transcripts, attempts, image index) under ROOT "
        "instead of the repo; tests use it to keep the repo's data/ untouched",
    )
    p.add_argument(
        "--endpoint",
        type=Path,
        help="D20: an OpenAI-compatible endpoint TOML; never with --campaign milestone",
    )
    p.set_defaults(func=_unit)

    p = sub.add_parser("check-record", help="exit 0 only if every record in DIR matches the schema")
    p.add_argument("dir", type=Path)
    p.set_defaults(func=_check_record)

    p = sub.add_parser("baseline", help="write data/bench/env/baseline.json (R13)")
    p.add_argument("--out", type=Path, default=env.BASELINE_PATH)
    p.set_defaults(func=_baseline)


def _unit(args: argparse.Namespace) -> int:
    endpoint = None
    if args.endpoint is not None:
        if args.campaign == "milestone":
            print("run unit: --endpoint cannot run campaign milestone (D20)", file=sys.stderr)
            return 2
        try:
            endpoint = load_endpoint(args.endpoint, unit.REPO_ROOT)
        except (ValueError, OSError) as e:
            print(f"run unit: --endpoint {args.endpoint}: {e}", file=sys.stderr)
            return 2
    try:
        # an endpoint run without [llama_server] starts no server: no R13 baseline is needed
        baseline = env.load_baseline() if endpoint is None or endpoint.starts_server else {}
        out = {}
        if args.out_root is not None:
            bench = args.out_root / "data/bench"
            out = {
                "runs_dir": bench / "runs",
                "transcripts_dir": bench / "transcripts",
                "attempts_dir": bench / "cache/runs",
                "mgr": ImageManager(root=args.out_root),
            }
        deps = unit.Deps(baseline=baseline, **out)
    except OSError as e:
        print(
            f"run unit: no R13 baseline ({e}); write it with `smallbench run baseline`",
            file=sys.stderr,
        )
        return 2
    try:
        if endpoint is not None and not endpoint.starts_server:
            return run_endpoint_unit(
                args.campaign,
                args.task,
                args.arm,
                args.index,
                endpoint,
                cap_minutes=args.cap_minutes,
                block_position=args.block_position,
                deps=deps,
            )
        return unit.run_unit(
            args.campaign,
            args.task,
            args.arm,
            args.index,
            cap_minutes=args.cap_minutes,
            block_position=args.block_position,
            deps=deps,
            server_config=endpoint.server_config if endpoint else None,
        )
    except (ValueError, RuntimeError, FileNotFoundError) as e:
        print(f"run unit: {e}", file=sys.stderr)
        return 2


def _check_record(args: argparse.Namespace) -> int:
    code, problems = record.check_dir(args.dir)
    for p in problems:
        print(p, file=sys.stderr)
    n = len(list(args.dir.glob("*.json"))) if args.dir.is_dir() else 0
    print(f"CHECK-RECORD {args.dir} records={n} problems={len(problems)}")
    return code


def _baseline(args: argparse.Namespace) -> int:
    baseline = env.write_baseline(args.out)
    print(f"BASELINE {args.out} kernel={baseline['kernel']} driver={baseline['nvidia_driver']}")
    return 0
