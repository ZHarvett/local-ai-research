"""``smallbench run unit | check-record | baseline`` (T-108)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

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
    p.set_defaults(func=_unit)

    p = sub.add_parser("check-record", help="exit 0 only if every record in DIR matches the schema")
    p.add_argument("dir", type=Path)
    p.set_defaults(func=_check_record)

    p = sub.add_parser("baseline", help="write data/bench/env/baseline.json (R13)")
    p.add_argument("--out", type=Path, default=env.BASELINE_PATH)
    p.set_defaults(func=_baseline)


def _unit(args: argparse.Namespace) -> int:
    try:
        deps = unit.Deps(baseline=env.load_baseline())
    except OSError as e:
        print(
            f"run unit: no R13 baseline ({e}); write it with `smallbench run baseline`",
            file=sys.stderr,
        )
        return 2
    try:
        return unit.run_unit(
            args.campaign,
            args.task,
            args.arm,
            args.index,
            cap_minutes=args.cap_minutes,
            block_position=args.block_position,
            deps=deps,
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
