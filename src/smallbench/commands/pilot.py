"""``smallbench pilot analyze CAMPAIGN`` (D13, T-110 S3)."""

from __future__ import annotations

import argparse
import sys

from .. import pilot


def register(subparsers) -> None:
    parser = subparsers.add_parser("pilot", help="D13 pilot analysis (blinded, pooled)")
    sub = parser.add_subparsers(dest="pilot_command", required=True)

    p = sub.add_parser(
        "analyze",
        help="write data/bench/analysis/pilot.json and docs/bench/pilot-decision.md for CAMPAIGN",
    )
    p.add_argument("campaign", help="the campaign whose records are analysed (e.g. milestone)")
    p.set_defaults(func=_analyze)


def _analyze(args: argparse.Namespace) -> int:
    try:
        pilot.analyze_campaign(args.campaign)
    except (ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0
