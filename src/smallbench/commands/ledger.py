"""``smallbench ledger add | start | end | total | kinds`` (R16, D26)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .. import ledger
from ..step2 import budget as budget_mod


def register(subparsers) -> None:
    parser = subparsers.add_parser("ledger", help="GPU ledger (R16)")
    sub = parser.add_subparsers(dest="ledger_command", required=True)

    p = sub.add_parser("add", help="append one measured GPU use")
    p.add_argument("--what", required=True)
    p.add_argument("--seconds", type=float, required=True)
    p.add_argument("--campaign")
    p.add_argument("--ledger", type=Path, default=ledger.LEDGER_PATH)
    p.add_argument("--kind", help="Step 2 D26 kind (pilot, recon, ...)")
    p.set_defaults(func=_add)

    p = sub.add_parser("start", help="write and fsync a start line; prints its id")
    p.add_argument("--what", required=True)
    p.add_argument("--reserve-minutes", type=float, required=True)
    p.add_argument("--campaign")
    p.add_argument("--ledger", type=Path, default=ledger.LEDGER_PATH)
    p.add_argument("--kind", help="Step 2 D26 kind (pilot, recon, ...)")
    p.set_defaults(func=_start)

    p = sub.add_parser("end", help="write the matching end line with the measured seconds")
    p.add_argument("id")
    p.add_argument("--ledger", type=Path, default=ledger.LEDGER_PATH)
    p.set_defaults(func=_end)

    p = sub.add_parser("total", help="print GPU_HOURS <hours with 2 decimals>")
    p.add_argument("--ledger", type=Path, default=ledger.LEDGER_PATH)
    p.add_argument("--counted", action="store_true", help="only the D26 counted kinds")
    p.add_argument("--kind", help="only this D26 kind")
    p.set_defaults(func=_total)

    p = sub.add_parser("kinds", help="print one line per Step 2 kind: KIND <kind> hours= cap=")
    p.add_argument("--ledger", type=Path, default=ledger.LEDGER_PATH)
    p.set_defaults(func=_kinds)


def _add(args: argparse.Namespace) -> int:
    ledger.add(args.what, args.seconds, args.campaign, path=args.ledger, kind=args.kind)
    return 0


def _start(args: argparse.Namespace) -> int:
    print(
        ledger.start(
            args.what,
            args.reserve_minutes,
            args.campaign,
            path=args.ledger,
            kind=args.kind,
        )
    )
    return 0


def _end(args: argparse.Namespace) -> int:
    try:
        ledger.end(args.id, path=args.ledger)
    except ValueError as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0


def _total(args: argparse.Namespace) -> int:
    counted_kinds = budget_mod.load_budget()["counted"]
    hours = (
        ledger.total_seconds(
            args.ledger, counted=args.counted, kind=args.kind, counted_kinds=counted_kinds
        )
        / 3600
    )
    print(f"GPU_HOURS {hours:.2f}")
    return 0


def _kinds(args: argparse.Namespace) -> int:
    budget = budget_mod.load_budget()
    rows = ledger.kinds_seconds(args.ledger)
    for kind in sorted(rows):
        cap = budget_mod.cap_for(kind, budget)
        cap_text = "none" if cap is None else f"{cap:.2f}"
        print(f"KIND {kind} hours={rows[kind] / 3600:.2f} cap={cap_text}")
    return 0
