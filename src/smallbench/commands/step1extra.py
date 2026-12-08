"""``smallbench step1extra rematch | months`` — Step 1 re-derivations for Step 2 (T-204)."""

from __future__ import annotations

import argparse
import sys

from .. import months, usage_match


def register(subparsers) -> None:
    parser = subparsers.add_parser("step1extra", help="Step 1 re-derivations (T-204)")
    sub = parser.add_subparsers(dest="step1extra_command", required=True)

    p = sub.add_parser("rematch", help="re-match dsh step usages to server requests")
    p.set_defaults(func=_rematch)

    p = sub.add_parser("months", help="pass rate by task creation month (E-018 rule 4)")
    p.set_defaults(func=_months)


def _rematch(args: argparse.Namespace) -> int:
    try:
        counts = usage_match.rematch()
    except (OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print("REMATCH " + " ".join(f"{k}={v}" for k, v in counts.items()))
    return 0


def _months(args: argparse.Namespace) -> int:
    try:
        counts = months.run()
    except (OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 2
    print("MONTHS " + " ".join(f"{k}={v}" for k, v in counts.items()))
    return 0
