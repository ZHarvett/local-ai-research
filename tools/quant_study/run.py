"""T-230 S3: measure configurations C1 to C7 on the scout build (not evidence).

Run detached under the GPU lock:

    scripts/run-detached.sh --gpu quant-study -- env PYTHONPATH=tools \
        uv run python -m quant_study.run
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from datetime import UTC, datetime, timedelta

REPO = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

from quant_study import corpus as corpus_mod  # noqa: E402
from quant_study import kld as kld_mod  # noqa: E402
from quant_study import measure  # noqa: E402
from smallbench import ledger  # noqa: E402

CACHE = REPO / "data/bench/cache/quant"
PROBE = REPO / "data/bench/probe/step2/quant"
MODELS = REPO / "models/qwen4/quant-study"
LEDGER = REPO / "data/bench/gpu-ledger-step2.jsonl"
GPU_FLAG = REPO / "data/bench/cache/gpu-busy"
BINARY = REPO / "third_party/llama.cpp-scout-b13085/build/bin/llama-server"
PPL_BINARY = REPO / "third_party/llama.cpp-scout-b13085/build/bin/llama-perplexity"
PORT = 8080
FLOOR_BYTES = 30 * 1024**3
CORPUS_TOKENS = 32_768
VOCAB = 248_320
CACHES = [12_288, 11_264, 10_240, 9_216, 8_192, 7_168, 6_144, 5_120, 4_096]

ISTA_REV = "5ad37d0645bfce69cab202c1077fad1243e25bed"
UNS_REV = "3260a77d6f04ad2a5b227b1915b6a1d148140fad"
ISTA_URL = "https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF/resolve/" + ISTA_REV + "/"
UNS_URL = "https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/resolve/" + UNS_REV + "/"
D21_DIR = REPO / "models/qwen4/252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c/UD-Q4_K_XL"
D21_TRUNK = D21_DIR / "Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf"
D21_ENGRAM = D21_DIR / "Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf"

CONFIGS = [
    dict(
        id="C1",
        trunk=str(D21_TRUNK),
        engram=str(D21_ENGRAM),
        size_bytes=36_239_364_384,
        download=None,
        built_in_head="Q5_K",
    ),
    dict(
        id="C2",
        trunk_name="Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf",
        url=ISTA_URL,
        sha256="6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033",
        size_bytes=15_537_914_144,
        engram=str(D21_ENGRAM),
        built_in_head="Q4_K",
    ),
    dict(
        id="C3",
        reuse_from="C2",
        trunk_name="Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf",
        url=ISTA_URL,
        sha256="6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033",
        size_bytes=15_537_914_144,
        engram_name="ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf",
        engram_url=ISTA_URL,
        engram_sha256="537fac733dd303202d4d13e517fd27eb0726b4e6452a45ae6540fa5db067ba0e",
        engram_bytes=21_760_487_616,
        built_in_head="Q4_K",
    ),
    dict(
        id="C4",
        trunk_name="Qwen4-35B-A3B-GSQ-RCO-IQ3_S-00001-of-00002.gguf",
        url=ISTA_URL,
        sha256="4177fa7433d4f4d98a079d2520ae85316151ed883b2a2f2fd1ab05d18c2d73c6",
        size_bytes=16_613_949_728,
        engram=str(D21_ENGRAM),
        built_in_head="Q4_K",
    ),
    dict(
        id="C5",
        trunk_name="Qwen4-35B-A3B-GSQ-RCO-Q2_K_XL-00001-of-00002.gguf",
        url=ISTA_URL,
        sha256="a8b4b6a39d44fb17547b1fecf2882d59cd9b49de3c2c67ac666c2cbccfc28de8",
        size_bytes=14_462_927_136,
        engram=str(D21_ENGRAM),
        built_in_head="Q4_K",
    ),
    dict(
        id="C6",
        trunk_name="UD-IQ3_XXS/Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf",
        url=UNS_URL,
        sha256="baf836c679dd4613b4a91948a70e9aa7ca7ce4f5195083f9e46b60b6c0cd9f30",
        size_bytes=17_214_963_808,
        engram=str(D21_ENGRAM),
        built_in_head="Q4_K",
    ),
    dict(
        id="C7",
        trunk_name="UD-Q3_K_XL/Qwen4-35B-A3B-UD-Q3_K_XL-00001-of-00002.gguf",
        url=UNS_URL,
        sha256="8f74f0d5a9dda914c5dc2046249002d529cdbb84155559514921779d68b61810",
        size_bytes=19_360_743_520,
        engram=str(D21_ENGRAM),
        built_in_head="Q4_K",
    ),
]


def log(message: str) -> None:
    print("[" + datetime.now(UTC).strftime("%H:%M:%S") + "] " + message, flush=True)


def sha256_file(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(8 * 1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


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
    if shutil.disk_usage("/mnt/data").free < 20 * 1024**3:
        raise SystemExit("E-022: /mnt/data below 20 GB free")


def download(url: str, rel_path: str, dest: pathlib.Path, sha256: str, size: int) -> None:
    if dest.exists() and dest.stat().st_size == size and sha256_file(dest) == sha256:
        log("  present " + dest.name)
        return
    free = shutil.disk_usage("/mnt/data").free
    if free - size < FLOOR_BYTES:
        raise SystemExit("free space would fall below 30 GB: " + str(free) + " - " + str(size))
    dest.parent.mkdir(parents=True, exist_ok=True)
    partial = dest.with_name(dest.name + ".part")
    log("  download " + dest.name + " " + str(round(size / 1024**3, 2)) + " GiB")
    with (
        urllib.request.urlopen(url + rel_path, timeout=300) as response,
        partial.open("wb") as handle,
    ):
        copied = 0
        for block in iter(lambda: response.read(8 * 1024 * 1024), b""):
            handle.write(block)
            copied += len(block)
    if copied != size or sha256_file(partial) != sha256:
        partial.unlink(missing_ok=True)
        raise SystemExit("download verification failed: " + dest.name)
    partial.replace(dest)
    gpu_busy()


def link_engram(config_dir: pathlib.Path, trunk_name: str, engram: pathlib.Path) -> pathlib.Path:
    stem = trunk_name.replace("-00001-of-00002.gguf", "")
    link = config_dir / (stem + "-00002-of-00002.gguf")
    link.parent.mkdir(parents=True, exist_ok=True)
    if link.is_symlink() or link.exists():
        link.unlink()
    link.symlink_to(engram)
    return link


def server_toml(path: pathlib.Path, model: pathlib.Path, cache: int, mtp: bool) -> None:
    spec = 'spec_type = "draft-mtp"\nspec_draft_n_max = 1\n' if mtp else ""
    path.write_text(
        'profile = "tuned"\n'
        "binary = " + json.dumps(str(BINARY)) + "\n"
        "model = " + json.dumps(str(model)) + "\n"
        "context = 65536\n"
        'host = "127.0.0.1"\n'
        "port = " + str(PORT) + "\n"
        "cpu_moe = true\n"
        "moe_cache_mib = " + str(cache) + "\n"
        "batch = 4096\n"
        "ubatch = 4096\n"
        'cache_type_k = "f16"\n'
        'cache_type_v = "f16"\n'
        'flash_attn = "on"\n'
        "parallel = 1\n"
        "cache_ram = 2048\n" + spec
    )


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


def start_server(toml: pathlib.Path, run_id: str) -> tuple[int, pathlib.Path, float]:
    preflight()
    started = time.time()
    completed = subprocess.run(
        [
            "bash",
            "scripts/launch-server-step2.sh",
            "--run-id",
            run_id,
            "--health-timeout",
            "900",
            str(toml),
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


def ledger_start(what: str, reserve_minutes: float) -> str:
    return ledger.start(what, reserve_minutes, path=LEDGER, kind="quant")


def ledger_end(start_id: str) -> None:
    ledger.end(start_id, path=LEDGER)


def median(values: list[float]) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


def attempt_config(config: dict, model: pathlib.Path, cache: int, mtp: bool) -> tuple[bool, dict]:
    cid = config["id"]
    toml = CACHE / (cid + "-" + str(cache) + "-mtp" + ("on" if mtp else "off") + ".toml")
    server_toml(toml, model, cache, mtp)
    now = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    run_id = "quant-" + cid + "-c" + str(cache) + "-mtp" + ("on" if mtp else "off") + "-" + now
    start_id = ledger_start("quant " + run_id, 30)
    try:
        pid, run_dir, load_s = start_server(toml, run_id)
    except RuntimeError as error:
        ledger_end(start_id)
        return False, dict(cache=cache, outcome="start-fail", error=str(error)[-400:])
    gpu_busy()
    base = "http://127.0.0.1:" + str(PORT)
    try:
        prompt, prompt_meta = measure.speed_prompt(base, REPO)
        warm = measure.request_with_proc(base, pid, prompt)
        return True, dict(
            cache=cache,
            outcome="ok",
            load_s=round(load_s, 2),
            run_dir=str(run_dir),
            pid=pid,
            prompt=prompt_meta,
            ledger_id=start_id,
            warmup=dict(
                predicted_per_second=warm["predicted_per_second"],
                prompt_ms=warm["prompt_ms"],
            ),
        )
    except Exception as error:  # noqa: BLE001 - a died server is a failed attempt
        stop_server(run_dir)
        ledger_end(start_id)
        return False, dict(cache=cache, outcome="workload-fail", error=repr(error)[-400:])


def run_config(config: dict, resume: bool) -> dict:
    cid = config["id"]
    out_path = PROBE / (cid + ".json")
    if resume and out_path.exists():
        log(cid + ": already measured, skipping")
        return json.loads(out_path.read_text())
    preflight()
    gpu_busy()
    config_dir = MODELS / cid
    config_dir.mkdir(parents=True, exist_ok=True)
    cache_attempts = []
    trunk_name = config.get("trunk_name")
    if trunk_name and not config.get("reuse_from"):
        trunk = config_dir / trunk_name
        download(config["url"], trunk_name, trunk, config["sha256"], config["size_bytes"])
    if config.get("engram_name"):
        engram_rel = config["engram_name"]
        engram = config_dir / pathlib.Path(engram_rel).name
        download(
            config["engram_url"],
            engram_rel,
            engram,
            config["engram_sha256"],
            config["engram_bytes"],
        )
    if config.get("reuse_from"):
        source = MODELS / config["reuse_from"] / trunk_name
        trunk = config_dir / trunk_name
        trunk.parent.mkdir(parents=True, exist_ok=True)
        if trunk.is_symlink() or trunk.exists():
            trunk.unlink()
        trunk.symlink_to(source)
    if trunk_name:
        engram_path = (
            config_dir / pathlib.Path(config["engram_name"]).name
            if config.get("engram_name")
            else pathlib.Path(config["engram"])
        )
        link_engram(config_dir, trunk_name, engram_path)
        model = trunk
    else:
        model = pathlib.Path(config["trunk"])

    sampler = measure.VramSampler()
    sampler.start()
    chosen = None
    for cache in CACHES:
        log(cid + ": attempt cache=" + str(cache) + " MiB")
        start_index = len(sampler.samples)
        ok, attempt = attempt_config(config, model, cache, mtp=True)
        attempt["min_free_mib"] = min(
            (free for _used, free in sampler.samples[start_index:]), default=None
        )
        attempt["sample_index"] = start_index
        cache_attempts.append(attempt)
        if ok and attempt["min_free_mib"] is not None and attempt["min_free_mib"] >= 512:
            chosen = attempt
            break
        if ok:
            stop_server(pathlib.Path(attempt["run_dir"]))
            ledger_end(attempt["ledger_id"])
    if chosen is None:
        sampler.stop()
        result = dict(
            id=cid,
            fit=False,
            attempts=cache_attempts,
            note="does not fit at 4,096 MiB",
        )
        out_path.write_text(json.dumps(result, indent=2) + "\n")
        return result

    cache = chosen["cache"]
    base = "http://127.0.0.1:" + str(PORT)
    pid = chosen["pid"]
    run_dir = pathlib.Path(chosen["run_dir"])
    log(cid + ": measuring at cache=" + str(cache) + " MiB")
    summary = dict(
        id=cid,
        fit=True,
        model=str(model),
        engram=str(config.get("engram_name") or config.get("engram")),
        built_in_head=config["built_in_head"],
        cache_mib=cache,
        load_s=chosen["load_s"],
        attempts=cache_attempts,
    )
    try:
        prompt, prompt_meta = measure.speed_prompt(base, REPO)
        summary["prompt"] = prompt_meta
        if cid == "C1":
            log("C1: building corpus from the two s2-scout proxy logs")
            proxy_dir = REPO / "data/bench/transcripts/s2-scout"
            proxies = [
                "pandas-dev__pandas-64104__B__0__a1.proxy.jsonl",
                "oemof__tespy-921__B__0__a1.proxy.jsonl",
            ]
            plain = []
            for name in proxies:
                target = CACHE / name
                subprocess.run(
                    ["zstd", "-dc", str(proxy_dir / (name + ".zst")), "-o", str(target)],
                    check=True,
                    capture_output=True,
                )
                plain.append(str(target))
            corpus_meta = corpus_mod.build_corpus(
                base,
                plain,
                CACHE / "corpus.txt",
            )
            summary["corpus"] = corpus_meta
            (CACHE / "corpus.json").write_text(json.dumps(corpus_meta, indent=2) + "\n")
        requests = [measure.request_with_proc(base, pid, prompt) for _ in range(5)]
        summary["speed"] = requests
        summary["decode_median"] = median([r["predicted_per_second"] for r in requests])
        summary["prefill_median"] = median([r["prompt_ms"] for r in requests])
        summary["draft_acceptance"] = measure.draft_acceptances(run_dir / "server.log")[-5:]
        summary["draft_acceptance_median"] = median(summary["draft_acceptance"])
        summary["rss_kb_after_speed"] = measure.proc_state(pid)["rss_kb"]
        summary["majflt_delta"] = sum(r["majflt_delta"] for r in requests)
        summary["swap_kb_delta"] = sum(r["swap_kb_delta"] for r in requests)
    finally:
        ledger_end(chosen["ledger_id"])
        stop_server(run_dir)

    log(cid + ": MTP off")
    off_start = ledger_start("quant " + cid + " mtp-off", 15)
    run_dir_off = None
    try:
        toml = CACHE / (cid + "-" + str(cache) + "-mtpoff.toml")
        server_toml(toml, model, cache, mtp=False)
        pid_off, run_dir_off, _load = start_server(
            toml, "quant-" + cid + "-mtpoff-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        )
        off_requests = [measure.request_with_proc(base, pid_off, prompt) for _ in range(3)]
        summary["speed_mtp_off"] = off_requests
        summary["decode_median_mtp_off"] = median([r["predicted_per_second"] for r in off_requests])
    finally:
        ledger_end(off_start)
        if run_dir_off is not None:
            stop_server(run_dir_off)

    window = sampler.samples[chosen.get("sample_index", 0) :]
    summary["vram"] = dict(
        peak_used_mib=max((used for used, _free in window), default=None),
        min_free_mib=min((free for _used, free in window), default=None),
        samples=len(window),
    )
    sampler.stop()

    corpus_path = CACHE / "corpus.txt"
    if not corpus_path.exists():
        raise SystemExit("corpus.txt is missing; C1 must build it first")
    free = shutil.disk_usage("/mnt/data").free
    tokens, estimate, shortened = kld_mod.fit_tokens(CORPUS_TOKENS, VOCAB, free)
    summary["kld_size"] = dict(tokens=tokens, estimate_bytes=estimate, shortened=shortened)
    base_kld = CACHE / "base.kld"
    kld_start = ledger_start("quant " + cid + " kld", 15)
    try:
        preflight()
        summary["kld"] = measure.perplexity(
            str(PPL_BINARY),
            str(model),
            corpus_path,
            cache,
            base_kld,
            is_base=cid == "C1",
            log_path=PROBE / (cid + "-perplexity.log"),
        )
    finally:
        ledger_end(kld_start)

    crux_start = ledger_start("quant " + cid + " crux", 30)
    run_dir_crux = None
    try:
        toml = CACHE / (cid + "-" + str(cache) + "-crux.toml")
        server_toml(toml, model, cache, mtp=True)
        pid_crux, run_dir_crux, _load = start_server(
            toml, "quant-" + cid + "-crux-" + datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
        )
        items = measure.load_cruxeval(CACHE / "cruxeval.jsonl")
        summary["crux"] = measure.crux_run(base, items, PROBE / (cid + "-crux.jsonl"), log)
    finally:
        if run_dir_crux is not None:
            stop_server(run_dir_crux)
        ledger_end(crux_start)

    out_path.write_text(json.dumps(summary, indent=2) + "\n")
    log(cid + ": done decode=" + str(summary.get("decode_median")))
    return summary


def remove_config_files(config_dir: pathlib.Path) -> None:
    """Remove a configuration's files, never following symlinks out of the study dir."""
    if not config_dir.is_dir() or config_dir.is_symlink():
        return
    for path in config_dir.iterdir():
        if path.is_dir() and not path.is_symlink():
            shutil.rmtree(path)
        else:
            path.unlink(missing_ok=True)


def cleanup(config: dict) -> None:
    cid = config["id"]
    if cid in ("C1", "C2"):
        return
    remove_config_files(MODELS / cid)
    if cid == "C3":
        remove_config_files(MODELS / "C2")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--configs", default=",".join(c["id"] for c in CONFIGS))
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()
    selected = {part.strip() for part in args.configs.split(",") if part.strip()}
    CACHE.mkdir(parents=True, exist_ok=True)
    PROBE.mkdir(parents=True, exist_ok=True)
    MODELS.mkdir(parents=True, exist_ok=True)
    gpu_busy()
    for config in CONFIGS:
        if config["id"] not in selected:
            continue
        log("=== " + config["id"] + " ===")
        run_config(config, args.resume)
        cleanup(config)
    gpu_busy()
    log("all selected configurations done")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
