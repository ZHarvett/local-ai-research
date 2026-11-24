"""Candidate loader (S1): source metadata -> cache -> canonical D12 order.

The chosen source is the E-018 pool (configs/bench/sources.toml [result]):
the 215 SWE-rebench leaderboard ids in configs/bench/pool-2026.txt. Full row
metadata is fetched from the HF rows endpoint whose exact URLs T-104 recorded
in data/bench/sources/pool-2026.json, cached under data/bench/cache/ (gitignored,
well under D19's 1 GB). Repository licences are not in the dataset (T-104 S1)
and come from the GitHub API via `gh api`, cached likewise.

The agent text is the problem statement only (R15 d): no patch, test patch or
hints. candidates.json carries ids, repositories, creation dates and licences
only — never dataset text (D17).
"""

from __future__ import annotations

import gzip
import json
import random
import re
import subprocess
import urllib.parse
import urllib.request
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
CACHE_DIR = REPO_ROOT / "data" / "bench" / "cache" / "sources"
POOL_FILE = REPO_ROOT / "configs" / "bench" / "pool-2026.txt"
POOL_EVIDENCE = REPO_ROOT / "data" / "bench" / "sources" / "pool-2026.json"
CANDIDATES_FILE = REPO_ROOT / "data" / "bench" / "sources" / "candidates.json"
SOURCE_NAME = "SWE-rebench"
SEED = 20261116

_PR_RE = re.compile(r"-(\d+)(?:_[A-Za-z0-9]+)?$")


@dataclass
class Task:
    id: str
    source: str
    repository: str  # canonical lower-case owner/name
    pr_number: int  # the pull-request/issue number the source records
    created_at: str
    image: str
    licence: str
    agent_text: str  # problem statement only (R15 d)
    fail_to_pass: list[str]
    pass_to_pass: list[str]
    base_commit: str
    reference_patch: str  # for validation only, never given to the agent


def fetch_rows(cache_dir: Path = CACHE_DIR) -> list[dict]:
    """Fetch (or reuse cached) source rows from the URLs recorded in pool-2026.json."""
    evidence = json.loads(POOL_EVIDENCE.read_text(encoding="utf-8"))
    rows: list[dict] = []
    for req in evidence["fetch"]["requests"]:
        q = urllib.parse.parse_qs(urllib.parse.urlsplit(req["url"]).query)
        cache = cache_dir / f"{q['split'][0]}-{q['offset'][0]}.json"
        if cache.exists():
            data = json.loads(cache.read_text(encoding="utf-8"))
        else:
            request = urllib.request.Request(req["url"], headers={"User-Agent": "smallbench"})
            with urllib.request.urlopen(request, timeout=120) as r:
                raw = r.read()
                if r.headers.get("Content-Encoding") == "gzip":
                    raw = gzip.decompress(raw)
            data = json.loads(raw)
            cache_dir.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(raw)
        rows.extend(item["row"] for item in data["rows"])
    return rows


def fetch_licences(repos: list[str], cache_dir: Path = CACHE_DIR) -> dict[str, str]:
    """Repository SPDX licences from the GitHub API (gh), cached and resumable."""
    cache = cache_dir / "licences.json"
    known: dict[str, str] = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {}
    for repo in sorted(set(repos)):
        if repo in known:
            continue
        p = subprocess.run(
            ["gh", "api", f"repos/{repo}/license", "--jq", ".license.spdx_id"],
            capture_output=True,
            text=True,
        )
        known[repo] = p.stdout.strip() if p.returncode == 0 and p.stdout.strip() else "unknown"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(known, indent=1) + "\n", encoding="utf-8")
    return known


def make_task(row: dict, source: str, licence: str) -> Task:
    m = _PR_RE.search(row["instance_id"])
    return Task(
        id=row["instance_id"],
        source=source,
        repository=row["repo"].lower(),
        pr_number=int(m.group(1)) if m else -1,
        created_at=row["created_at"],
        image=row["docker_image"],
        licence=licence,
        agent_text=row["problem_statement"],
        fail_to_pass=list(row["FAIL_TO_PASS"]),
        pass_to_pass=list(row["PASS_TO_PASS"]),
        base_commit=row["base_commit"],
        reference_patch=row["patch"],
    )


def order_candidates(tasks: list[Task]) -> list[Task]:
    """D12: canonicalise, de-duplicate (SWE-rebench row wins), sort, seed-shuffle."""
    best: dict[tuple[str, int], Task] = {}
    for t in sorted(tasks, key=lambda t: 0 if t.source == SOURCE_NAME else 1):
        best.setdefault((t.repository, t.pr_number), t)
    ordered = sorted(best.values(), key=lambda t: (t.source, t.id))
    random.Random(SEED).shuffle(ordered)
    return ordered


def load_tasks(cache_dir: Path = CACHE_DIR) -> list[Task]:
    """One Task per E-018 pool candidate, in the D12 order (verified vs pool-2026.txt)."""
    pool = POOL_FILE.read_text(encoding="utf-8").splitlines()
    by_id = {r["instance_id"]: r for r in fetch_rows(cache_dir)}
    missing = [i for i in pool if i not in by_id]
    if missing:
        raise ValueError(f"loader: {len(missing)} pool ids absent from source rows: {missing[:5]}")
    licences = fetch_licences([by_id[i]["repo"].lower() for i in pool], cache_dir)
    tasks = [make_task(by_id[i], SOURCE_NAME, licences[by_id[i]["repo"].lower()]) for i in pool]
    ordered = order_candidates(tasks)
    if [t.id for t in ordered] != pool:
        raise ValueError("loader: D12 order does not reproduce configs/bench/pool-2026.txt")
    return ordered


def write_candidates(tasks: list[Task], path: Path = CANDIDATES_FILE) -> None:
    """Ids, repositories, creation dates and licences only — no dataset text (D17)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    rows = [
        {"id": t.id, "repository": t.repository, "created_at": t.created_at, "licence": t.licence}
        for t in tasks
    ]
    path.write_text(json.dumps(rows, indent=1) + "\n", encoding="utf-8")


def build() -> list[Task]:
    tasks = load_tasks()
    write_candidates(tasks)
    print(f"CANDIDATES {len(tasks)}")
    return tasks
