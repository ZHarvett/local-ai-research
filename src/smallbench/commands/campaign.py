"""``smallbench campaign plan | status | set-scope | verify | run | preflight`` (T-111)."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from ..campaign import book


def register(subparsers) -> None:
    parser = subparsers.add_parser("campaign", help="the benchmark campaign (D13/D14/R16)")
    sub = parser.add_subparsers(dest="campaign_command", required=True)

    p = sub.add_parser("plan", help="write data/bench/runs/NAME/plan.json from the set manifest")
    p.add_argument("name")
    p.set_defaults(func=_plan)

    p = sub.add_parser("status", help="print the one-line CAMPAIGN status")
    p.add_argument("name")
    p.set_defaults(func=_status)

    p = sub.add_parser("set-scope", help="record Zack's cap/N decision (D13); INTERIM -> STOPPED")
    p.add_argument("name")
    p.add_argument("--tasks", type=int, required=True)
    p.add_argument("--cap-minutes", type=float, required=True)
    p.add_argument("--decision", required=True)
    p.add_argument("--over-soft-approved", action="store_true")
    p.set_defaults(func=_set_scope)

    p = sub.add_parser("verify", help="read-only: 0 only if COMPLETE and every unit settled")
    p.add_argument("name")
    p.set_defaults(func=_verify)

    p = sub.add_parser("run", help="run whole blocks until the scope is done or the deadline")
    p.add_argument("name")
    p.add_argument("--hours", type=float, required=True)
    p.add_argument("--link-file", type=Path, help="the night's R12 sampler output")
    p.add_argument("--sampler-pid-file", type=Path, help="the sampler pid to stop at the end")
    p.set_defaults(func=_run)

    p = sub.add_parser("preflight", help="the night script's ordered refusal checks (S3)")
    p.add_argument("name")
    p.set_defaults(func=_preflight)


def _plan(args: argparse.Namespace) -> int:
    try:
        plan = book.write_plan(args.name)
    except (ValueError, OSError) as e:
        print("campaign plan: " + str(e), file=sys.stderr)
        return 2
    print("PLAN " + args.name + " blocks=" + str(len(plan["blocks"])))
    return 0


def _status(args: argparse.Namespace) -> int:
    print(book.status_line(args.name))
    return 0


def _set_scope(args: argparse.Namespace) -> int:
    try:
        scope = book.set_scope(
            args.name,
            args.tasks,
            args.cap_minutes,
            args.decision,
            args.over_soft_approved,
        )
    except (ValueError, OSError) as e:
        print("campaign set-scope: " + str(e), file=sys.stderr)
        return 2
    print(
        "SCOPE "
        + args.name
        + " cap="
        + str(scope["cap_minutes"])
        + " tasks="
        + str(scope["n_tasks"])
        + " decision="
        + scope["decision"]
    )
    return 0


def _verify(args: argparse.Namespace) -> int:
    code, problems = book.verify(args.name)
    for p in problems:
        print(p, file=sys.stderr)
    print("VERIFY " + args.name + " problems=" + str(len(problems)))
    return code


def _run(args: argparse.Namespace) -> int:
    from ..campaign import run

    try:
        return run.main(args.name, args.hours, args.link_file, args.sampler_pid_file)
    except (ValueError, OSError) as e:
        print("campaign run: " + str(e), file=sys.stderr)
        return 2


def _preflight(args: argparse.Namespace) -> int:
    from ..campaign import preflight

    ok, reason = preflight.check(args.name)
    if not ok:
        print(reason, file=sys.stderr)
        return 1
    print("PREFLIGHT " + args.name + " ok")
    return 0
