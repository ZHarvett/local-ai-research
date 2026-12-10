"""T-235: clean closeness of C2 and C6 to UD-Q4_K_XL on the scout build (not evidence).

S1 builds the two texts; S2 runs llama-perplexity on the T-230 study path with -c 4096 and
--chunks 8. Raw logs and one JSON record per run go to data/bench/probe/step2/quant/clean/.
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import time
from datetime import UTC, datetime

from quant_study import controls
from quant_study import kld as kld_mod
from quant_study import run as study

CACHE = study.CACHE
CLEAN = study.PROBE / "clean"
TEXTS_JSON = CLEAN / "texts.json"
CODE_TXT = CACHE / "code32.txt"
AGENT_TXT = CACHE / "agent.txt"
OLD_BASE_KLD = CACHE / "base.kld"
MARKER_RE = re.compile(r"<\|[A-Za-z0-9_]+\|>")
TEXT_TOKENS = 32_768
CONTEXT = 4096
CHUNKS = 8
CHUNKS_FALLBACK = 4
FLOOR_BYTES = 30 * 1024**3
CACHE_MIB = 7168
CONFIG_IDS = ("C2", "C6")


def log(message: str) -> None:
    print("[" + datetime.now(UTC).strftime("%H:%M:%S") + "] " + message, flush=True)


def strip_markers(text: str) -> tuple[str, int]:
    """Remove every literal <|...|> special-token marker; return the text and the count."""
    return MARKER_RE.subn("", text)


def cut_agent(text: str, tokenizer, limit: int = TEXT_TOKENS) -> tuple[str, int, bool]:
    """The whole text, or its first `limit` tokens when longer; return (text, tokens, cut)."""
    tokens = tokenizer.tokenize(text)
    if len(tokens) <= limit:
        return text, len(tokens), False
    cut, count = controls.cut_text(tokenizer, text, limit)
    return cut, count, True


def base_file_bytes(vocab: int, tokens: int, chunks: int) -> int:
    """Size of llama-perplexity's --save-all-logits file for one text (scout header + log probs)."""
    used = min(chunks, tokens // CONTEXT)
    per_token = 2 * ((vocab + 1) // 2) + 4
    return 20 + used * CONTEXT * 4 + used * (CONTEXT // 2 - 1) * per_token * 2


def chunks_for_space(free: int, base_bytes: list[int]) -> int:
    """8 chunks unless the two base files would leave less than the 30 GB floor free."""
    return CHUNKS if free - sum(base_bytes) >= FLOOR_BYTES else CHUNKS_FALLBACK


def build_texts() -> dict:
    """S1: code32.txt from T-232's source collection, agent.txt from the marker-stripped corpus."""
    with controls.LlamaTokenizer(study.D21_TRUNK) as tokenizer:
        source = controls.collect_source(controls.TREE)
        source_tokens = len(tokenizer.tokenize(source))
        code, code_tokens = controls.cut_text(tokenizer, source, TEXT_TOKENS)
        corpus = (CACHE / "corpus.txt").read_text(encoding="utf-8")
        stripped, markers = strip_markers(corpus)
        stripped_tokens = len(tokenizer.tokenize(stripped))
        agent, agent_tokens, agent_cut = cut_agent(stripped, tokenizer)
        corpus_tokens = len(tokenizer.tokenize(corpus))
    CODE_TXT.write_text(code, encoding="utf-8")
    AGENT_TXT.write_text(agent, encoding="utf-8")
    old_code = (CACHE / "code.txt").read_text(encoding="utf-8")
    detail = dict(
        built_at_utc=datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        code32=dict(
            source=controls.TREE.relative_to(study.REPO).as_posix(),
            path=CODE_TXT.name,
            source_tokens=source_tokens,
            tokens=code_tokens,
            chars=len(code),
            sha256=controls.sha256_text(code),
            starts_with_code_txt=code.startswith(old_code),
        ),
        agent=dict(
            source="data/bench/cache/quant/corpus.txt",
            path=AGENT_TXT.name,
            source_tokens=corpus_tokens,
            markers_removed=markers,
            stripped_tokens=stripped_tokens,
            tokens=agent_tokens,
            chars=len(agent),
            sha256=controls.sha256_text(agent),
            cut=agent_cut,
        ),
    )
    CLEAN.mkdir(parents=True, exist_ok=True)
    TEXTS_JSON.write_text(json.dumps(detail, indent=2) + "\n")
    return detail


def s1() -> dict:
    detail = build_texts()
    if OLD_BASE_KLD.exists():
        OLD_BASE_KLD.unlink()
        detail["deleted"] = OLD_BASE_KLD.name
        TEXTS_JSON.write_text(json.dumps(detail, indent=2) + "\n")
    return detail


def run_one(
    name: str,
    config_id: str,
    model: str | pathlib.Path,
    text: pathlib.Path,
    chunks: int,
    logits: pathlib.Path | None = None,
    kld_base: pathlib.Path | None = None,
) -> dict:
    """One llama-perplexity run with the pre-flight, the GPU-busy flag and a quant ledger pair."""
    out_path = CLEAN / (name + ".json")
    if out_path.exists():
        log(name + ": already recorded, skipping")
        return json.loads(out_path.read_text())
    study.preflight()
    if shutil.disk_usage("/mnt/data").free < FLOOR_BYTES:
        raise SystemExit("free space on /mnt/data below 30 GB")
    CLEAN.mkdir(parents=True, exist_ok=True)
    study.gpu_busy()
    flags = controls.study_flags(model, cache=CACHE_MIB)
    command = controls.ppl_command(flags, text, None if kld_base is None else str(kld_base), chunks)
    if logits is not None:
        command += ["--save-all-logits", str(logits)]
    log_path = CLEAN / (name + ".log")
    (CLEAN / (name + ".argv.txt")).write_text(" ".join(command) + "\n")
    started = time.time()
    start_id = study.ledger_start("quant clean " + name, 30)
    try:
        with log_path.open("w") as handle:
            handle.write("$ " + " ".join(command) + "\n")
            handle.flush()
            completed = subprocess.run(
                command, stdout=handle, stderr=subprocess.STDOUT, timeout=2400
            )
        elapsed = round(time.time() - started, 1)
        output = log_path.read_text(errors="replace")
        record = dict(
            name=name,
            config=config_id,
            model=pathlib.Path(model).name,
            model_path=str(model),
            text=text.name,
            chunks=chunks,
            context=CONTEXT,
            cache_mib=CACHE_MIB,
            command=command,
            logits_file=None if logits is None else str(logits),
            kld_base=None if kld_base is None else str(kld_base),
            elapsed_s=elapsed,
            exit_code=completed.returncode,
            **controls.log_lines(output),
        )
        if completed.returncode == 0:
            record.update(outcome="ok", **controls.parse_ppl(output))
            if logits is not None:
                record["reference"] = True
            else:
                record["kld"] = kld_mod.parse_summary(output)
        elif controls.does_not_fit(output):
            record["outcome"] = "does not fit"
        else:
            record["outcome"] = "failed"
        out_path.write_text(json.dumps(record, indent=2) + "\n")
        log(name + ": " + record["outcome"] + " " + str(record.get("ppl")))
        return record
    finally:
        study.ledger_end(start_id)
        study.gpu_busy()


def run_s2() -> list[dict]:
    """S2: C1 base logits per text, then C2 and C6 KLD against them, each downloaded once."""
    if not TEXTS_JSON.exists():
        raise SystemExit("texts missing: run python -m quant_study.clean s1 first")
    detail = json.loads(TEXTS_JSON.read_text())
    texts = [("code32", CODE_TXT, detail["code32"]["tokens"])]
    texts.append(("agent", AGENT_TXT, detail["agent"]["tokens"]))
    free = shutil.disk_usage("/mnt/data").free
    chunks = chunks_for_space(
        free, [base_file_bytes(study.VOCAB, tokens, CHUNKS) for _t, _p, tokens in texts]
    )
    log("chunks=" + str(chunks) + " free=" + str(free))
    records = []
    for tag, path, _tokens in texts:
        records.append(
            run_one(
                "C1-" + tag,
                "C1",
                study.D21_TRUNK,
                path,
                chunks,
                logits=CACHE / ("base-" + tag + ".kld"),
            )
        )
    for config_id in CONFIG_IDS:
        trunk = controls.download_model(config_id)
        try:
            for tag, path, _tokens in texts:
                records.append(
                    run_one(
                        config_id + "-" + tag,
                        config_id,
                        trunk,
                        path,
                        chunks,
                        kld_base=CACHE / ("base-" + tag + ".kld"),
                    )
                )
        finally:
            study.remove_config_files(study.MODELS / config_id)
        log(config_id + ": model files deleted")
    failed = [record["name"] for record in records if record.get("outcome") != "ok"]
    if failed:
        raise SystemExit("runs not ok: " + ", ".join(failed))
    return records


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["s1", "s2"])
    args = parser.parse_args(argv)
    if args.action == "s1":
        log(json.dumps(s1(), indent=2))
    else:
        run_s2()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
