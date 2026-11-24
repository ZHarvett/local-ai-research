"""smallbench command line.

Commands live in smallbench/commands/: every module there that defines
``register(subparsers)`` is loaded, so later cards add commands by adding files,
never by editing this file.
"""

from __future__ import annotations

import argparse
import importlib
import pkgutil

from . import commands


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="smallbench", description="Step 1 benchmark tooling")
    subparsers = parser.add_subparsers(dest="command", required=True)
    for info in pkgutil.iter_modules(commands.__path__):
        module = importlib.import_module(f"{commands.__name__}.{info.name}")
        register = getattr(module, "register", None)
        if callable(register):
            register(subparsers)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)
