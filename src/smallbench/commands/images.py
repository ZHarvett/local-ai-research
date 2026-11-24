"""``smallbench images status`` (S2)."""

from __future__ import annotations

import argparse

from ..images import ImageManager


def register(subparsers) -> None:
    parser = subparsers.add_parser("images", help="image manager (D16)")
    sub = parser.add_subparsers(dest="images_command", required=True)
    p = sub.add_parser("status", help="print IMAGES ssd_gb=<x.x> archive_gb=<x.x> archived=<n>")
    p.set_defaults(func=_status)


def _status(args: argparse.Namespace) -> int:
    print(ImageManager().status())
    return 0
