"""T-236 S4: BigCodeBench-Hard instruct harness for the C2/C6 head-to-head (not evidence).

Generation (one chat request per task):

    uv run python -m quant_study.bcb generate --model C2 --base-url http://127.0.0.1:8080

Evaluation, inside the pinned image with no network:

    uv run python -m quant_study.bcb evaluate --model C2

The schedule is written once, before any GPU use, by ``schedule``. The ground-truth
check (S4b) writes ``excluded.json``; ``schedule`` reads it when it exists.
"""

from __future__ import annotations

import argparse
import ast
import json
import pathlib
import re
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.request
from datetime import UTC, datetime

ROOT = pathlib.Path(__file__).resolve().parents[2]
CACHE = ROOT / "data/bench/cache/quant"
BCB = CACHE / "bcb"
H2H = CACHE / "h2h"
PROBE = ROOT / "data/bench/probe/step2/quant/h2h"
DATASET = BCB / "v0.1.4.jsonl"
SCHEDULE = PROBE / "schedule.json"

IMAGE = "bigcodebench/bigcodebench-evaluate:v0.2.4"
MODELS = ("C2", "C6")
BLOCK_SIZE = 10
BASE_SEED = 20261210
MAX_TOKENS = 32_768
REASONING_EFFORT = "high"
DATASET_NAME = "bigcode/bigcodebench-hard"
DATASET_SPLIT = "v0.1.4"
DATASET_REVISION = "298d2cc7b96612e15e47313c3603ee124cee0c1f"
DATASET_SHA256 = "73a4270b43feb81abefad7bb1b592937c768ea45c3263bedc1cabd30a9a6ce79"
SAMPLING_KEYS = (
    "temperature",
    "top_p",
    "top_k",
    "min_p",
    "presence_penalty",
    "repetition_penalty",
)
CONTAINER_LIMITS = ("--network", "none", "--cpus", "2", "--cpu-shares", "256")


def log(message: str) -> None:
    print("[" + datetime.now(UTC).strftime("%H:%M:%S") + "] " + message, flush=True)


def load_jsonl(path: pathlib.Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def thinking_sampling(path: pathlib.Path | None = None) -> dict:
    """D21's thinking-mode sampling, from the frozen model config."""
    cfg = tomllib.loads(
        (path or ROOT / "configs/bench/step2/model.toml").read_text(encoding="utf-8")
    )
    table = cfg["sampling"]["thinking"]
    return {key: table[key] for key in SAMPLING_KEYS}


def seed_for(index: int) -> int:
    """A fixed seed per kept task: the base seed plus the task's index, both models alike."""
    return BASE_SEED + index


def request_body(task: dict, index: int, sampling: dict) -> dict:
    """One chat request: the instruct prompt exactly, effort high, D21 sampling."""
    body = {
        "messages": [{"role": "user", "content": task["instruct_prompt"]}],
        "reasoning_effort": REASONING_EFFORT,
        "max_tokens": MAX_TOKENS,
        "seed": seed_for(index),
        "stream": False,
    }
    body.update(sampling)
    return body


def block_list(tasks: list[dict], size: int = BLOCK_SIZE) -> list[list[dict]]:
    return [tasks[start : start + size] for start in range(0, len(tasks), size)]


def run_order(n_blocks: int) -> list[dict]:
    """Blocks pair up; even blocks run C2 then C6, odd blocks C6 then C2."""
    runs = []
    for block in range(n_blocks):
        order = MODELS if block % 2 == 0 else MODELS[::-1]
        runs.extend({"block": block, "model": model} for model in order)
    return runs


def build_schedule(tasks: list[dict], excluded: list[str]) -> dict:
    excluded_set = set(excluded)
    kept = [task for task in tasks if task["task_id"] not in excluded_set]
    blocks = block_list(kept)
    return {
        "dataset": DATASET_NAME,
        "split": DATASET_SPLIT,
        "revision": DATASET_REVISION,
        "sha256": DATASET_SHA256,
        "seed_base": BASE_SEED,
        "block_size": BLOCK_SIZE,
        "excluded": sorted(excluded_set),
        "tasks": [
            {"index": index, "task_id": task["task_id"], "block": index // BLOCK_SIZE}
            for index, task in enumerate(kept)
        ],
        "blocks": [
            {"block": number, "task_ids": [task["task_id"] for task in block]}
            for number, block in enumerate(blocks)
        ],
        "runs": run_order(len(blocks)),
    }


def write_schedule(tasks: list[dict], excluded: list[str], path: pathlib.Path = SCHEDULE) -> dict:
    schedule = build_schedule(tasks, excluded)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(schedule, indent=2) + "\n", encoding="utf-8")
    return schedule


def result_path(model: str, task_id: str) -> pathlib.Path:
    return H2H / "raw" / model / (task_id.replace("/", "_") + ".json")


def finished(model: str, task_id: str) -> bool:
    """A pair is finished when a saved reply carries a 200; failures are retried."""
    path = result_path(model, task_id)
    if not path.exists():
        return False
    try:
        return json.loads(path.read_text(encoding="utf-8")).get("http_status") == 200
    except (OSError, json.JSONDecodeError):
        return False


def post_json(url: str, body: dict, timeout: float) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8")
    request = urllib.request.Request(url, data=data, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as error:
        return error.code, json.loads(error.read() or b"{}")


def count_tokens(base_url: str, text: str) -> int | None:
    if not text:
        return 0
    try:
        status, payload = post_json(base_url + "/tokenize", {"content": text}, 300)
    except (urllib.error.URLError, OSError, json.JSONDecodeError):
        return None
    return len(payload.get("tokens", [])) if status == 200 else None


def reply_fields(payload: dict) -> dict:
    choice = (payload.get("choices") or [{}])[0]
    message = choice.get("message") or {}
    return {
        "content": message.get("content") or "",
        "reasoning": message.get("reasoning_content") or "",
        "finish_reason": choice.get("finish_reason"),
        "usage": payload.get("usage") or {},
        "timings": payload.get("timings") or {},
    }


def generate(
    model: str,
    base_url: str,
    *,
    block: int | None = None,
    schedule_path: pathlib.Path = SCHEDULE,
    dataset_path: pathlib.Path = DATASET,
    timeout: float = 3600,
    poster=post_json,
    token_counter=count_tokens,
) -> dict:
    """Run the scheduled tasks for one model, skipping finished pairs (resume)."""
    schedule = json.loads(schedule_path.read_text(encoding="utf-8"))
    tasks = {task["task_id"]: task for task in load_jsonl(dataset_path)}
    indexes = {entry["task_id"]: entry["index"] for entry in schedule["tasks"]}
    sampling = thinking_sampling()
    counters = {"done": 0, "skipped": 0, "errors": 0}
    for entry in schedule["blocks"]:
        if block is not None and entry["block"] != block:
            continue
        for task_id in entry["task_ids"]:
            if finished(model, task_id):
                counters["skipped"] += 1
                continue
            body = request_body(tasks[task_id], indexes[task_id], sampling)
            path = result_path(model, task_id)
            path.parent.mkdir(parents=True, exist_ok=True)
            started = time.monotonic()
            recovery = {
                "model": model,
                "task_id": task_id,
                "index": indexes[task_id],
                "seed": body["seed"],
                "request": body,
                "started_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
            }
            try:
                status, payload = poster(base_url + "/v1/chat/completions", body, timeout)
            except (urllib.error.URLError, OSError) as error:
                recovery.update({"http_status": None, "error": str(error), "attempts": 1})
                path.write_text(json.dumps(recovery, indent=2) + "\n", encoding="utf-8")
                counters["errors"] += 1
                log(f"{model} {task_id}: request failed: {error}")
                continue
            fields = reply_fields(payload) if status == 200 else {}
            recovery.update(
                {
                    "http_status": status,
                    "elapsed_s": round(time.monotonic() - started, 3),
                    "ended_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
                    "response": payload,
                    **fields,
                }
            )
            if status == 200:
                recovery["reasoning_tokens"] = token_counter(base_url, fields["reasoning"])
                recovery["content_tokens"] = token_counter(base_url, fields["content"])
                counters["done"] += 1
            else:
                counters["errors"] += 1
            path.write_text(json.dumps(recovery, indent=2) + "\n", encoding="utf-8")
            log(
                f"{model} {task_id}: status={status} finish={fields.get('finish_reason')} "
                f"elapsed={recovery['elapsed_s']}s"
            )
    return counters


def sanitized_solution(code: str) -> bool:
    return bool(code and code.strip())


def failure_type(status: str, details: dict, code: str) -> str | None:
    """Map an evaluate status to pass (None) or one of the five failure types."""
    if not sanitized_solution(code):
        return "no code"
    if status == "pass":
        return None
    if status == "timeout":
        return "timeout"
    if not details:
        return "runtime error"
    if "ALL" in details:
        text = str(details["ALL"])
        if "SyntaxError" in text or "IndentationError" in text:
            return "syntax error"
        return "runtime error"
    return "test failure"


def task_results(eval_results: dict, solutions: dict) -> dict:
    """One {pass, failure} per task from an eval-results file and the sanitized code."""
    out = {}
    for task_id, entries in (eval_results.get("eval") or {}).items():
        entry = (entries or [{}])[0]
        code = solutions.get(task_id, entry.get("solution", ""))
        out[task_id] = {
            "pass": entry.get("status") == "pass" and sanitized_solution(code),
            "failure": failure_type(entry.get("status"), entry.get("details") or {}, code),
        }
    return out


def selective_ids(path: pathlib.Path = SCHEDULE) -> str:
    """The evaluate --selective_evaluate value: the schedule's kept task ids, comma-separated."""
    schedule = json.loads(path.read_text(encoding="utf-8"))
    return ",".join(entry["task_id"] for entry in schedule["tasks"])


def write_samples(model: str) -> pathlib.Path:
    """The sanitizer's input: {task_id, solution=reply text}, in schedule order."""
    schedule = json.loads(SCHEDULE.read_text(encoding="utf-8"))
    directory = H2H / "eval" / model
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / "samples.jsonl"
    with path.open("w", encoding="utf-8") as handle:
        for entry in schedule["tasks"]:
            task_id = entry["task_id"]
            result = json.loads(result_path(model, task_id).read_text(encoding="utf-8"))
            body = result.get("response") or {}
            content = reply_fields(body).get("content", "") if body else ""
            handle.write(json.dumps({"task_id": task_id, "solution": content}) + "\n")
    return path


def docker_run(
    command: list[str], work_dir: pathlib.Path, gt_cache: pathlib.Path
) -> subprocess.CompletedProcess:
    """Run the pinned image offline with the repo's container limits."""
    args = [
        "docker",
        "run",
        "--rm",
        "--entrypoint",
        "python3",
        *CONTAINER_LIMITS,
        "-v",
        f"{BCB}:/data:ro",
        "-v",
        f"{work_dir}:/work",
        "-v",
        f"{gt_cache}:/cache",
        "-e",
        "XDG_CACHE_HOME=/cache",
        "-e",
        "BIGCODEBENCH_OVERRIDE_PATH=/data/v0.1.4.jsonl",
        IMAGE,
        *command,
    ]
    return subprocess.run(args, capture_output=True, text=True)


def gt_check(work_dir: pathlib.Path | None = None) -> dict:
    """S4b: the image's ground-truth check for the hard/instruct split, offline."""
    work_dir = work_dir or H2H / "gt"
    work_dir.mkdir(parents=True, exist_ok=True)
    dummy = work_dir / "dummy.jsonl"
    dummy.write_text("", encoding="utf-8")
    gt_cache = BCB / "gt-cache"
    gt_cache.mkdir(parents=True, exist_ok=True)
    proc = docker_run(
        [
            "-m",
            "bigcodebench.evaluate",
            "--split",
            "instruct",
            "--subset",
            "hard",
            "--samples",
            "/work/dummy.jsonl",
            "--execution",
            "local",
            "--check_gt_only",
            "--parallel",
            "2",
        ],
        work_dir,
        gt_cache,
    )
    text = proc.stdout + proc.stderr
    print(text, flush=True)
    if proc.returncode != 0:
        raise SystemExit(f"ground-truth check failed with exit {proc.returncode}")
    rate = re.search(r"Groundtruth pass rate:\s*([0-9.]+)", text)
    failed: list[str] = []
    match = re.search(r"Failed tasks:\s*(\[[^\]]*\])", text)
    if match:
        failed = list(ast.literal_eval(match.group(1)))
    report = {
        "gt_pass_rate": float(rate.group(1)) if rate else None,
        "failed": failed,
        "checked_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "image": IMAGE,
    }
    (BCB / "excluded.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    return report


def excluded_tasks() -> list[str]:
    path = BCB / "excluded.json"
    return list(json.loads(path.read_text(encoding="utf-8"))["failed"]) if path.exists() else []


def evaluate(model: str) -> dict:
    """S3: sanitize with calibration, then evaluate, both inside the pinned image."""
    samples = write_samples(model)
    gt_cache = BCB / "gt-cache"
    work_dir = samples.parent
    sanitize = docker_run(
        [
            "-m",
            "bigcodebench.sanitize",
            "--samples",
            "/work/samples.jsonl",
            "--calibrate",
        ],
        work_dir,
        gt_cache,
    )
    print(sanitize.stdout + sanitize.stderr, flush=True)
    if sanitize.returncode != 0:
        raise SystemExit(f"sanitize failed with exit {sanitize.returncode}")
    sanitized = work_dir / "samples-sanitized-calibrated.jsonl"
    result_file = work_dir / "samples-sanitized-calibrated_eval_results.json"
    result_file.unlink(missing_ok=True)
    proc = docker_run(
        [
            "-m",
            "bigcodebench.evaluate",
            "--split",
            "instruct",
            "--subset",
            "hard",
            "--samples",
            "/work/" + sanitized.name,
            "--execution",
            "local",
            "--selective_evaluate",
            selective_ids(),
            "--parallel",
            "2",
            "--pass_k",
            "1",
            "--save_pass_rate=False",
        ],
        work_dir,
        gt_cache,
    )
    print(proc.stdout + proc.stderr, flush=True)
    if proc.returncode != 0:
        raise SystemExit(f"evaluate failed with exit {proc.returncode}")
    eval_results = json.loads(result_file.read_text(encoding="utf-8"))
    solutions = {row["task_id"]: row["solution"] for row in load_jsonl(sanitized)}
    results = task_results(eval_results, solutions)
    summary = {
        "model": model,
        "tasks": len(results),
        "solved": sum(1 for value in results.values() if value["pass"]),
        "failures": {},
        "generated_utc": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    for value in results.values():
        if value["failure"]:
            summary["failures"][value["failure"]] = summary["failures"].get(value["failure"], 0) + 1
    PROBE.mkdir(parents=True, exist_ok=True)
    (PROBE / f"results-{model}.json").write_text(
        json.dumps({"summary": summary, "tasks": results}, indent=2) + "\n", encoding="utf-8"
    )
    return summary


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    sub.add_parser("schedule")
    sub.add_parser("gt-check")
    generate_parser = sub.add_parser("generate")
    generate_parser.add_argument("--model", choices=MODELS, required=True)
    generate_parser.add_argument("--base-url", required=True)
    generate_parser.add_argument("--block", type=int)
    evaluate_parser = sub.add_parser("evaluate")
    evaluate_parser.add_argument("--model", choices=MODELS, required=True)
    args = parser.parse_args(argv)

    if args.action == "schedule":
        schedule = write_schedule(load_jsonl(DATASET), excluded_tasks())
        log(
            f"schedule: {len(schedule['tasks'])} tasks, "
            f"{len(schedule['blocks'])} blocks -> {SCHEDULE}"
        )
        return 0
    if args.action == "gt-check":
        report = gt_check()
        log(f"ground truth: pass rate {report['gt_pass_rate']}, failed {len(report['failed'])}")
        return 0
    if args.action == "generate":
        counters = generate(args.model, args.base_url, block=args.block)
        log(f"{args.model}: {counters}")
        return 0
    if args.action == "evaluate":
        log(str(evaluate(args.model)))
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
