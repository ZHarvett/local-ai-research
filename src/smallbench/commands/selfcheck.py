"""``smallbench selfcheck`` — package skeleton smoke command."""

from __future__ import annotations

import argparse


def register(subparsers) -> None:
    parser = subparsers.add_parser("selfcheck", help="print 'smallbench ok' and exit 0")
    parser.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    print("smallbench ok")
    return 0
