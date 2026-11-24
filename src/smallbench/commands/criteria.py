"""``smallbench criteria check B<n> --campaign C`` (B1-B6, T-110 S4)."""

from __future__ import annotations

import argparse

from .. import criteria


def register(subparsers) -> None:
    parser = subparsers.add_parser("criteria", help="B1-B6 success criteria checks")
    sub = parser.add_subparsers(dest="criteria_command", required=True)
    p = sub.add_parser(
        "check",
        help="check one criterion: B1 B2 B3 B4 B5 B6",
        epilog="prints B<n> PASS or B<n> FAIL <reason>; exits 0 or 1",
    )
    p.add_argument(
        "criterion",
        choices=["B1", "B2", "B3", "B4", "B5", "B6"],
        help="B1 completeness, B2 validity, B3 context, B4 window, B5 sensitivity, B6 budget",
    )
    p.add_argument("--campaign", required=True, help="the campaign to check (e.g. milestone)")
    p.set_defaults(func=_check)


def _check(args: argparse.Namespace) -> int:
    passed, reason = criteria.check(args.criterion, args.campaign)
    verdict = "PASS" if passed else "FAIL " + reason
    print(f"{args.criterion} {verdict}")
    return 0 if passed else 1
