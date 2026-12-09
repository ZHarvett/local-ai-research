"""``smallbench report render CAMPAIGN`` (R9/R10, T-110 S4)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .. import report


def register(subparsers) -> None:
    parser = subparsers.add_parser("report", help="R9/R10 campaign report")
    sub = parser.add_subparsers(dest="report_command", required=True)
    p = sub.add_parser(
        "render",
        help="write data/bench/analysis/CAMPAIGN.json and reports/bench/CAMPAIGN.md",
    )
    p.add_argument("campaign", help="the campaign to report (e.g. milestone)")
    p.add_argument(
        "--out-dir",
        type=Path,
        help="write CAMPAIGN.json and CAMPAIGN.md here instead of the default paths",
    )
    p.set_defaults(func=_render)


def _render(args: argparse.Namespace) -> int:
    try:
        report.analyze_campaign(args.campaign, out_dir=args.out_dir)
    except (ValueError, OSError) as e:
        print(str(e), file=sys.stderr)
        return 2
    return 0
