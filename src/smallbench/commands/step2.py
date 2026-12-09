"""``smallbench step2``: the Step 2 command group (D35).

Every module src/smallbench/step2/cli_*.py that defines ``register_step2(step2_subparsers)``
is loaded, so later cards add subcommands by adding files, never by editing this one.
"""

from __future__ import annotations

import importlib
import pkgutil

from .. import step2


def register(subparsers) -> None:
    parser = subparsers.add_parser("step2", help="Step 2 tooling (D35)")
    sub = parser.add_subparsers(dest="step2_command", required=True)
    for info in pkgutil.iter_modules(step2.__path__):
        if not info.name.startswith("cli_"):
            continue
        module = importlib.import_module(f"{step2.__name__}.{info.name}")
        register = getattr(module, "register_step2", None)
        if callable(register):
            register(sub)
