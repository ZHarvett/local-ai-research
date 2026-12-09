"""``smallbench step2 render-check`` (T-209 S1)."""

from __future__ import annotations

from . import render_check


def register_step2(subparsers) -> None:
    p = subparsers.add_parser(
        "render-check",
        help="render the milestone report and compare it with data/bench/analysis/milestone.json",
    )
    p.set_defaults(func=_run)


def _run(args) -> int:
    return render_check.check()
