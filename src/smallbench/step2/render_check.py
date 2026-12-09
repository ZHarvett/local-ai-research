"""Render check for the Step 1 milestone report (T-209 S1).

The Step 1 report must render identically to the committed data/bench/analysis/milestone.json
except for the keys listed in docs/bench/step2/render-ignore-keys.txt, which hold only the time
of rendering. Every later card that changes a Step 1 file runs `smallbench step2 render-check`.
"""

from __future__ import annotations

import contextlib
import io
import json
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
IGNORE_FILE = REPO_ROOT / "docs" / "bench" / "step2" / "render-ignore-keys.txt"
COMMITTED = REPO_ROOT / "data" / "bench" / "analysis" / "milestone.json"


def read_ignore(path: Path = IGNORE_FILE) -> list[str]:
    """Dotted paths, one per line; blank lines and # comments are skipped."""
    if not path.exists():
        return []
    out = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            out.append(line)
    return out


def diff_paths(rendered, committed, prefix: str = "") -> list[str]:
    """Every dotted path whose value (or presence) differs, including nested list items."""
    out: list[str] = []
    if isinstance(rendered, dict) and isinstance(committed, dict):
        for key in sorted(set(rendered) | set(committed)):
            path = f"{prefix}.{key}" if prefix else key
            if key not in rendered or key not in committed:
                out.append(path)
            else:
                out += diff_paths(rendered[key], committed[key], path)
    elif isinstance(rendered, list) and isinstance(committed, list):
        if len(rendered) != len(committed):
            out.append(f"{prefix}.length" if prefix else "length")
        for i in range(min(len(rendered), len(committed))):
            out += diff_paths(rendered[i], committed[i], f"{prefix}[{i}]")
    elif rendered != committed or type(rendered) is not type(committed):
        out.append(prefix)
    return out


def render_into_temp(root: Path = REPO_ROOT) -> tuple[Path, Path]:
    """Render the milestone report into a fresh /tmp directory; return (dir, json path)."""
    from .. import report

    out = Path(tempfile.mkdtemp(prefix="smallbench-render-check-", dir="/tmp"))
    with contextlib.redirect_stdout(io.StringIO()):
        report.analyze_campaign("milestone", root=root, out_dir=out)
    return out, out / "milestone.json"


def check(root: Path = REPO_ROOT, committed: Path = COMMITTED, ignore: Path = IGNORE_FILE) -> int:
    """Print RENDER-CHECK ... and return 0 (identical apart from ignored keys) or 1."""
    _, rendered_path = render_into_temp(root)
    if not committed.exists():
        print(f"RENDER-CHECK different {committed} missing")
        return 1
    rendered = json.loads(rendered_path.read_text(encoding="utf-8"))
    old = json.loads(committed.read_text(encoding="utf-8"))
    ignored = set(read_ignore(ignore))
    diffs = diff_paths(rendered, old)
    ignored_diffs = [p for p in diffs if p in ignored]
    remaining = [p for p in diffs if p not in ignored]
    if remaining:
        print("RENDER-CHECK different " + ", ".join(remaining))
        return 1
    print(f"RENDER-CHECK identical ignored={len(ignored_diffs)}")
    return 0


def write_ignore(path: Path = IGNORE_FILE, committed: Path = COMMITTED) -> None:
    """Record every differing key (T-209 S1, run once)."""
    _, rendered_path = render_into_temp()
    rendered = json.loads(rendered_path.read_text(encoding="utf-8"))
    old = json.loads(committed.read_text(encoding="utf-8"))
    diffs = diff_paths(rendered, old)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\n".join(diffs) + "\n", encoding="utf-8")
