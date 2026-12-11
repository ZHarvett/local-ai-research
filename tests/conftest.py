from __future__ import annotations

import hashlib
import re
import socket
import subprocess
import sys
from pathlib import Path

import pytest

# tests/__init__.py makes pytest import this file as tests.conftest, but the test modules
# import helpers with `from conftest import ...`; register the top-level name too.
sys.modules.setdefault("conftest", sys.modules[__name__])

REPO = Path(__file__).resolve().parents[1]


def runs_snapshot(root: Path = REPO) -> dict[str, str]:
    """sha256 of every file under data/bench/runs/ that git does not ignore (T-239).

    Run records are append-only and tracked, so the suite must leave this tree alone.
    """
    listed = subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "ls-files",
            "-z",
            "--cached",
            "--others",
            "--exclude-standard",
            "--",
            "data/bench/runs",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    snapshot = {}
    for rel in sorted(p for p in listed.split("\0") if p):
        path = root / rel
        if path.is_file():
            digest = hashlib.sha256()
            with path.open("rb") as f:
                for chunk in iter(lambda: f.read(1 << 20), b""):
                    digest.update(chunk)
            snapshot[rel] = digest.hexdigest()
    return snapshot


def runs_violations(before: dict[str, str], after: dict[str, str]) -> list[str]:
    """Paths under data/bench/runs/ the suite added, changed or removed, sorted."""
    return sorted(p for p in set(before) | set(after) if before.get(p) != after.get(p))


_runs_before: dict[str, str] | None = None


def pytest_sessionstart(session) -> None:
    global _runs_before
    _runs_before = runs_snapshot()


def pytest_sessionfinish(session, exitstatus) -> None:
    if _runs_before is None:
        return
    changed = runs_violations(_runs_before, runs_snapshot())
    if not changed:
        return
    message = (
        "the test suite added, changed or removed files under data/bench/runs/ "
        "(append-only run records, T-239/E-052): " + ", ".join(changed)
    )
    reporter = session.config.pluginmanager.getplugin("terminalreporter")
    if reporter is not None:
        reporter.write_line(message, red=True)
    else:
        print(message, file=sys.stderr)
    session.exitstatus = 1


def plan_version_from_header() -> str:
    """The plan version read straight from the plan header, independent of the code under test.

    Tests assert against this instead of a literal so a plan version bump (e.g. T-011's
    v1.9) does not break them (T-009 S3, decision D4).
    """
    line = (REPO / "docs/plans/step-0-baseline.md").read_text().splitlines()[2]
    m = re.match(r"\*Version (\d+\.\d+)\b", line)
    if not m:
        raise AssertionError(f"cannot read the plan version from line 3: {line!r}")
    return m.group(1)


FIXTURES = REPO / "tests/fixtures"
GOLDEN = REPO / "tests/golden"
EXAMPLES = REPO / "configs/server/examples"
EXAMPLE_NAMES = ["stock-64k", "fit-64k-q8", "cmoe-cache-64k", "mtp-64k"]


@pytest.fixture
def free_port() -> int:
    # Hold the reservation for the whole test: closing it before the server binds leaves a
    # TOCTOU window in which the port can be taken (A13). SO_REUSEPORT lets the mock/fake
    # servers bind alongside it; the reservation never listens, so incoming connections and
    # launch-server.sh's busy check (ss -ltn) only ever see the real server.
    with socket.socket() as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
        s.bind(("127.0.0.1", 0))
        yield s.getsockname()[1]


# The toy task contains one deliberately failing test; it is run only by tests/test_toy_task.py,
# in a scratch copy, never by the main suite.
collect_ignore_glob = ["fixtures/toy-task/*"]
