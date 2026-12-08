"""``smallbench tierb run|status`` (T-208 S2)."""

from __future__ import annotations

import argparse
from pathlib import Path

from ..tierb import job


def register(subparsers) -> None:
    parser = subparsers.add_parser("tierb", help="Tier B generation job (T-208)")
    sub = parser.add_subparsers(dest="tierb_command", required=True)
    p = sub.add_parser("run", help="run or resume the generation job")
    p.add_argument("--dir", type=Path, default=job.JOB_DIR, help="job directory")
    p.set_defaults(func=_run)
    p = sub.add_parser("status", help="print the job's one status line")
    p.add_argument("--dir", type=Path, default=job.JOB_DIR, help="job directory")
    p.set_defaults(func=_status)


def _run(args: argparse.Namespace) -> int:
    job.run(args.dir)
    return 0


def _status(args: argparse.Namespace) -> int:
    print(job.status(args.dir))
    return 0
