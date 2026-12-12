"""``smallbench tierb run|status|sets|verify`` (T-208 S2, T-248)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..tierb import hub, job, sets


def register(subparsers) -> None:
    parser = subparsers.add_parser("tierb", help="Tier B generation job (T-208)")
    sub = parser.add_subparsers(dest="tierb_command", required=True)
    p = sub.add_parser("run", help="run or resume the generation job")
    p.add_argument("--dir", type=Path, default=job.JOB_DIR, help="job directory")
    p.set_defaults(func=_run)
    p = sub.add_parser("status", help="print the job's one status line")
    p.add_argument("--dir", type=Path, default=job.JOB_DIR, help="job directory")
    p.set_defaults(func=_status)
    p = sub.add_parser("sets", help="write data/bench/sets/tierb.json from the admission records")
    p.set_defaults(func=_sets)
    p = sub.add_parser("verify", help="exit 0 only if the Tier B set verifies")
    p.set_defaults(func=_verify)
    p = sub.add_parser("hub", help="build the task's own hub (T-249)")
    p.add_argument("id")
    p.add_argument("--check", action="store_true", help="run the unit's evaluation")
    p.set_defaults(func=_hub)


def _run(args: argparse.Namespace) -> int:
    job.run(args.dir)
    return 0


def _status(args: argparse.Namespace) -> int:
    print(job.status(args.dir))
    return 0


def _sets(args: argparse.Namespace) -> int:
    try:
        manifest = sets.write()
    except ValueError as e:
        print(f"TIERB SETS refused: {e}", file=sys.stderr)
        return 1
    print(f"TIERB SETS tasks={len(manifest['tasks'])}")
    return 0


def _verify(args: argparse.Namespace) -> int:
    problems = sets.verify()
    if problems:
        for p in problems:
            print(p, file=sys.stderr)
        return 1
    print("TIERB SETS OK")
    return 0


def _hub(args: argparse.Namespace) -> int:
    try:
        if args.check:
            ok, line = hub.check(args.id)
            print(line)
            return 0 if ok else 1
        _, sha = hub.build(args.id)
    except (hub.HubError, OSError, ValueError) as e:
        print(f"TIERB HUB {args.id} error={e}", file=sys.stderr)
        return 1
    print(f"TIERB HUB {args.id} sha256={sha}")
    return 0
