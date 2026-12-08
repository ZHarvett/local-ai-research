"""R31 checks and in-image test runs for Tier B (T-208 S2).

Every check is a shell command whose output the job parses, so the whole file is
driven by a container runner (tests substitute a fake). The repository working
directory is found the way admission finds it: /testbed if it holds .git, else the
first .git within three levels, else /testbed itself.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import shlex
from pathlib import Path

from . import scan_blocks

SUITE_TIMEOUT_S = 600
PASS_STATUSES = {"PASSED", "XFAIL"}
FAIL_STATUSES = {"FAILED", "ERROR"}
_INTERPRETER = "python3"  # only for the in-container block scan
_SCAN_SCRIPT = "/tmp/smallbench-scan-blocks.py"
_STATUS_RE = re.compile(r"^(PASSED|FAILED|ERROR|XFAIL|XPASS|SKIPPED) (\S+)")
_PYTEST_CMD = re.compile(r"^\s*((?:uv run|python3? -m)\s+)?pytest\b(.*)$")
_SUMMARY = "short test summary info"
_FRAME_RE = re.compile(r"^\S+\.py:\d+:")


def repo_dir_cmd() -> str:
    return (
        'd=/testbed; [ -d "$d/.git" ] || d=$(find / -maxdepth 3 -name .git -type d '
        '2>/dev/null | head -1 | sed "s|/.git$||"); printf "%s\\\\n" "$d"'
    )


def find_repo_dir(runner, cid: str) -> str:
    _, out = runner.exec(cid, repo_dir_cmd())
    return out.strip().splitlines()[-1] if out.strip() else "/testbed"


def env_name(test_sh: str) -> str | None:
    """The conda environment the task's own test.sh activates, if it names one."""
    m = re.search(r"envs/([A-Za-z0-9_.-]+)/bin", test_sh)
    return m.group(1) if m else None


def _pytest_line(test_sh: str) -> re.Match | None:
    for line in reversed(test_sh.splitlines()):
        m = _PYTEST_CMD.match(line)
        if m:
            return m
    return None


def test_paths(test_sh: str) -> list[str]:
    """The test files of the task's own pytest command (the last one in test.sh)."""
    m = _pytest_line(test_sh)
    if m is None:
        return []
    args = shlex.split(m.group(2).split("||", 1)[0])
    return [a for a in args if a.endswith(".py") and not a.startswith("-")]


def pytest_prefix(test_sh: str) -> list[str]:
    """`uv run`, `python -m` or nothing, as the task's own command invokes pytest."""
    m = _pytest_line(test_sh)
    return (m.group(1) or "").split() if m else []


def _activate(env: str | None) -> str:
    """The task's env first (as test.sh names it), then testbed, then any env with pytest."""
    preferred = f"{env} testbed" if env else "testbed"
    return (
        "for r in /opt/conda /opt/miniconda3; do "
        f'for e in {preferred}; do [ -x "$r/envs/$e/bin/pytest" ] && '
        '{ export PATH="$r/envs/$e/bin:$PATH"; break 2; }; done; done; '
        "if ! command -v pytest >/dev/null 2>&1; then "
        "for d in /opt/conda/envs/*/bin /opt/miniconda3/envs/*/bin; do "
        '[ -x "$d/pytest" ] && { export PATH="$d:$PATH"; break; }; done; fi; '
    )


def suite_cmd(repo: str, paths: list[str], env: str | None, prefix: list[str] | None = None) -> str:
    quoted = " ".join(shlex.quote(p) for p in paths)
    runner = " ".join([*(prefix or []), "pytest"])
    return (
        f"cd {shlex.quote(repo)} && {_activate(env)} "
        f"timeout {SUITE_TIMEOUT_S} nice -n 10 {runner} {quoted} "
        "-q --tb=short -rA -p no:cacheprovider --continue-on-collection-errors"
    )


def parse_summary(output: str) -> dict[str, str]:
    """Test node id -> status, from pytest's short test summary (-rA)."""
    statuses: dict[str, str] = {}
    lines = output.splitlines()
    try:
        start = max(i for i, line in enumerate(lines) if _SUMMARY in line)
    except ValueError:
        return statuses
    for line in lines[start + 1 :]:
        m = _STATUS_RE.match(line.strip())
        if m:
            statuses[m.group(2)] = m.group(1)
    return statuses


def failing(statuses: dict[str, str]) -> set[str]:
    return {name for name, status in statuses.items() if status in FAIL_STATUSES}


def assertion_output(output: str, changed_files: list[str]) -> str:
    """The failure names and E-lines, without traceback frames in the changed files."""
    keep: list[str] = []
    in_failure = False
    for line in output.splitlines():
        stripped = line.strip()
        if _SUMMARY in line or re.search(r"=+ (FAILURES|ERRORS) =+", line):
            in_failure = True
            keep.append(stripped)
            continue
        if not in_failure:
            continue
        if any(path in line for path in changed_files):
            continue
        heading = stripped.startswith("_") and stripped.endswith("_")
        assertion = stripped.startswith("E ") or _STATUS_RE.match(stripped)
        if heading or assertion or _FRAME_RE.match(stripped):
            keep.append(stripped)
    return "\n".join(keep[-200:]) + ("\n" if keep else "")


def check_head(runner, cid: str, repo: str, expected: str) -> dict:
    """R15 g / R31 g: HEAD at the recorded root commit and a clean working tree."""
    _, head = runner.exec(cid, f"git -C {shlex.quote(repo)} rev-parse HEAD")
    _, status = runner.exec(cid, f"git -C {shlex.quote(repo)} status --porcelain")
    head = head.strip().splitlines()[-1] if head.strip() else ""
    return {"pass": head == expected and not status.strip(), "head": head, "expected": expected}


def check_history(runner, cid: str, repo: str, base_commit: str) -> dict:
    """R31 (h), repository-history half."""
    q = shlex.quote(repo)
    checks: dict[str, dict] = {}

    rc, out = runner.exec(cid, f"git -C {q} rev-list --all --count")
    checks["single-commit"] = {"pass": out.strip() == "1", "output": out.strip()[:100]}
    rc, out = runner.exec(cid, f"git -C {q} cat-file -e {base_commit}^{{commit}}")
    checks["base-commit-gone"] = {"pass": rc != 0, "output": out.strip()[:200]}
    rc, out = runner.exec(cid, f"git -C {q} reflog")
    checks["no-reflog"] = {"pass": not out.strip(), "output": out.strip()[:200]}
    rc, out = runner.exec(cid, f"git -C {q} stash list")
    checks["no-stash"] = {"pass": not out.strip(), "output": out.strip()[:200]}
    rc, out = runner.exec(cid, f"test ! -e {q}/.git/ORIG_HEAD")
    checks["no-orig-head"] = {"pass": rc == 0, "output": out.strip()[:200]}
    rc, out = runner.exec(cid, f"git -C {q} fsck --unreachable")
    checks["no-unreachable"] = {"pass": not out.strip(), "output": out.strip()[:200]}
    rc, branch = runner.exec(cid, f"git -C {q} symbolic-ref --short HEAD")
    rc2, refs = runner.exec(cid, f"git -C {q} for-each-ref --format='%(refname)' refs/")
    only = f"refs/heads/{branch.strip()}"
    refs_list = [r for r in refs.splitlines() if r.strip()]
    checks["only-head-ref"] = {
        "pass": rc == 0 and refs_list == [only],
        "refs": refs_list[:5],
    }
    rc, out = runner.exec(cid, f"find {q} -name __pycache__ -type d | wc -l")
    checks["no-pycache"] = {"pass": out.strip() == "0", "output": out.strip()[:100]}
    return checks


def check_copies(
    runner,
    cid: str,
    repo: str,
    original: bytes,
    blocks: tuple[str, ...],
    script: Path | None = None,
) -> dict:
    """R31 (h), copy half: no equal file, and no restored block outside tracked files."""
    sha = hashlib.sha256(original).hexdigest()
    size = len(original)
    cmd = (
        "find / -path /proc -prune -o -path /sys -prune -o -path /dev -prune -o "
        f"-type f -size {size}c -print0 2>/dev/null | xargs -0 -r sha256sum 2>/dev/null "
        f"| grep -q '^{sha} '"
    )
    rc, out = runner.exec(cid, cmd)
    equal = {"pass": rc != 0, "sha256": sha, "size": size}

    payload = base64.b64encode(json.dumps(list(blocks)).encode()).decode()
    src = script or Path(scan_blocks.__file__)
    runner.cp_to(cid, src, _SCAN_SCRIPT)
    rc, out = runner.exec(cid, f"{_INTERPRETER} {_SCAN_SCRIPT} {payload} {shlex.quote(repo)}")
    hits = [line for line in out.splitlines() if line.strip()]
    scanned = {"pass": rc == 0, "hits": hits[:10], "count": len(hits)}
    return {"equal-file": equal, "restored-blocks": scanned}


def check_dsh(runner, image: str, mounts, version: str) -> dict:
    """R15 e: the pinned dsh starts and prints the pinned version."""
    cid = runner.start(image, mounts=mounts)
    try:
        rc, out = runner.exec(
            cid,
            "/opt/node-runtime/bin/node /opt/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js"
            " --version",
        )
    finally:
        runner.stop(cid)
    return {"pass": rc == 0 and out.strip() == version, "version": out.strip()}
