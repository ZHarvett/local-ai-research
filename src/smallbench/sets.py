"""D12 set manifests (T-110 S2): dev, milestone (campaign order) and the reserved pool.

``write`` materialises data/bench/sets/{dev,milestone,reserved}.json from candidates.json
(already in the D12 order) and the admission records: admitted tasks go to the set the
admission job assigned, in candidate order; candidates with no admission record were never
processed and form the reserved pool. Each manifest is {"tasks": [...], "sha256": ...} where
the sha256 is over the canonical JSON of the tasks list (sorted keys, compact separators).
dev/milestone tasks carry id, repository, image_id, licence; reserved tasks id, repository only.

``verify`` checks the manifests are well formed, disjoint, within the repository limits
(dev <= 2, milestone <= 3 per repository), in candidate order, and consistent with the
admission records. The set a manifest belongs to is its filename stem.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SETS_DIR = REPO_ROOT / "data" / "bench" / "sets"
CANDIDATES_FILE = REPO_ROOT / "data" / "bench" / "sources" / "candidates.json"
RECORDS_FILE = REPO_ROOT / "data" / "bench" / "admission" / "records.jsonl"
REPO_LIMITS = {"dev": 2, "milestone": 3}
TASK_FIELDS = {
    "dev": {"id", "repository", "image_id", "licence"},
    "milestone": {"id", "repository", "image_id", "licence"},
    "reserved": {"id", "repository"},
}


def list_sha256(tasks: list[dict]) -> str:
    canonical = json.dumps(tasks, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _read_records(path: Path) -> dict[str, dict]:
    """The latest admission record per task (records.jsonl is append-only)."""
    by_task: dict[str, dict] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                by_task[r["task"]] = r
    return by_task


def build_sets(candidates: list[dict], records: dict[str, dict]) -> dict[str, dict]:
    order = {c["id"]: k for k, c in enumerate(candidates)}
    assigned = [
        r
        for r in records.values()
        if r["verdict"] == "admitted" and r.get("set") in REPO_LIMITS and r["task"] in order
    ]
    manifests: dict[str, dict] = {}
    for kind in REPO_LIMITS:
        rows = sorted((r for r in assigned if r["set"] == kind), key=lambda r: order[r["task"]])
        manifests[kind] = {
            "tasks": [
                {
                    "id": r["task"],
                    "repository": r["repository"],
                    "image_id": r["image_id"],
                    "licence": r["licence"],
                }
                for r in rows
            ]
        }
    manifests["reserved"] = {
        "tasks": [
            {"id": c["id"], "repository": c["repository"]}
            for c in candidates
            if c["id"] not in records
        ]
    }
    for m in manifests.values():
        m["sha256"] = list_sha256(m["tasks"])
    return manifests


def write_sets(
    candidates_path: Path = CANDIDATES_FILE,
    records_path: Path = RECORDS_FILE,
    out_dir: Path = SETS_DIR,
) -> dict[str, Path]:
    candidates = json.loads(candidates_path.read_text(encoding="utf-8"))
    manifests = build_sets(candidates, _read_records(records_path))
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = {}
    for kind, manifest in manifests.items():
        p = out_dir / f"{kind}.json"
        p.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
        paths[kind] = p
    return paths


def verify(
    paths: list[Path],
    records_path: Path = RECORDS_FILE,
    candidates_path: Path = CANDIDATES_FILE,
) -> list[str]:
    """Every problem found; empty list = the manifests verify."""
    problems: list[str] = []
    manifests: dict[str, dict] = {}
    for p in paths:
        kind = p.stem
        if kind not in TASK_FIELDS:
            problems.append(
                f"{p.name}: cannot tell the set from the filename (dev/milestone/reserved)"
            )
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as e:
            problems.append(f"{p.name}: unreadable: {e}")
            continue
        if not isinstance(data, dict) or set(data) != {"tasks", "sha256"}:
            problems.append(f"{p.name}: want exactly the keys tasks and sha256")
            continue
        tasks = data["tasks"]
        if not isinstance(tasks, list) or any(
            not isinstance(t, dict) or set(t) != TASK_FIELDS[kind] for t in tasks
        ):
            problems.append(
                f"{p.name}: tasks must be objects with exactly {sorted(TASK_FIELDS[kind])}"
            )
            continue
        if data["sha256"] != list_sha256(tasks):
            problems.append(f"{p.name}: sha256 does not match the tasks list")
        manifests[kind] = data

    seen: dict[str, str] = {}
    for kind, data in manifests.items():
        for t in data["tasks"]:
            if t["id"] in seen:
                problems.append(f"{t['id']}: in both {seen[t['id']]} and {kind}")
            seen[t["id"]] = kind

    for kind, limit in REPO_LIMITS.items():
        if kind not in manifests:
            continue
        for repo, n in Counter(t["repository"] for t in manifests[kind]["tasks"]).items():
            if n > limit:
                problems.append(f"{kind}: repository {repo} has {n} tasks (limit {limit})")

    records = _read_records(records_path)
    for kind in REPO_LIMITS:
        if kind not in manifests:
            continue
        listed = {t["id"] for t in manifests[kind]["tasks"]}
        for t in manifests[kind]["tasks"]:
            r = records.get(t["id"])
            if r is None or r["verdict"] != "admitted" or r.get("set") != kind:
                problems.append(f"{kind}: {t['id']} has no admitted record assigned to {kind}")
                continue
            for field in ("repository", "image_id", "licence"):
                if t[field] != r.get(field):
                    problems.append(f"{kind}: {t['id']} {field} differs from the admission record")
        for tid, r in records.items():
            if r["verdict"] == "admitted" and r.get("set") == kind and tid not in listed:
                problems.append(f"{kind}: admitted record {tid} is missing from the manifest")
    if "reserved" in manifests:
        for t in manifests["reserved"]["tasks"]:
            if t["id"] in records:
                problems.append(f"reserved: {t['id']} was processed (has an admission record)")

    if candidates_path.exists():
        order = {
            c["id"]: k
            for k, c in enumerate(json.loads(candidates_path.read_text(encoding="utf-8")))
        }
        for kind in REPO_LIMITS:
            if kind not in manifests:
                continue
            ids = [t["id"] for t in manifests[kind]["tasks"]]
            if any(i not in order for i in ids):
                problems.append(f"{kind}: a task is absent from candidates.json")
            elif ids != sorted(ids, key=lambda i: order[i]):
                problems.append(f"{kind}: tasks are not in the D12 candidate order")
    return problems
