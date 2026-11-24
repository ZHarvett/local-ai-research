"""``smallbench admit run | status | verify`` (S3)."""

from __future__ import annotations

import argparse

from ..admit import job


def register(subparsers) -> None:
    parser = subparsers.add_parser("admit", help="admission validator (R15, D12)")
    sub = parser.add_subparsers(dest="admit_command", required=True)

    p = sub.add_parser("run", help="work through candidates.json in D12 order (resumable)")
    p.set_defaults(func=_run)

    p = sub.add_parser("status", help="print the one-line ADMISSION status")
    p.set_defaults(func=_status)

    p = sub.add_parser("verify", help="read-only: 0 only if COMPLETE and all set records pass R15")
    p.set_defaults(func=_verify)


def _run(args: argparse.Namespace) -> int:
    job.run()
    return 0


def _status(args: argparse.Namespace) -> int:
    print(job.status())
    return 0


def _verify(args: argparse.Namespace) -> int:
    return job.verify()
