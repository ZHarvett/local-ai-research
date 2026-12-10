"""T-232 quant-study controls (not evidence): templates, code.txt and perplexity runs."""

from __future__ import annotations

import argparse
import ctypes
import difflib
import hashlib
import json
import pathlib
import re
import struct
import subprocess
import time
from datetime import UTC, datetime

from quant_study import run as study

TREE = study.REPO / "third_party/llama.cpp-scout-b13085"
OUT = study.PROBE / "controls"
CODE_TXT = study.CACHE / "code.txt"
CODE_JSON = study.CACHE / "code.json"
CONTEXT = 4096
CHUNKS = 4
CODE_TOKENS = 16_384
FLOOR_BYTES = 30 * 1024**3
SOURCE_SUFFIXES = {".c", ".cc", ".cpp", ".cxx", ".h", ".hh", ".hpp", ".hxx"}
CACHES = {"C1": 7168, "C5": 8192, "C7": 7168}

T_U8, T_I8, T_U16, T_I16, T_U32, T_I32, T_F32, T_BOOL = range(8)
T_STR, T_ARR, T_U64, T_I64, T_F64 = 8, 9, 10, 11, 12
FIXED = {
    T_U8: 1,
    T_I8: 1,
    T_U16: 2,
    T_I16: 2,
    T_U32: 4,
    T_I32: 4,
    T_F32: 4,
    T_BOOL: 1,
    T_U64: 8,
    T_I64: 8,
    T_F64: 8,
}


def log(message: str) -> None:
    print("[" + datetime.now(UTC).strftime("%H:%M:%S") + "] " + message, flush=True)


class _Reader:
    def __init__(self, handle):
        self.handle = handle

    def read(self, size: int) -> bytes:
        data = self.handle.read(size)
        if len(data) != size:
            raise EOFError("truncated GGUF metadata")
        return data

    def u32(self) -> int:
        return struct.unpack("<I", self.read(4))[0]

    def u64(self) -> int:
        return struct.unpack("<Q", self.read(8))[0]

    def string(self) -> bytes:
        return self.read(self.u64())

    def skip(self, kind: int) -> None:
        if kind in FIXED:
            self.read(FIXED[kind])
        elif kind == T_STR:
            self.string()
        elif kind == T_ARR:
            element, count = self.u32(), self.u64()
            for _ in range(count):
                self.skip(element)
        else:
            raise ValueError(f"unknown GGUF type {kind}")


def gguf_metadata_template(path: str | pathlib.Path) -> str:
    """Return tokenizer.chat_template from a GGUF file, reading only metadata."""
    with pathlib.Path(path).open("rb") as handle:
        reader = _Reader(handle)
        if reader.read(4) != b"GGUF":
            raise ValueError(f"not a GGUF file: {path}")
        reader.u32()
        reader.u64()
        for _ in range(reader.u64()):
            key = reader.string().decode("utf-8")
            kind = reader.u32()
            if key == "tokenizer.chat_template":
                if kind != T_STR:
                    raise ValueError("tokenizer.chat_template is not a string")
                return reader.string().decode("utf-8")
            reader.skip(kind)
    raise ValueError(f"no chat template in {path}")


def template_diff(left: str, right: str, left_name: str, right_name: str) -> str:
    """Unified diff of two templates with trailing blank lines ignored."""
    lines = difflib.unified_diff(
        left.strip().splitlines(),
        right.strip().splitlines(),
        fromfile=left_name,
        tofile=right_name,
        lineterm="",
    )
    return "\n".join(lines)


def source_paths(names: list[str]) -> list[str]:
    """C and C++ source paths, sorted, from a list of repository-relative paths."""
    return sorted(n for n in names if pathlib.PurePosixPath(n).suffix.lower() in SOURCE_SUFFIXES)


def collect_source(tree: str | pathlib.Path) -> str:
    """Concatenate the tree's tracked C and C++ sources in sorted path order."""
    tree = pathlib.Path(tree)
    names = subprocess.run(
        ["git", "-C", str(tree), "ls-files"], capture_output=True, text=True, check=True
    ).stdout.split()
    parts: list[bytes] = []
    for name in source_paths(names):
        raw = (tree / name).read_bytes()
        if not raw or b"\0" in raw:
            continue
        parts.append(raw if raw.endswith(b"\n") else raw + b"\n")
    return b"".join(parts).decode("utf-8", "replace")


class _ModelParams(ctypes.Structure):
    _fields_ = [
        ("devices", ctypes.c_void_p),
        ("tensor_buft_overrides", ctypes.c_void_p),
        ("n_gpu_layers", ctypes.c_int32),
        ("split_mode", ctypes.c_int),
        ("load_mode", ctypes.c_int),
        ("lazy_mode", ctypes.c_int),
        ("main_gpu", ctypes.c_int32),
        ("tensor_split", ctypes.c_void_p),
        ("progress_callback", ctypes.c_void_p),
        ("progress_callback_user_data", ctypes.c_void_p),
        ("kv_overrides", ctypes.c_void_p),
        ("vocab_only", ctypes.c_bool),
        ("check_tensors", ctypes.c_bool),
        ("use_extra_bufts", ctypes.c_bool),
        ("no_host", ctypes.c_bool),
        ("no_alloc", ctypes.c_bool),
        ("load_mtp", ctypes.c_bool),
    ]


class LlamaTokenizer:
    """The scout build's own BPE tokenizer, through libllama (the tokenize CLI was not built)."""

    def __init__(self, model: str | pathlib.Path):
        self.lib = ctypes.CDLL(str(TREE / "build/bin/libllama.so"))
        self._log = ctypes.CFUNCTYPE(None, ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p)(
            lambda level, message, user: None
        )
        self.lib.llama_log_set.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        self.lib.llama_log_set(self._log, None)
        self.lib.llama_backend_init.restype = None
        self.lib.llama_model_load_from_file.argtypes = [ctypes.c_char_p, _ModelParams]
        self.lib.llama_model_load_from_file.restype = ctypes.c_void_p
        self.lib.llama_model_get_vocab.argtypes = [ctypes.c_void_p]
        self.lib.llama_model_get_vocab.restype = ctypes.c_void_p
        self.lib.llama_tokenize.argtypes = [
            ctypes.c_void_p,
            ctypes.c_char_p,
            ctypes.c_int32,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.c_bool,
            ctypes.c_bool,
        ]
        self.lib.llama_tokenize.restype = ctypes.c_int32
        self.lib.llama_detokenize.argtypes = [
            ctypes.c_void_p,
            ctypes.POINTER(ctypes.c_int32),
            ctypes.c_int32,
            ctypes.c_char_p,
            ctypes.c_int32,
            ctypes.c_bool,
            ctypes.c_bool,
        ]
        self.lib.llama_detokenize.restype = ctypes.c_int32
        self.lib.llama_model_free.argtypes = [ctypes.c_void_p]
        self.lib.llama_model_free.restype = None
        params = _ModelParams()
        params.vocab_only = True
        self.lib.llama_backend_init()
        self.model = self.lib.llama_model_load_from_file(str(model).encode(), params)
        if not self.model:
            raise RuntimeError(f"cannot load vocabulary from {model}")
        self.vocab = self.lib.llama_model_get_vocab(self.model)

    def tokenize(self, text: str) -> list[int]:
        raw = text.encode("utf-8")
        needed = self.lib.llama_tokenize(self.vocab, raw, len(raw), None, 0, False, False)
        if needed < 0:
            needed = -needed
        buffer = (ctypes.c_int32 * (needed + 8))()
        got = self.lib.llama_tokenize(self.vocab, raw, len(raw), buffer, needed + 8, False, False)
        if got < 0:
            raise RuntimeError(f"llama_tokenize failed: {got}")
        return list(buffer[:got])

    def detokenize(self, tokens: list[int]) -> str:
        buffer_in = (ctypes.c_int32 * max(len(tokens), 1))(*tokens)
        needed = self.lib.llama_detokenize(
            self.vocab, buffer_in, len(tokens), None, 0, False, False
        )
        if needed < 0:
            needed = -needed
        buffer_out = ctypes.create_string_buffer(needed + 8)
        got = self.lib.llama_detokenize(
            self.vocab, buffer_in, len(tokens), buffer_out, needed + 8, False, False
        )
        if got < 0:
            raise RuntimeError(f"llama_detokenize failed: {got}")
        return buffer_out.raw[:got].decode("utf-8", "replace")

    def close(self) -> None:
        if getattr(self, "model", None):
            self.lib.llama_model_free(self.model)
            self.model = None

    def __enter__(self):
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def cut_text(tokenizer, text: str, limit: int = CODE_TOKENS) -> tuple[str, int]:
    """Cut text to `limit` tokens; return the text and its re-tokenized count."""
    ids = tokenizer.tokenize(text)[:limit]
    for _ in range(6):
        out = tokenizer.detokenize(ids)
        again = tokenizer.tokenize(out)
        if len(again) == limit:
            return out, limit
        ids = again[:limit]
        if not ids:
            break
    raise RuntimeError("the text does not settle at the token limit")


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


PPL_RE = re.compile(
    r"(?:Final estimate:\s*PPL\s*=\s*|Mean PPL\(Q\)\s*:\s*)"
    r"([0-9]+\.[0-9]+)\s*(?:\+/-|\u00b1)\s*([0-9]+\.[0-9]+)"
)
LOG_RE = re.compile(r"^[0-9.]+ ([WE]) ")


def parse_ppl(text: str) -> dict:
    """PPL and its error from llama-perplexity output."""
    match = PPL_RE.search(text)
    if match is None:
        raise ValueError("no final PPL estimate")
    return {"ppl": float(match.group(1)), "ppl_error": float(match.group(2))}


def log_lines(text: str) -> dict:
    """Unique warning and error lines from llama.cpp's log."""
    out = {"warnings": [], "errors": []}
    for line in text.splitlines():
        match = LOG_RE.match(line)
        if match:
            key = "warnings" if match.group(1) == "W" else "errors"
            if line not in out[key]:
                out[key].append(line)
    return out


def does_not_fit(text: str) -> bool:
    lower = text.lower()
    return any(
        marker in lower
        for marker in ("out of memory", "cudamalloc failed", "failed to allocate", "cuda error")
    )


def study_flags(model: str | pathlib.Path, **changes) -> dict:
    flags = dict(
        model=str(model),
        ngl=99,
        cmoe=True,
        cache=None,
        ot="per_layer_token_embd.weight=CPU",
        lazy="on",
        fa="on",
        batch=4096,
        ubatch=4096,
    )
    flags.update(changes)
    return flags


def ppl_command(
    flags: dict,
    text: str | pathlib.Path,
    kld_base: str | None = None,
    chunks: int = CHUNKS,
) -> list[str]:
    command = [
        str(study.PPL_BINARY),
        "-m",
        flags["model"],
        "-f",
        str(text),
        "-c",
        str(CONTEXT),
        "--chunks",
        str(chunks),
        "-ngl",
        str(flags["ngl"]),
    ]
    if flags["cmoe"]:
        command.append("-cmoe")
    if flags["cache"] is not None:
        command += ["--moe-cache-mib", str(flags["cache"])]
    if flags["ot"]:
        command += ["-ot", flags["ot"]]
    command += ["--lazy-mode", flags["lazy"], "-fa", flags["fa"]]
    command += [
        "-ctk",
        "f16",
        "-ctv",
        "f16",
        "-b",
        str(flags["batch"]),
        "-ub",
        str(flags["ubatch"]),
    ]
    if kld_base:
        command += ["--kl-divergence", "--kl-divergence-base", kld_base]
    return command


def run_one(name: str, flags: dict, text: pathlib.Path, kld_base: str | None = None) -> dict:
    """Run llama-perplexity once, with pre-flight, the GPU-busy flag and a quant ledger pair."""
    out_path = OUT / (name + ".json")
    log_path = OUT / (name + ".log")
    if out_path.exists():
        return json.loads(out_path.read_text())
    study.preflight()
    if study.shutil.disk_usage("/mnt/data").free < FLOOR_BYTES:
        raise SystemExit("free space on /mnt/data below 30 GB")
    OUT.mkdir(parents=True, exist_ok=True)
    study.gpu_busy()
    command = ppl_command(flags, text, kld_base)
    (OUT / (name + ".argv.txt")).write_text(" ".join(command) + "\n")
    started = time.time()
    start_id = study.ledger_start("quant controls " + name, 30)
    try:
        with log_path.open("w") as handle:
            handle.write("$ " + " ".join(command) + "\n")
            handle.flush()
            completed = subprocess.run(
                command, stdout=handle, stderr=subprocess.STDOUT, timeout=1800
            )
        elapsed = round(time.time() - started, 1)
        output = log_path.read_text(errors="replace")
        record = dict(
            name=name,
            model=pathlib.Path(flags["model"]).name,
            model_path=flags["model"],
            text=str(text),
            chunks=CHUNKS,
            context=CONTEXT,
            flags={k: v for k, v in flags.items() if k != "model"},
            command=command,
            elapsed_s=elapsed,
            exit_code=completed.returncode,
            **log_lines(output),
        )
        if completed.returncode == 0:
            record.update(outcome="ok", **parse_ppl(output))
            if kld_base:
                record["kld"] = study.kld_mod.parse_summary(output)
        elif does_not_fit(output):
            record["outcome"] = "does not fit"
        else:
            record["outcome"] = "failed"
        out_path.write_text(json.dumps(record, indent=2) + "\n")
        return record
    finally:
        study.ledger_end(start_id)
        study.gpu_busy()


def download_model(config_id: str) -> pathlib.Path:
    """Download the first shard and link the D21 engram as its second shard."""
    config = next(c for c in study.CONFIGS if c["id"] == config_id)
    directory = study.MODELS / config_id
    trunk = directory / config["trunk_name"]
    study.download(
        config["url"], config["trunk_name"], trunk, config["sha256"], config["size_bytes"]
    )
    study.link_engram(directory, config["trunk_name"], study.D21_ENGRAM)
    return trunk


def s2_plan() -> list[dict]:
    """The run list in the card's order; downloads and deletes bracket C5 and C7."""
    corpus = study.CACHE / "corpus.txt"
    cpu = dict(ngl=0, cmoe=False, cache=None, ot=None, batch=512, ubatch=512)
    runs = [
        dict(
            name="positive-control",
            flags=study_flags(study.D21_TRUNK, cache=CACHES["C1"]),
            text=corpus,
            kld=str(study.CACHE / "base.kld"),
        ),
        dict(
            name="C1-corpus-study",
            flags=study_flags(study.D21_TRUNK, cache=CACHES["C1"]),
            text=corpus,
        ),
    ]
    variants = {
        "C1-corpus-b512": dict(batch=512, ubatch=512),
        "C1-corpus-cache0": dict(cache=0),
        "C1-corpus-lazyoff": dict(lazy="off"),
        "C1-corpus-faoff": dict(fa="off"),
        "C1-corpus-cpu": cpu,
    }
    for name, changes in variants.items():
        runs.append(
            dict(
                name=name,
                flags=study_flags(study.D21_TRUNK, **{"cache": CACHES["C1"], **changes}),
                text=corpus,
            )
        )
    runs.append(
        dict(
            name="C1-code-study",
            flags=study_flags(study.D21_TRUNK, cache=CACHES["C1"]),
            text=CODE_TXT,
        )
    )
    runs.append(
        dict(
            name="C1-code-cpu",
            flags=study_flags(study.D21_TRUNK, **{"cache": CACHES["C1"], **cpu}),
            text=CODE_TXT,
        )
    )
    return runs


def run_s2() -> None:
    for item in s2_plan():
        log(item["name"] + " ...")
        record = run_one(item["name"], item["flags"], item["text"], item.get("kld"))
        log(item["name"] + ": " + record["outcome"])
    for config_id in ("C5", "C7"):
        trunk = download_model(config_id)
        cache = CACHES[config_id]
        variants = [
            ("study", {}),
            ("gpu", dict(cache=None, cmoe=False, ot=None, batch=512, ubatch=512)),
            ("cpu", dict(ngl=0, cmoe=False, cache=None, ot=None, batch=512, ubatch=512)),
        ]
        for text in (study.CACHE / "corpus.txt", CODE_TXT):
            for tag, changes in variants:
                if config_id == "C7" and tag == "gpu":
                    continue
                name = f"{config_id}-{text.stem}-{tag}"
                log(name + " ...")
                record = run_one(name, study_flags(trunk, **{"cache": cache, **changes}), text)
                log(name + ": " + record["outcome"])
        study.cleanup({"id": config_id})


def build_code_txt() -> dict:
    text = collect_source(TREE)
    with LlamaTokenizer(study.D21_TRUNK) as tokenizer:
        raw_tokens = len(tokenizer.tokenize(text))
        cut, tokens = cut_text(tokenizer, text, CODE_TOKENS)
    CODE_TXT.parent.mkdir(parents=True, exist_ok=True)
    CODE_TXT.write_text(cut, encoding="utf-8")
    detail = dict(
        source=str(TREE),
        path=str(CODE_TXT),
        source_tokens=raw_tokens,
        tokens=tokens,
        chars=len(cut),
        sha256=sha256_text(cut),
    )
    CODE_JSON.write_text(json.dumps(detail, indent=2) + "\n")
    return detail


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["code", "s2", "analysis"])
    args = parser.parse_args(argv)
    if args.action == "code":
        log(json.dumps(build_code_txt(), indent=2))
    elif args.action == "analysis":
        log(json.dumps(write_summary(), indent=2))
    else:
        run_s2()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


def load_records() -> list[dict]:
    """Per-run records under controls/, skipping the tracked code metadata."""
    return [
        json.loads(path.read_text())
        for path in sorted(OUT.glob("*.json"))
        if path.name not in ("code.json", "summary.json")
    ]


def run_key(name: str) -> tuple[str, str, str]:
    """(configuration, text, path) from a run name; the control is C1 corpus."""
    if name == "positive-control":
        return "C1", "corpus", "positive-control"
    config, text, path = name.split("-", 2)
    return config, text, path


def summarize(records: list[dict]) -> dict:
    """PPL differences from each model's CPU-only run, the CPU order and the result line."""
    ok = [record for record in records if record.get("outcome") == "ok"]
    reference = {}
    for record in ok:
        config, text, path = run_key(record["name"])
        if path == "cpu":
            reference[(config, text)] = record["ppl"]
    rows = []
    pairs = []
    for record in ok:
        config, text, path = run_key(record["name"])
        base = reference.get((config, text))
        if base is None:
            continue
        change = 100.0 * (record["ppl"] / base - 1.0)
        rows.append(
            dict(
                config=config,
                text=text,
                path=path,
                ppl=record["ppl"],
                ppl_error=record.get("ppl_error"),
                change_percent=round(change, 4),
                elapsed_s=record.get("elapsed_s"),
                warnings=len(record.get("warnings", [])),
                errors=len(record.get("errors", [])),
            )
        )
        if path != "cpu" and abs(change) > 2.0:
            pairs.append(f"{config}:{text}:{path}")
    positive = next((record for record in records if record["name"] == "positive-control"), None)
    control = None
    if positive and positive.get("kld"):
        kld = positive["kld"]
        control = dict(
            **kld,
            passed=bool(kld["mean_kld"] < 0.001 and 0.995 <= kld["ppl_ratio"] <= 1.005),
        )
    cpu_order = {}
    for text in sorted({text for _, text in reference}):
        order = sorted(
            ((config, ppl) for (config, cell), ppl in reference.items() if cell == text),
            key=lambda item: item[1],
        )
        cpu_order[text] = [config for config, _ in order]
    result = "Result: path CONSISTENT" if not pairs else "Result: path DIFFERS " + ", ".join(pairs)
    return dict(control=control, rows=rows, cpu_order=cpu_order, pairs=pairs, result=result)


def write_summary() -> dict:
    summary = summarize(load_records())
    (OUT / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    return summary
