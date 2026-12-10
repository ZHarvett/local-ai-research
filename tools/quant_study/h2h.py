"""T-237 S2: C2/C6 BigCodeBench-Hard generation driver (not evidence).

Run detached under the GPU lock:

    scripts/run-detached.sh --gpu h2h-stage1 -- env PYTHONPATH=tools \
        uv run python -m quant_study.h2h

One ledger pair and one server per (block, model) run of
data/bench/probe/step2/quant/h2h/schedule.json, a discarded warm-up request, then T-236's
harness for the block. Finished configuration-task pairs are skipped on a rerun.
"""

from __future__ import annotations

import contextlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import threading
import time
from datetime import UTC, datetime, timedelta

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from quant_study import bcb, measure  # noqa: E402
from smallbench import ledger  # noqa: E402

ROOT = REPO
SCRATCH = ROOT / "data/bench/cache/scratch"
H2H = ROOT / "data/bench/cache/quant/h2h"
SCHEDULE = ROOT / "data/bench/probe/step2/quant/h2h/schedule.json"
LEDGER = ROOT / "data/bench/gpu-ledger-step2.jsonl"
GPU_FLAG = ROOT / "data/bench/cache/gpu-busy"
PORT = 8080
BASE_URL = "http://127.0.0.1:" + str(PORT)
PER_MODEL_HOURS = 4.5
QUANT_CAP_HOURS = 30.0
RESERVE_MINUTES = 30
FLOOR_BYTES = 30 * 1024**3


def log(message: str) -> None:
    line = "[" + datetime.now(UTC).strftime("%H:%M:%S") + "] " + message
    print(line, flush=True)


def utc_stamp() -> str:
    return datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")


def gpu_busy() -> None:
    expiry = datetime.now(UTC) + timedelta(minutes=20)
    GPU_FLAG.write_text(expiry.strftime("%Y-%m-%dT%H:%M:%SZ") + "\n")


def preflight() -> None:
    link = subprocess.run(
        [
            "nvidia-smi",
            "--query-gpu=pcie.link.gen.max,pcie.link.width.max",
            "--format=csv,noheader",
        ],
        capture_output=True,
        text=True,
    ).stdout.strip()
    if link != "4, 8":
        raise SystemExit("E-019 idle link check failed: " + repr(link))
    if shutil.disk_usage("/").free < 10 * 1024**3:
        raise SystemExit("E-022: root below 10 GB free")
    if shutil.disk_usage("/mnt/data").free < FLOOR_BYTES:
        raise SystemExit("T-237: /mnt/data below 30 GB free")


def server_env() -> dict:
    env = dict(os.environ)
    env.update(
        LLAMA_ARG_OVERRIDE_TENSOR="per_layer_token_embd.weight=CPU",
        LLAMA_ARG_LAZY_MODE="on",
        LLAMA_ARG_JINJA="1",
        LLAMA_ARG_TEMPERATURE="1.0",
        LLAMA_ARG_TOP_P="0.95",
        LLAMA_ARG_TOP_K="20",
        LLAMA_ARG_MIN_P="0.0",
        LLAMA_ARG_PRESENCE_PENALTY="0.0",
        LLAMA_ARG_REPEAT_PENALTY="1.0",
    )
    return env


def server_toml(model: str) -> pathlib.Path:
    return SCRATCH / ("h2h-" + model + "-server.toml")


def start_server(model: str, block: int) -> tuple[int, pathlib.Path, float]:
    preflight()
    started = time.time()
    run_id = "h2h-" + model + "-b" + str(block) + "-" + utc_stamp()
    completed = subprocess.run(
        [
            "bash",
            "scripts/launch-server-step2.sh",
            "--run-id",
            run_id,
            "--health-timeout",
            "900",
            str(server_toml(model)),
        ],
        capture_output=True,
        text=True,
        env=server_env(),
    )
    elapsed = time.time() - started
    if completed.returncode != 0:
        raise RuntimeError((completed.stderr or completed.stdout).strip()[-800:])
    match = re.search(r"server healthy: pid=(\d+)", completed.stdout)
    run_match = re.search(r"run-dir: (\S+)", completed.stdout)
    if match is None or run_match is None:
        raise RuntimeError("cannot parse launcher output: " + completed.stdout[-800:])
    return int(match.group(1)), pathlib.Path(run_match.group(1)), elapsed


def stop_server(run_dir: pathlib.Path) -> None:
    subprocess.run(
        ["bash", "scripts/stop-server.sh", "--timeout", "30", str(run_dir)],
        capture_output=True,
        text=True,
    )


def warmup(base_url: str) -> None:
    body = {
        "messages": [{"role": "user", "content": "Reply with the word ready."}],
        "max_tokens": 16,
        "temperature": 0.0,
        "stream": False,
    }
    bcb.post_json(base_url + "/v1/chat/completions", body, 1800)


class RssSampler(threading.Thread):
    """Samples RSS and swap of the server process every 2 s until stopped."""

    def __init__(self, pid: int):
        super().__init__(daemon=True)
        self.pid = pid
        self.majflt_start: int | None = None
        self.peak_rss_kb = 0
        self.max_swap_kb = 0
        self._stop = threading.Event()

    def run(self):
        while not self._stop.is_set():
            try:
                state = measure.proc_state(self.pid)
            except OSError:
                break
            if self.majflt_start is None:
                self.majflt_start = state["majflt"]
            self.peak_rss_kb = max(self.peak_rss_kb, state["rss_kb"] or 0)
            self.max_swap_kb = max(self.max_swap_kb, state["swap_kb"] or 0)
            self._stop.wait(2)

    def stop(self) -> dict:
        self._stop.set()
        self.join(timeout=10)
        majflt_end = None
        with contextlib.suppress(OSError):
            majflt_end = measure.proc_state(self.pid)["majflt"]
        return {
            "peak_rss_kb": self.peak_rss_kb or None,
            "majflt_delta": (
                None
                if self.majflt_start is None or majflt_end is None
                else majflt_end - self.majflt_start
            ),
            "max_swap_kb": self.max_swap_kb,
        }


def block_tasks(block: int, schedule_path: pathlib.Path = SCHEDULE) -> list[dict]:
    schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
    entry = next(item for item in schedule["blocks"] if item["block"] == block)
    return [{"task_id": task_id, "block": block} for task_id in entry["task_ids"]]


def unfinished(model: str, block: int, schedule_path: pathlib.Path = SCHEDULE) -> list[str]:
    return [
        task["task_id"]
        for task in block_tasks(block, schedule_path)
        if not bcb.finished(model, task["task_id"])
    ]


def infrastructure(task_id: str, model: str) -> bool:
    """An R27 infrastructure error: no response or a 5xx."""
    path = bcb.result_path(model, task_id)
    if not path.exists():
        return True
    try:
        status = json.loads(path.read_text(encoding="utf-8")).get("http_status")
    except (OSError, json.JSONDecodeError):
        return True
    return status is None or 500 <= int(status) < 600


def retry_once(model: str, block: int, log_fn=log) -> list[str]:
    """Re-run the block's infrastructure failures once, with the same seeds.

    ``bcb.generate`` skips tasks whose saved reply has a 200, so a second call re-sends only
    the failed ones and rebuilds the identical request body from the schedule's seed rule.
    """
    failed = [task_id for task_id in unfinished(model, block) if infrastructure(task_id, model)]
    if failed:
        log_fn(
            f"{model} block {block}: retrying {len(failed)} infrastructure failure(s): "
            + ",".join(failed)
        )
        bcb.generate(model, BASE_URL, block=block)
    return failed


def ledger_records() -> list[dict]:
    if not LEDGER.exists():
        return []
    return [
        json.loads(line) for line in LEDGER.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def model_hours(model: str, records: list[dict] | None = None) -> float:
    """GPU hours this card has recorded for one model, from its quant ledger pairs."""
    records = ledger_records() if records is None else records
    starts = {
        record["id"]: record.get("what", "")
        for record in records
        if record.get("op") == "start" and record.get("kind") == "quant"
    }
    prefix = "quant h2h " + model + " "
    total = 0.0
    for record in records:
        if record.get("op") != "end":
            continue
        what = starts.get(record.get("id"), "")
        if what.startswith(prefix):
            total += record.get("seconds") or 0.0
    return total / 3600.0


def quant_hours(records: list[dict] | None = None) -> float:
    """The uncounted quant kind's total, counting an unfinished start as its reservation."""
    records = ledger_records() if records is None else records
    seconds = 0.0
    open_starts = {
        record["id"]: record
        for record in records
        if record.get("op") == "start" and record.get("kind") == "quant"
    }
    for record in records:
        if record.get("op") == "end" and record.get("kind") == "quant":
            seconds += record.get("seconds") or 0.0
            open_starts.pop(record.get("id"), None)
    for record in open_starts.values():
        seconds += (record.get("reserve_minutes") or 0.0) * 60.0
    return seconds / 3600.0


def write_status(**fields) -> None:
    path = H2H / "run-status.json"
    status = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    status.update(fields)
    status["updated_utc"] = datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    path.write_text(json.dumps(status, indent=2) + "\n", encoding="utf-8")


def run_block(model: str, block: int) -> dict:
    """One server, one warm-up, one block of tasks; records the run's server statistics."""
    if not unfinished(model, block):
        log(f"{model} block {block}: all tasks finished, skipping")
        return {"model": model, "block": block, "skipped": True}
    preflight()
    gpu_busy()
    stats_path = H2H / "runs" / f"{model}-block{block}.json"
    stats: dict = {"model": model, "block": block, "started_utc": utc_stamp()}
    start_id = ledger.start(
        f"quant h2h {model} block {block}", RESERVE_MINUTES, path=LEDGER, kind="quant"
    )
    stats["ledger_id"] = start_id
    sampler = measure.VramSampler()
    rss = None
    run_dir = None
    try:
        pid, run_dir, load_s = start_server(model, block)
        sampler.start()
        rss = RssSampler(pid)
        rss.start()
        gpu_busy()
        stats.update({"server_pid": pid, "run_dir": str(run_dir), "load_s": round(load_s, 2)})
        warmup(BASE_URL)
        counters = bcb.generate(model, BASE_URL, block=block)
        retried = retry_once(model, block)
        stats["retried"] = retried
        stats["counters"] = counters
        alive = pathlib.Path(f"/proc/{pid}").exists()
        stats["server_alive_after_block"] = alive
        for value in measure.draft_acceptances(run_dir / "server.log")[-10:]:
            stats.setdefault("draft_acceptance", []).append(value)
        stats["mtp"] = "on, depth 1"
    finally:
        if rss is not None:
            stats.update(rss.stop())
        if sampler.is_alive():
            sampler.stop()
        stats["vram"] = sampler.summary()
        if run_dir is not None:
            stop_server(run_dir)
        ledger.end(start_id, path=LEDGER)
        stats["ended_utc"] = utc_stamp()
        stats_path.parent.mkdir(parents=True, exist_ok=True)
        stats_path.write_text(json.dumps(stats, indent=2) + "\n", encoding="utf-8")
        gpu_busy()
    log(
        f"{model} block {block}: counters={stats.get('counters')} "
        f"vram={stats['vram'].get('min_free_mib')} MiB free"
    )
    return stats


def paired_complete(block: int) -> bool:
    return all(not unfinished(model, block) for model in bcb.MODELS)


def main() -> int:
    H2H.mkdir(parents=True, exist_ok=True)
    schedule = json.loads(SCHEDULE.read_text(encoding="utf-8"))
    gpu_busy()
    write_status(state="running", started_utc=utc_stamp())
    log(f"h2h stage 1: {len(schedule['runs'])} scheduled runs")

    for run in schedule["runs"]:
        block, model = run["block"], run["model"]
        if not unfinished(model, block):
            log(f"{model} block {block}: all tasks finished, skipping")
            continue
        if quant_hours() + 2 * RESERVE_MINUTES / 60.0 > QUANT_CAP_HOURS:
            log("stop: the next block could pass the quant cap")
            write_status(state="escalate", reason="quant cap", quant_hours=round(quant_hours(), 3))
            return 4
        try:
            stats = run_block(model, block)
        except (RuntimeError, OSError) as error:
            log(f"stop: {model} block {block} server failure: {error}")
            write_status(state="escalate", reason="server crash " + model, error=str(error)[-400:])
            return 3
        write_status(
            state="running",
            block=block,
            model=model,
            last=stats.get("counters"),
            c2_hours=round(model_hours("C2"), 3),
            c6_hours=round(model_hours("C6"), 3),
            quant_hours=round(quant_hours(), 3),
        )
        if stats.get("server_alive_after_block") is False:
            log(f"stop: {model} server died during block {block}")
            write_status(state="escalate", reason="server crash " + model)
            return 3
        if paired_complete(block):
            c2, c6 = model_hours("C2"), model_hours("C6")
            if max(c2, c6) >= PER_MODEL_HOURS:
                log(
                    f"stop: block {block} paired, per-model limit reached "
                    f"(C2={c2:.2f} h, C6={c6:.2f} h)"
                )
                write_status(
                    state="stopped",
                    reason="per-model 4.5 h",
                    c2_hours=round(c2, 3),
                    c6_hours=round(c6, 3),
                    quant_hours=round(quant_hours(), 3),
                )
                return 0

    log("h2h stage 1: every scheduled run finished")
    write_status(
        state="done",
        reason="all blocks finished",
        c2_hours=round(model_hours("C2"), 3),
        c6_hours=round(model_hours("C6"), 3),
        quant_hours=round(quant_hours(), 3),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
