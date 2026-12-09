"""Load a Step 2 run's task from its campaign's set manifest (T-209 S4).

The manifest is data/bench/sets/<campaign without the s2- prefix>.json unless a campaign
plan names another. It may carry ``records`` (the records file it names; default
data/bench/admission/records.jsonl). The newest record per task wins (append-only files).
"""

from __future__ import annotations

import json
import tomllib
from dataclasses import dataclass
from pathlib import Path

from ..admit.checks import ensure_hub, verifier_timeout
from ..tasks.loader import load_tasks

REPO_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_RECORDS = "data/bench/admission/records.jsonl"


class TaskError(ValueError):
    pass


@dataclass
class Step2Task:
    id: str
    image: str
    image_id: str | None
    hub_dir: Path
    problem: str
    hub_env: dict
    eval_timeout: int


def manifest_path(campaign: str, root: Path = REPO_ROOT) -> Path:
    name = campaign[3:] if campaign.startswith("s2-") else campaign
    return root / "data" / "bench" / "sets" / f"{name}.json"


def latest_records(path: Path) -> dict[str, dict]:
    by_task: dict[str, dict] = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                rec = json.loads(line)
                by_task[rec["task"]] = rec  # append-only: the newest line wins
    return by_task


def load_campaign_task(
    campaign: str,
    task_id: str,
    root: Path = REPO_ROOT,
    *,
    hub=ensure_hub,
) -> Step2Task:
    manifest_file = manifest_path(campaign, root)
    if not manifest_file.exists():
        raise TaskError(f"{manifest_file} missing: the campaign's set manifest")
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    entry = next((t for t in manifest.get("tasks", []) if t["id"] == task_id), None)
    if entry is None:
        raise TaskError(f"task {task_id} is not in {manifest_file}")
    records_file = manifest.get("records", DEFAULT_RECORDS)
    records_path = Path(records_file)
    if not records_path.is_absolute():
        records_path = root / records_path
    record = latest_records(records_path).get(task_id)
    if record is None:
        raise TaskError(f"task {task_id} has no record in {records_path}")
    if record.get("verdict") != "admitted" and record.get("status") != "admitted":
        raise TaskError(f"task {task_id} is not admitted (R15/R31)")
    image = entry.get("image") or record.get("image")
    if image is None:
        source = next((t for t in load_tasks() if t.id == task_id), None)
        if source is None:
            raise TaskError(f"task {task_id} has no image in the manifest, record or source set")
        image = source.image
    hub_dir = entry.get("hub_dir") or record.get("hub_dir")
    hub_dir = Path(hub_dir) if hub_dir else hub(task_id, root / "data/bench/cache/hub")
    config = json.loads((hub_dir / "tests/config.json").read_text(encoding="utf-8"))
    hub_env = tomllib.loads((hub_dir / "task.toml").read_text(encoding="utf-8")).get(
        "environment", {}
    )
    return Step2Task(
        id=task_id,
        image=image,
        image_id=record.get("image_id") or entry.get("image_id"),
        hub_dir=hub_dir,
        problem=config["problem_statement"],
        hub_env=hub_env,
        eval_timeout=verifier_timeout(hub_dir),
    )
