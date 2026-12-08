"""R31 (h) restored-block scan; copied into the candidate image and run there.

    python3 smallbench-scan-blocks.py <base64 {"blocks": [...]}> <repo>

Exit 0 when no untracked file contains a restored block, 1 when one does (paths
printed), 2 on bad input. `scan_blocks` is also called directly by the tests on a
temporary tree.

shortcut: files over max_bytes are not scanned as text (a source copy is far smaller), and
.git is skipped because its objects are compressed and can never match a text block.
"""

from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
from pathlib import Path

SKIP_DIRS = {"/proc", "/sys", "/dev"}
MAX_BYTES = 5_000_000


def tracked_files(repo: str) -> set[str]:
    out = subprocess.run(
        ["git", "-C", repo, "ls-files", "-z"], capture_output=True, check=True
    ).stdout
    return {os.path.join(repo, name) for name in out.decode("utf-8", "replace").split("\0") if name}


def scan_blocks(
    blocks,
    repo: str,
    tracked: set[str] | None = None,
    root: str = "/",
    extra_skip: tuple[str, ...] = (),
) -> list[str]:
    wanted = {block for block in blocks if block}
    tracked = tracked_files(repo) if tracked is None else tracked
    skip = {os.path.realpath(path) for path in (*extra_skip, __file__)}
    repo_real = os.path.realpath(repo)
    git_dir = os.path.join(repo_real, ".git")
    hits: list[str] = []
    for base, dirs, files in os.walk(root, topdown=True):
        if base in SKIP_DIRS or any(base.startswith(d + "/") for d in SKIP_DIRS):
            dirs[:] = []
            continue
        dirs[:] = [d for d in dirs if os.path.join(base, d) != git_dir]
        for name in files:
            path = os.path.join(base, name)
            if path in tracked or os.path.realpath(path) in skip:
                continue
            try:
                if os.path.getsize(path) > MAX_BYTES:
                    continue
                text = Path(path).read_bytes().decode("utf-8", "ignore")
            except OSError:
                continue
            lines = [line.strip() for line in text.splitlines()]
            for i in range(len(lines)):
                if "\n".join(lines[max(i - 1, 0) : i + 2]) in wanted:
                    hits.append(path)
                    break
    return hits


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: smallbench-scan-blocks.py <base64 blocks> <repo>", file=sys.stderr)
        return 2
    try:
        blocks = json.loads(base64.b64decode(argv[1]))
    except (ValueError, json.JSONDecodeError):
        return 2
    repo = argv[2]
    hits = scan_blocks(blocks, repo)
    for path in hits:
        print(path)
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
