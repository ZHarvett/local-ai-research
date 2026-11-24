"""``smallbench ledger add | start | end | total`` (R16)."""

from __future__ import annotations

import argparse
import sys

from .. import ledger


def register(subparsers) -> None:
    parser = subparsers.add_parser("ledger", help="GPU ledger (R16)")
    sub = parser.add_subparsers(dest="ledger_command", required=True)

    p = sub.add_parser("add", help="append one measured GPU use")
    p.add_argument("--what", required=True)
    p.add_argument("--seconds", type=float, required=True)
    p.add_argument("--campaign")
    p.set_defaults(func=_add)

    p = sub.add_parser("start", help="write and fsync a start line; prints its id")
    p.add_argument("--what", required=True)
    p.add_argument("--reserve-minutes", type=float, required=True)
    p.add_argument("--campaign")
    p.set_defaults(func=_start)

    p = sub.add_parser("end", help="write the matching end line with the measured seconds")
    p.add_argument("id")
    p.set_defaults(func=_end)

    p = sub.add_parser("total", help="print GPU_HOURS <hours with 2 decimals>")
    p.set_defaults(func=_total)


def _add(args: argparse.Namespace) -> int:
    ledger.add(args.what, args.seconds, args.campaign)
    return 0


def _start(args: argparse.Namespace) -> int:
    print(ledger.start(args.what, args.reserve_minutes, args.campaign))
    return 0


def _end(args: argparse.Namespace) -> int:
    try:
        ledger.end(args.id)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


def _total(args: argparse.Namespace) -> int:
    print(f"GPU_HOURS {ledger.total_seconds() / 3600:.2f}")
    return 0
