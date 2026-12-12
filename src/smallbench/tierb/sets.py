"""The Tier B set manifest (T-248): write and verify data/bench/sets/tierb.json.

``write`` reads data/bench/admission/tierb-records.jsonl, keeps the newest record
per task (append-only file order: the newest line wins) and lists the admitted
tasks in that file's order (T-220 appends them in the seed-20261208 admission
order). ``verify`` checks the manifest against the records, the image index and
the per-task directories under data/bench/tierb/ (T-220 S3).
"""

from __future__ import annotations

import json
from pathlib import Path

from ..admit.job import latest_records, read_records
from ..sets import list_sha256
from ..tasks.loader import REPO_ROOT
from .hub import HUB_ROOT, hub_sha256

RECORDS_FILE = REPO_ROOT / "data" / "bench" / "admission" / "tierb-records.jsonl"
SETS_FILE = REPO_ROOT / "data" / "bench" / "sets" / "tierb.json"
TASK_DIR = REPO_ROOT / "data" / "bench" / "tierb"
IMAGES_INDEX = REPO_ROOT / "data" / "bench" / "images" / "index.json"
RECORDS_KEY = "data/bench/admission/tierb-records.jsonl"
TASK_FIELDS = ("id", "repository", "image_id", "licence", "source_task")
CHECKS = "abcdefghi"
# The files T-220 S3 writes for an admitted task, in data/bench/tierb/<id>/.
TASK_FILES = (
    "statement.md",
    "bug.patch",
    "fix.patch",
    "fail_to_pass.json",
    "pass_to_pass.json",
    "source_task.txt",
    "licence.txt",
    "generation_date.txt",
)


def _admission(record: dict) -> bool:
    return (record.get("verdict") or record.get("status")) == "admitted"


def _all_pass(value) -> bool:
    """A check passes only when present and explicitly true."""
    if isinstance(value, dict):
        if "pass" in value:
            return bool(value["pass"])
        return bool(value) and all(_all_pass(v) for v in value.values())
    return value is True


def build_set(records_path: Path = RECORDS_FILE) -> dict:
    admitted = [r for r in latest_records(read_records(records_path)) if _admission(r)]
    if not admitted:
        raise ValueError("no Tier B task is admitted")
    tasks = [
        {
            "id": r["task"],
            "repository": r.get("repository"),
            "image_id": r.get("image_id"),
            "licence": r.get("licence"),
            "source_task": r.get("source_task"),
        }
        for r in admitted
    ]
    return {
        "tasks": tasks,
        "records": RECORDS_KEY,
        "records_file": RECORDS_KEY,
        "sha256": list_sha256(tasks),
    }


def write(records_path: Path = RECORDS_FILE, sets_path: Path = SETS_FILE) -> dict:
    manifest = build_set(records_path)
    sets_path.parent.mkdir(parents=True, exist_ok=True)
    sets_path.write_text(json.dumps(manifest, indent=1) + "\n", encoding="utf-8")
    return manifest


def verify(
    sets_path: Path = SETS_FILE,
    records_path: Path = RECORDS_FILE,
    images_path: Path = IMAGES_INDEX,
    task_dir: Path = TASK_DIR,
    hub_root: Path | None = None,
) -> list[str]:
    """Every problem found; empty list = the manifest verifies."""
    hub_root = hub_root or REPO_ROOT / HUB_ROOT
    try:
        data = json.loads(sets_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        return [f"{sets_path.name}: unreadable: {e}"]
    keys = {"tasks", "records", "records_file", "sha256"}
    if not isinstance(data, dict) or set(data) != keys:
        return [f"{sets_path.name}: want exactly the keys tasks, records, records_file and sha256"]
    tasks = data["tasks"]
    if not isinstance(tasks, list) or any(
        not isinstance(t, dict) or set(t) != set(TASK_FIELDS) for t in tasks
    ):
        return [f"{sets_path.name}: tasks must be objects with exactly {list(TASK_FIELDS)}"]
    if any(not isinstance(t[field], str) for t in tasks for field in TASK_FIELDS):
        return [f"{sets_path.name}: every task field must be a string"]

    problems: list[str] = []
    if data["sha256"] != list_sha256(tasks):
        problems.append(f"{sets_path.name}: sha256 does not match the tasks list")
    for key in ("records", "records_file"):
        named = Path(data[key])
        if not named.is_absolute():
            named = REPO_ROOT / named
        if named.resolve() != records_path.resolve():
            problems.append(f"{sets_path.name}: {key} does not name {RECORDS_KEY}")

    ids: set[str] = set()
    for t in tasks:
        if t["id"] in ids:
            problems.append(f"{t['id']}: listed more than once")
        ids.add(t["id"])
        for name in TASK_FILES:
            if not (task_dir / t["id"] / name).is_file():
                problems.append(f"{t['id']}: missing data/bench/tierb/{t['id']}/{name}")

    try:
        index = json.loads(images_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        problems.append(f"{images_path.name}: unreadable: {e}")
        index = {}

    latest = {r["task"]: r for r in latest_records(read_records(records_path))}
    for t in tasks:
        record = latest.get(t["id"])
        if record is None or not _admission(record):
            problems.append(f"{t['id']}: newest record is not an admission")
            continue
        checks = record.get("checks") or {}
        if not all(_all_pass(checks.get(c)) for c in CHECKS):
            problems.append(f"{t['id']}: newest record does not record all R31 checks passing")
        if t["image_id"] != record.get("image_id"):
            problems.append(f"{t['id']}: image_id differs from the admission record")
        if t["image_id"] not in index:
            problems.append(f"{t['id']}: image_id {t['image_id']} is not in the image index")
        expected = (hub_root / t["id"]).resolve()
        if not record.get("hub_dir") or Path(record["hub_dir"]).resolve() != expected:
            problems.append(f"{t['id']}: hub_dir does not point at {expected}")
        elif not expected.is_dir():
            problems.append(f"{t['id']}: hub is missing at {expected}")
        elif record.get("hub_sha256") != hub_sha256(expected):
            problems.append(f"{t['id']}: hub_sha256 does not match the hub at {expected}")

    for task_id, record in latest.items():
        if _admission(record) and task_id not in ids:
            problems.append(f"{task_id}: admitted record is missing from the list")
    return problems
