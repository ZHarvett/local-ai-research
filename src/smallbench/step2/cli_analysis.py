"""``smallbench step2 pilot-analyze|shares|devcheck|report|criteria`` (T-211 S2-S4)."""

from __future__ import annotations

import sys
from pathlib import Path

from . import criteria, devcheck, pilot, report, series, shares


def register_step2(subparsers) -> None:
    p = subparsers.add_parser("pilot-analyze", help="R26: analyse a series' pilot runs")
    p.add_argument("series", help="the measured series, s2-measured")
    p.set_defaults(func=_pilot)

    p = subparsers.add_parser("shares", help="D32: shares of pooled agent time")
    p.add_argument("series", help="the series whose runs are pooled, e.g. s2-measured")
    p.add_argument(
        "--reclassify",
        action="store_true",
        help="re-derive request kinds and turn classes from the proxy logs (dev data only)",
    )
    p.add_argument(
        "--out", type=Path, help="output JSON (default data/bench/analysis/<series>-shares.json)"
    )
    p.set_defaults(func=_shares)

    p = subparsers.add_parser("devcheck", help="T-219's dev policy check")
    p.add_argument("series_b", help="the baseline dev series, s2-devsmoke")
    p.add_argument("series_e", help="the policy dev series, s2-devpolicy")
    p.set_defaults(func=_devcheck)

    p = subparsers.add_parser("report", help="R20 campaign report")
    sub = p.add_subparsers(dest="report_command", required=True)
    q = sub.add_parser("render", help="write the analysis JSON and the markdown report")
    q.add_argument("campaign", help="s2-milestone or s2-tierb")
    q.add_argument("--out-dir", type=Path)
    q.set_defaults(func=_report)

    p = subparsers.add_parser("criteria", help="B8 to B14 success criteria")
    sub = p.add_subparsers(dest="criteria_command", required=True)
    q = sub.add_parser("check", help="check one criterion")
    q.add_argument("criterion", help="B8, B9, B10, B11, B12, B13 or B14")
    q.add_argument("--series", default="s2-measured")
    q.set_defaults(func=_criteria)


def _roots() -> tuple[Path, Path]:
    code_root = series.checkout_root()
    return code_root, series.main_checkout(code_root)


def _pilot(args) -> int:
    code_root, data_root = _roots()
    try:
        pilot.analyze_series(args.series, root=code_root, data_root=data_root)
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"pilot-analyze: {e}", file=sys.stderr)
        return 1
    return 0


def _shares(args) -> int:
    code_root, data_root = _roots()
    try:
        shares.analyze_series(
            args.series,
            root=code_root,
            data_root=data_root,
            reclassify=args.reclassify,
            out=args.out,
        )
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"shares: {e}", file=sys.stderr)
        return 1
    return 0


def _devcheck(args) -> int:
    code_root, data_root = _roots()
    try:
        result = devcheck.compute(args.series_b, args.series_e, root=code_root, data_root=data_root)
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"devcheck: {e}", file=sys.stderr)
        return 1
    print(devcheck.print_line(result))
    for line in devcheck.print_table(result):
        print(line)
    return 0


def _report(args) -> int:
    code_root, data_root = _roots()
    try:
        report.analyze_campaign(
            args.campaign, root=code_root, data_root=data_root, out_dir=args.out_dir
        )
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"report: {e}", file=sys.stderr)
        return 1
    return 0


def _criteria(args) -> int:
    code_root, data_root = _roots()
    try:
        passed, reason = criteria.check(args.criterion, args.series, code_root, data_root=data_root)
    except (KeyError, OSError, RuntimeError, ValueError) as e:
        print(f"criteria: {e}", file=sys.stderr)
        return 1
    if passed:
        print(f"{args.criterion} PASS")
    else:
        print(f"{args.criterion} FAIL {reason}")
    return 0 if passed else 1
