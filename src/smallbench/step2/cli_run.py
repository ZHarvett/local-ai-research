"""``smallbench step2 run-unit`` and ``step2 check-record`` (T-209 S4)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import record, run


def register_step2(subparsers) -> None:
    p = subparsers.add_parser("run-unit", help="one Step 2 attempt with the proxy in the path")
    p.add_argument("--campaign", required=True)
    p.add_argument("--task", required=True)
    p.add_argument("--arm", required=True, choices=["B", "E"])
    p.add_argument("--index", type=int, required=True)
    p.add_argument("--cap-minutes", type=float)
    p.add_argument("--block-position", type=int)
    p.add_argument("--arms", type=Path, help="arms file (default configs/bench/step2/arms.toml)")
    p.add_argument("--kind", required=True, help="D26 ledger kind (pilot, milestone, tierb, ...)")
    p.set_defaults(func=_run_unit)

    p = subparsers.add_parser("check-record", help="exit 0 only if every Step 2 record matches")
    p.add_argument("dir", type=Path)
    p.set_defaults(func=_check_record)


def _run_unit(args: argparse.Namespace) -> int:
    try:
        return run.run_unit(
            args.campaign,
            args.task,
            args.arm,
            args.index,
            cap_minutes=args.cap_minutes,
            block_position=args.block_position,
            arms_path=args.arms,
            kind=args.kind,
        )
    except (ValueError, RuntimeError, FileNotFoundError, OSError) as e:
        print(f"run-unit: {e}", file=sys.stderr)
        return 2


def _check_record(args: argparse.Namespace) -> int:
    code, problems = record.check_dir(args.dir)
    for p in problems:
        print(p, file=sys.stderr)
    n = len(list(args.dir.glob("*.json"))) if args.dir.is_dir() else 0
    print(f"CHECK-RECORD {args.dir} records={n} problems={len(problems)}")
    return code
