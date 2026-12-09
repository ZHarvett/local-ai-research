"""Measurement primitives for T-230 S3 (speed, memory, KLD, CRUXEval-O)."""

from __future__ import annotations

import json
import pathlib
import subprocess
import threading
import time
import urllib.error
import urllib.request

from . import cruxeval, kld

INSTRUCTION = (
    "The text above is source code from a C++ project. Make one small code change: in the "
    "last file shown, add a bounds check to the function that copies bytes. Reply with a "
    "unified diff and one sentence saying why."
)
PROMPT_TOKENS = 32_768
TEXT_TARGET_BYTES = 300_000


def get_json(url: str, timeout: float = 60):
    with urllib.request.urlopen(url, timeout=timeout) as response:
        return json.loads(response.read())


def post_json(url: str, payload: dict, timeout: float = 1800):
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        url, data=data, headers={"Content-Type": "application/json"}, method="POST"
    )
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return json.loads(response.read())


def proc_state(pid: int) -> dict:
    stat = pathlib.Path(f"/proc/{pid}/stat").read_text()
    rest = stat[stat.rfind(")") + 2 :].split()
    values = {}
    for line in pathlib.Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith(("VmRSS:", "VmSwap:")):
            key, value, _unit = line.split()
            values[key.rstrip(":")] = int(value)
    return {
        "majflt": int(rest[9]),
        "rss_kb": values.get("VmRSS"),
        "swap_kb": values.get("VmSwap"),
    }


def build_prompt(repo: str | pathlib.Path) -> str:
    tree = pathlib.Path(repo) / "third_party/llama.cpp-scout-b13085"
    files = subprocess.run(
        ["git", "-C", str(tree), "ls-files"], capture_output=True, text=True, check=True
    ).stdout.split()
    text = []
    size = 0
    for name in sorted(files):
        try:
            raw = (tree / name).read_bytes()
        except OSError:
            continue
        if b"\0" in raw or not raw:
            continue
        chunk = f"\n===== {name} =====\n".encode() + raw
        if size + len(chunk) > TEXT_TARGET_BYTES:
            continue
        text.append(chunk)
        size += len(chunk)
    return b"".join(text).decode("utf-8", "replace")


def speed_prompt(base: str, repo: str | pathlib.Path) -> tuple[str, dict]:
    source = build_prompt(repo)
    tokens = post_json(base + "/tokenize", dict(content=source, add_special=False))["tokens"]
    ids = tokens[:PROMPT_TOKENS]
    prompt = post_json(base + "/detokenize", dict(tokens=ids))["content"]
    meta = dict(source_tokens=len(tokens), prompt_tokens=len(ids), instruction=INSTRUCTION)
    return prompt + "\n\n" + INSTRUCTION, meta


def request_with_proc(base: str, pid: int, message: str) -> dict:
    before = proc_state(pid)
    started = time.time()
    response = post_json(
        base + "/v1/chat/completions",
        dict(
            messages=[dict(role="user", content=message)],
            reasoning_effort="high",
            max_tokens=1024,
            cache_prompt=False,
            stream=False,
        ),
    )
    elapsed = time.time() - started
    after = proc_state(pid)
    timings = response["timings"]
    choice = response["choices"][0]
    return dict(
        elapsed_s=round(elapsed, 3),
        predicted_per_second=timings["predicted_per_second"],
        prompt_ms=timings["prompt_ms"],
        predicted_ms=timings["predicted_ms"],
        prompt_n=timings["prompt_n"],
        predicted_n=timings["predicted_n"],
        timings=timings,
        usage=response.get("usage"),
        finish_reason=choice.get("finish_reason"),
        content_chars=len(choice["message"].get("content") or ""),
        reasoning_chars=len(choice["message"].get("reasoning_content") or ""),
        majflt_delta=after["majflt"] - before["majflt"],
        swap_kb_delta=(after["swap_kb"] or 0) - (before["swap_kb"] or 0),
    )


def draft_acceptances(log_path: pathlib.Path) -> list[float]:
    if not log_path.exists():
        return []
    out = []
    for line in log_path.read_text(errors="replace").splitlines():
        if "draft acceptance =" in line:
            try:
                out.append(float(line.split("draft acceptance =")[1].split()[0]))
            except (IndexError, ValueError):
                continue
    return out


class VramSampler(threading.Thread):
    """Samples nvidia-smi memory.used,memory.free at 2 Hz until stopped."""

    def __init__(self):
        super().__init__(daemon=True)
        self.samples: list[tuple[int, int]] = []
        self._stop = threading.Event()

    def run(self):
        while not self._stop.is_set():
            try:
                out = subprocess.run(
                    [
                        "nvidia-smi",
                        "--query-gpu=memory.used,memory.free",
                        "--format=csv,noheader,nounits",
                    ],
                    capture_output=True,
                    text=True,
                ).stdout.splitlines()
                used, free = (int(x) for x in out[0].split(","))
                self.samples.append((used, free))
            except (OSError, ValueError, IndexError):
                pass
            self._stop.wait(0.5)

    def stop(self):
        self._stop.set()
        self.join(timeout=5)

    def summary(self) -> dict:
        if not self.samples:
            return dict(peak_used_mib=None, min_free_mib=None, samples=0)
        return dict(
            peak_used_mib=max(x[0] for x in self.samples),
            min_free_mib=min(x[1] for x in self.samples),
            samples=len(self.samples),
        )


def crux_run(
    base: str,
    items: list[dict],
    out_path: pathlib.Path,
    log=print,
) -> dict:
    """Run all 800 items; falls back to non-thinking sampling on a 400."""
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sampling = dict(reasoning_effort="off", temperature=0.0)
    fallback = False
    results = []
    for index, item in enumerate(items):
        payload = dict(
            messages=[
                dict(
                    role="user",
                    content=cruxeval.make_direct_output_prompt(item["code"], item["input"]),
                )
            ],
            max_tokens=512,
            stream=False,
            **sampling,
        )
        try:
            response = post_json(base + "/v1/chat/completions", payload, timeout=600)
        except urllib.error.HTTPError as error:
            body = error.read().decode("utf-8", "replace")
            if (
                error.code == 400
                and not fallback
                and ("reasoning_effort" in body or "temperature" in body)
            ):
                fallback = True
                sampling = dict(
                    reasoning_effort="off",
                    temperature=0.7,
                    top_p=0.80,
                    top_k=20,
                    min_p=0.0,
                    presence_penalty=1.5,
                    repetition_penalty=1.0,
                )
                payload.update(sampling)
                response = post_json(base + "/v1/chat/completions", payload, timeout=600)
            else:
                raise
        text = response["choices"][0]["message"].get("content") or ""
        correct = cruxeval.score(text, item["output"])
        results.append(dict(id=item.get("id", str(index)), correct=correct))
        if (index + 1) % 50 == 0:
            log(f"  crux {index + 1}/{len(items)} correct={sum(r['correct'] for r in results)}")
    out_path.write_text(
        "\n".join(json.dumps(record) for record in results) + "\n", encoding="utf-8"
    )
    correct = sum(1 for record in results if record["correct"])
    return dict(
        items=len(results),
        correct=correct,
        accuracy=correct / len(results) if results else 0.0,
        non_thinking_sampling=fallback,
        results_path=str(out_path),
    )


def perplexity(
    binary: str,
    model: str,
    corpus: pathlib.Path,
    cache_mib: int,
    logits_path: pathlib.Path,
    is_base: bool,
    log_path: pathlib.Path,
) -> dict:
    command = [
        binary,
        "-m",
        model,
        "-c",
        str(kld.CONTEXT),
        "-f",
        str(corpus),
        "-ngl",
        "99",
        "-cmoe",
        "--moe-cache-mib",
        str(cache_mib),
        "-ot",
        "per_layer_token_embd.weight=CPU",
        "--lazy-mode",
        "on",
        "-fa",
        "on",
        "-ctk",
        "f16",
        "-ctv",
        "f16",
        "-b",
        "4096",
        "-ub",
        "4096",
    ]
    if is_base:
        command += ["--save-all-logits", str(logits_path)]
    else:
        command += ["--kl-divergence", "--kl-divergence-base", str(logits_path)]
    started = time.time()
    with log_path.open("w", encoding="utf-8") as handle:
        completed = subprocess.run(command, stdout=handle, stderr=subprocess.STDOUT)
    text = log_path.read_text(errors="replace")
    if completed.returncode != 0:
        raise RuntimeError(f"llama-perplexity exited {completed.returncode}: {log_path}")
    elapsed = round(time.time() - started, 1)
    if is_base:
        if "Final estimate: PPL" not in text or not logits_path.exists():
            raise RuntimeError(f"base run wrote no logits or PPL: {log_path}")
        return dict(
            mean_kld=0.0,
            kld_99=0.0,
            same_top_p=100.0,
            ppl_ratio=1.0,
            seconds=elapsed,
            reference=True,
        )
    parsed = kld.parse_summary(text)
    parsed["seconds"] = elapsed
    return parsed


def load_cruxeval(path: pathlib.Path) -> list[dict]:
    return cruxeval.load_items(path)
