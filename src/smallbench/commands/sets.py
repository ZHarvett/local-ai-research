"""``smallbench sets write | verify`` (D12, T-110 S2)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .. import sets


def register(subparsers) -> None:
    parser = subparsers.add_parser("sets", help="D12 set manifests (dev, milestone, reserved)")
    sub = parser.add_subparsers(dest="sets_command", required=True)

    p = sub.add_parser("write", help="build dev.json, milestone.json, reserved.json")
    p.add_argument("--candidates", type=Path, default=sets.CANDIDATES_FILE)
    p.add_argument("--records", type=Path, default=sets.RECORDS_FILE)
    p.add_argument("--out", type=Path, default=sets.SETS_DIR)
    p.set_defaults(func=_write)

    p = sub.add_parser("verify", help="exit 0 only if the manifests verify against the records")
    p.add_argument("files", nargs="+", type=Path)
    p.add_argument("--records", type=Path, default=sets.RECORDS_FILE)
    p.add_argument("--candidates", type=Path, default=sets.CANDIDATES_FILE)
    p.set_defaults(func=_verify)


def _write(args: argparse.Namespace) -> int:
    paths = sets.write_sets(args.candidates, args.records, args.out)
    counts = " ".join(
        f"{kind}={len(json.loads(p.read_text())['tasks'])}" for kind, p in paths.items()
    )
    print(f"SETS {counts}")
    return 0


def _verify(args: argparse.Namespace) -> int:
    problems = sets.verify(args.files, args.records, args.candidates)
    if problems:
        for p in problems:
            print(p, file=sys.stderr)
        return 1
    print("SETS OK")
    return 0
