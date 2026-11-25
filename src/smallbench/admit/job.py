"""The admission job (S3): candidates.json order, D12 sets, append-only records.

`admit run` is resumable (processed tasks are skipped), stops at the D12 limits
(10 dev + 60 milestone admitted, or 100 candidates processed) or the end of the
list, sleeps while a benchmark night or llama-server runs, and prints a
heartbeat line every 60 seconds. Records are append-only (shared rule 3).
E-022 rule 3: re-runs append a record marked rerun:"E-022"; the newest record per
task id decides that task's outcome, and re-runs do not count against the 100 cap.
"""

from __future__ import annotations

import contextlib
import json
import os
import subprocess
import threading
import time
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path

from ..images import ArchiveError, ImageManager, SsdCapError
from ..images.manager import StorageError, default_limits
from ..tasks.loader import CANDIDATES_FILE, REPO_ROOT, Task, load_tasks
from .checks import (
    HUB_CACHE,
    ContainerRunner,
    check_abc,
    check_agent_text,
    check_base_commit,
    check_dsh,
    ensure_hub,
    verifier_timeout,
)

RECORDS_PATH = REPO_ROOT / "data" / "bench" / "admission" / "records.jsonl"
STATE_PATH = REPO_ROOT / "data" / "bench" / "cache" / "admission" / "state.json"
EVIDENCE_ROOT = REPO_ROOT / "data" / "bench" / "cache" / "admission"
DEV_TARGET = 10
MILESTONE_TARGET = 60
PROCESSED_CAP = 100
DEV_REPO_LIMIT = 2
MILESTONE_REPO_LIMIT = 3
CHECKS = "abcdefg"


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def read_records(path: Path = RECORDS_PATH) -> list[dict]:
    if not path.exists():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def latest_records(records: list[dict]) -> list[dict]:
    """E-022 rule 3b: the newest record per task id (append-only file order)."""
    return list({r["task"]: r for r in records}.values())


def append_record(record: dict, path: Path = RECORDS_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
        f.flush()
        os.fsync(f.fileno())


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


def _busy() -> bool:
    """A benchmark night (R12) or a llama-server is running."""
    night = subprocess.run(["pgrep", "-f", "smallbench campaign run"], capture_output=True)
    server = subprocess.run(["pgrep", "-x", "llama-server"], capture_output=True)
    return night.returncode == 0 or server.returncode == 0


class Heartbeat:
    def __init__(self, interval: float = 60.0):
        self.op = "starting"
        self.interval = interval
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            print(f"HEARTBEAT {_now()} op={self.op}", flush=True)

    def __enter__(self) -> Heartbeat:
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._stop.set()


def admit_one(
    task: Task,
    mgr: ImageManager,
    runner: ContainerRunner,
    hub_root: Path,
    max_parallel: int,
    evidence_root: Path = EVIDENCE_ROOT,
) -> tuple[dict, dict, str]:
    """Run R15 (a)-(g) for one task; return (checks, image info, verdict)."""
    checks: dict = {"d": check_agent_text(task)}
    hub_dir = ensure_hub(task.id, hub_root)
    info = mgr.ensure(task.image)
    checks["f"] = {
        "pass": (
            info["size_bytes"] <= mgr.limits["image_max_gb"] * 1e9
            and bool(info.get("registry_digest"))
        ),
        "image_id": info["image_id"],
        "registry_digest": info.get("registry_digest"),
        "size_bytes": info["size_bytes"],
    }
    cid = runner.start(
        info["name"],
        mounts=(
            (REPO_ROOT / "third_party" / "node-runtime", "/opt/node-runtime"),
            (REPO_ROOT / "third_party" / "node", "/opt/dsh"),
        ),
    )
    try:
        checks["g"] = check_base_commit(runner, cid, task.base_commit)
        checks["e"] = check_dsh(runner, cid)
    finally:
        runner.stop(cid)
    checks.update(
        check_abc(
            task,
            hub_dir,
            runner,
            info["name"],
            verifier_timeout(hub_dir),
            max_parallel,
            evidence_dir=evidence_root / task.id,
        )
    )
    verdict = "admitted" if all(checks[c]["pass"] for c in CHECKS) else "rejected"
    return checks, info, verdict


def run(
    *,
    records_path: Path = RECORDS_PATH,
    state_path: Path = STATE_PATH,
    candidates_path: Path = CANDIDATES_FILE,
    mgr: ImageManager | None = None,
    runner_factory=ContainerRunner,
    hub_root: Path = HUB_CACHE,
    sleep=time.sleep,
    tasks: dict[str, Task] | None = None,
    evidence_root: Path = EVIDENCE_ROOT,
    busy=_busy,
) -> str:
    limits = default_limits()
    max_parallel = int(limits["max_parallel_containers"])
    if tasks is None:
        tasks = {t.id: t for t in load_tasks()}
    candidates = json.loads(candidates_path.read_text(encoding="utf-8"))
    records = latest_records(read_records(records_path))
    processed = {r["task"] for r in records}
    dev = [r for r in records if r.get("set") == "dev"]
    milestone = [r for r in records if r.get("set") == "milestone"]
    repo_dev = Counter(r["repository"] for r in dev)
    repo_milestone = Counter(r["repository"] for r in milestone)
    mgr = mgr or ImageManager()
    state_path.parent.mkdir(parents=True, exist_ok=True)
    state_path.write_text(json.dumps({"pid": os.getpid(), "started": _now()}), encoding="utf-8")
    stop_reason = "end-of-list"
    with Heartbeat() as hb:
        for cand in candidates:
            if len(dev) >= DEV_TARGET and len(milestone) >= MILESTONE_TARGET:
                stop_reason = "limits"
                break
            if len(processed) >= PROCESSED_CAP:
                stop_reason = "processed-cap"
                break
            if cand["id"] in processed:
                continue
            while busy():
                hb.op = "waiting-night"
                sleep(30)
            hb.op = f"admit {cand['id']}"
            task = tasks[cand["id"]]
            t0 = time.monotonic()
            reason = None
            try:
                checks, info, verdict = admit_one(
                    task, mgr, runner_factory(), hub_root, max_parallel, evidence_root
                )
            except SsdCapError:
                stop_reason = "ssd-cap"
                break
            except ArchiveError:
                stop_reason = "archive-unavailable"
                break
            except StorageError:
                # E-022 rule 4: a gate failure stops the job without a record;
                # rejecting the task would repeat the ENOSPC selection bias.
                stop_reason = "storage-gate"
                break
            except Exception as e:  # image pull failed after retries, container failed, ...
                checks = {c: {"pass": False, "detail": str(e)} for c in CHECKS}
                info, verdict, reason = {}, "rejected", f"error: {e}"
            assigned = None
            if verdict == "admitted":
                if len(dev) < DEV_TARGET and repo_dev[task.repository] < DEV_REPO_LIMIT:
                    assigned = "dev"
                elif (
                    len(milestone) < MILESTONE_TARGET
                    and repo_milestone[task.repository] < MILESTONE_REPO_LIMIT
                ):
                    assigned = "milestone"
                try:
                    checks["f"]["archive"] = mgr.save_archive(info["image_id"])
                except ArchiveError:
                    stop_reason = "archive-unavailable"
                    break
            else:
                with contextlib.suppress(Exception):
                    mgr.remove(task.image)
            record = {
                "time": _now(),
                "task": task.id,
                "repository": task.repository,
                "verdict": verdict,
                "set": assigned,
                "checks": checks,
                "image_id": info.get("image_id"),
                "registry_digest": info.get("registry_digest"),
                "size_bytes": info.get("size_bytes"),
                "licence": task.licence,
                "minutes": round((time.monotonic() - t0) / 60, 2),
            }
            if reason:
                record["reason"] = reason
            append_record(record, records_path)
            processed.add(task.id)
            if assigned == "dev":
                dev.append(record)
                repo_dev[task.repository] += 1
            elif assigned == "milestone":
                milestone.append(record)
                repo_milestone[task.repository] += 1
    state_path.write_text(
        json.dumps({"pid": os.getpid(), "stop_reason": stop_reason, "ended": _now()}),
        encoding="utf-8",
    )
    print(
        f"ADMISSION STOP reason={stop_reason} processed={len(processed)} "
        f"dev={len(dev)} milestone={len(milestone)}",
        flush=True,
    )
    return stop_reason


def status(
    *,
    records_path: Path = RECORDS_PATH,
    state_path: Path = STATE_PATH,
    candidates_path: Path = CANDIDATES_FILE,
) -> str:
    records = latest_records(read_records(records_path))
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    n = len(records)
    dev = sum(1 for r in records if r.get("set") == "dev")
    milestone = sum(1 for r in records if r.get("set") == "milestone")
    admitted = sum(1 for r in records if r["verdict"] == "admitted")
    rejected = sum(1 for r in records if r["verdict"] == "rejected")
    if state.get("pid") and not state.get("ended") and _pid_alive(state["pid"]):
        st, reason = "RUNNING", "running"
    elif not records and not state:
        st, reason = "NOT-STARTED", "none"
    elif dev >= DEV_TARGET and milestone >= MILESTONE_TARGET:
        st, reason = "COMPLETE", "limits"
    elif n >= PROCESSED_CAP:
        st, reason = "COMPLETE", "processed-cap"
    elif n >= len(json.loads(candidates_path.read_text(encoding="utf-8"))):
        st, reason = "COMPLETE", "end-of-list"
    else:
        st, reason = "STOPPED", state.get("stop_reason", "interrupted")
    return (
        f"ADMISSION {st} processed={n} admitted={admitted} dev={dev} "
        f"milestone={milestone} rejected={rejected} reason={reason}"
    )


def verify(
    *,
    records_path: Path = RECORDS_PATH,
    state_path: Path = STATE_PATH,
    candidates_path: Path = CANDIDATES_FILE,
) -> int:
    """Fast, read-only: 0 only if COMPLETE and every dev/milestone record passes R15."""
    if not status(
        records_path=records_path, state_path=state_path, candidates_path=candidates_path
    ).startswith("ADMISSION COMPLETE"):
        return 1
    for r in latest_records(read_records(records_path)):
        if r.get("set") in ("dev", "milestone") and (
            r["verdict"] != "admitted"
            or not all(r["checks"].get(c, {}).get("pass") for c in CHECKS)
        ):
            return 1
    return 0
