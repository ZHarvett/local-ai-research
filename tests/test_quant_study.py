"""T-230 S2: quant-study tools on fixtures."""

from __future__ import annotations

import json
import sys

from conftest import REPO

sys.path.insert(0, str(REPO / "tools"))

from quant_study import corpus, cruxeval, h2h, h2h_report, kld, report, run  # noqa: E402

KLD_FIXTURE = """
====== Perplexity statistics ======
Mean PPL(Q)                   :   7.123456 ±   0.012345
Mean PPL(base)                :   7.000000 ±   0.010000
Mean PPL(Q)/PPL(base)         :   1.017637 ±   0.001234

====== KL divergence statistics ======
Mean    KLD:   0.037500 ±   0.000100
Maximum KLD:   1.500000
99.9%   KLD:   0.400000
99.0%   KLD:   0.125000
95.0%   KLD:   0.080000
Median  KLD:   0.030000

====== Token probability statistics ======
Mean    Δp:  1.234 ±  0.100 %
Same top p: 93.200 ±  0.500 %
"""


def test_parse_kld_summary():
    got = kld.parse_summary(KLD_FIXTURE)
    assert got == {
        "mean_kld": 0.0375,
        "kld_99": 0.125,
        "same_top_p": 93.2,
        "ppl_ratio": 1.017637,
    }


def test_parse_kld_summary_rejects_missing_field():
    try:
        kld.parse_summary("Mean    KLD: 0.1")
    except ValueError:
        pass
    else:
        raise AssertionError("missing fields must raise")


def test_base_size_estimate_and_chunk_shortening():
    vocab = 160_000
    tokens = 32_768
    assert kld.estimate_base_bytes(vocab, tokens) == vocab * 8 * 2047 * 2
    short, size, changed = kld.fit_tokens(tokens, vocab, free_bytes=50 * 1024**3)
    assert short == tokens and not changed and size == kld.estimate_base_bytes(vocab, tokens)
    short, size, changed = kld.fit_tokens(tokens, vocab, free_bytes=32 * 1024**3)
    assert changed and short == 12_288 and short % 4096 == 0
    assert size <= 2 * 1024**3


def test_corpus_is_deterministic():
    pieces = ["first piece", "second piece"]
    a = corpus.corpus_text(pieces)
    b = corpus.corpus_text(pieces)
    assert a == b
    assert corpus.sha256_text(a) == corpus.sha256_text(b)
    assert corpus.sha256_text(a) != corpus.sha256_text(corpus.corpus_text(pieces[::-1]))


def chunk(content):
    return json.dumps(dict(choices=[dict(delta=dict(content=content))]))


def test_last_main_request_and_replies(tmp_path):
    records = [
        dict(
            method="POST",
            path="/v1/chat/completions",
            kind="main",
            id=1,
            response_body=[chunk("one")],
        ),
        dict(
            method="POST",
            path="/v1/chat/completions",
            kind="main",
            id=2,
            response_body=[
                json.dumps(dict(choices=[dict(delta=dict(reasoning_content="r"))])),
                chunk("two"),
            ],
        ),
        dict(method="POST", path="/v1/chat/completions", kind="other", id=3),
    ]
    path = tmp_path / "proxy.jsonl"
    path.write_text("\n".join(json.dumps(record) for record in records) + "\n")
    loaded = corpus.proxy_records(path)
    assert corpus.last_main_request(loaded)["id"] == 2
    assert corpus.reply_texts(loaded) == ["one", "two"]


def test_cruxeval_answer_extraction_and_scoring():
    labelled = "[ANSWER]\nassert f([1, 2]) == [(1, 2)]\n[/ANSWER]"
    assert cruxeval.answer_literal(labelled) == [(1, 2)]
    assert cruxeval.score(labelled, "[(1, 2)]")
    assert cruxeval.score('assert f("a") == "a#b"', '"a#b"')
    assert not cruxeval.score("assert f(1) == 2", "3")
    assert not cruxeval.score("no answer here", "1")
    assert not cruxeval.score("assert f(1) == 1 +", "1")
    assert not cruxeval.score("assert f(1) == [1,", "[1]")
    assert cruxeval.score("17", "17")
    assert not cruxeval.score("assert f(1) == True", "False")


def test_cruxeval_prompt_contains_item():
    prompt = cruxeval.make_direct_output_prompt("def f(x):\n    return x", "3")
    assert "assert f(3) == ??" in prompt
    assert "[ANSWER]" in prompt


def test_report_table_renders_derived_rate():
    assert report.minutes_per_100k(60.0) == 100_000 / 60 / 60
    table = report.render_table([dict(config="C1", decode_mtp_on=60.0)])
    assert "C1" in table
    assert "27.78" in table


def test_cleanup_removes_directories_and_keeps_symlink_targets(tmp_path, monkeypatch):
    monkeypatch.setattr(run, "MODELS", tmp_path / "quant-study")
    models = tmp_path / "quant-study"
    outside = tmp_path / "baseline.gguf"
    outside.write_text("keep")
    nested = models / "C6" / "UD-IQ3_XXS"
    nested.mkdir(parents=True)
    (nested / "trunk.gguf").write_text("trunk")
    (nested / "engram.gguf").symlink_to(outside)
    c1 = models / "C1"
    c1.mkdir(parents=True)
    (c1 / "keep.gguf").write_text("keep")

    run.cleanup({"id": "C6"})
    assert not (models / "C6" / "UD-IQ3_XXS").exists()
    assert not list((models / "C6").iterdir())
    assert outside.read_text() == "keep"
    assert (c1 / "keep.gguf").exists()

    c2 = models / "C2"
    c2.mkdir(parents=True)
    (c2 / "trunk.gguf").write_text("trunk")
    c3 = models / "C3"
    c3.mkdir(parents=True)
    (c3 / "trunk.gguf").symlink_to(c2 / "trunk.gguf")

    run.cleanup({"id": "C3"})
    assert not list(c2.iterdir())
    assert not list(c3.iterdir())
    assert outside.read_text() == "keep"


from quant_study import controls  # noqa: E402


def gguf_with_template(value: bytes):
    import struct

    key = b"tokenizer.chat_template"
    return (
        struct.pack("<4sIQQ", b"GGUF", 3, 0, 1)
        + struct.pack("<Q", len(key))
        + key
        + struct.pack("<I", controls.T_STR)
        + struct.pack("<Q", len(value))
        + value
    )


def test_gguf_template_reads_metadata_only(tmp_path):
    path = tmp_path / "tiny.gguf"
    path.write_bytes(gguf_with_template(b"{{ messages }}"))
    assert controls.gguf_metadata_template(path) == "{{ messages }}"


def test_template_diff_keeps_only_changed_lines():
    diff = controls.template_diff("a\nsame\nold\n", "a\nsame\nnew\n", "UD", "ISTA")
    assert "-old" in diff and "+new" in diff
    assert " same" in diff


def test_source_paths_filters_and_sorts():
    names = ["z.cpp", "b.h", "a.c", "readme.md", "x.cu", "m.hpp", "n.cs"]
    assert controls.source_paths(names) == ["a.c", "b.h", "m.hpp", "z.cpp"]


def test_cut_text_settles_at_the_limit():
    class CharTokens:
        def tokenize(self, text):
            return [ord(char) for char in text]

        def detokenize(self, tokens):
            return "".join(chr(token) for token in tokens)

    text, count = controls.cut_text(CharTokens(), "abcdef", 3)
    assert (text, count) == ("abc", 3)


def test_parse_ppl_and_log_lines():
    log_text = (
        "0.00.398.609 W llama_model_loader: ignored tensor\n"
        "0.15.137.544 E srv  server_run_i: exiting\n"
        "0.48.234.649 I Final estimate: PPL = 6.9513 +/- 0.18547\n"
    )
    assert controls.parse_ppl(log_text) == {"ppl": 6.9513, "ppl_error": 0.18547}
    lines = controls.log_lines(log_text)
    assert lines["warnings"] == ["0.00.398.609 W llama_model_loader: ignored tensor"]
    assert lines["errors"] == ["0.15.137.544 E srv  server_run_i: exiting"]


def test_ppl_command_changes_only_named_settings():
    base = controls.study_flags("model.gguf", cache=7168)
    cpu = controls.study_flags("model.gguf", ngl=0, cmoe=False, cache=None, ot=None)
    command = controls.ppl_command(base, "corpus.txt")
    assert command[:2] == [str(run.PPL_BINARY), "-m"]
    assert "-cmoe" in command and "--moe-cache-mib" in command and "7168" in command
    assert "-ot" in command
    cpu_command = controls.ppl_command(cpu, "corpus.txt")
    assert "-cmoe" not in cpu_command and "--moe-cache-mib" not in cpu_command
    assert "-ot" not in cpu_command and "-ngl" in cpu_command and "0" in cpu_command


def test_parse_ppl_kld_mode():
    text = "Mean PPL(Q)                   :   6.951300 ±   0.185470\n"
    assert controls.parse_ppl(text) == {"ppl": 6.9513, "ppl_error": 0.18547}


def test_run_key_parses_names():
    assert controls.run_key("C5-corpus-gpu") == ("C5", "corpus", "gpu")
    assert controls.run_key("C1-code-cpu") == ("C1", "code", "cpu")
    assert controls.run_key("positive-control") == ("C1", "corpus", "positive-control")


def test_summarize_reports_consistent_and_differs():
    def record(name, ppl):
        return {"name": name, "outcome": "ok", "ppl": ppl, "ppl_error": 0.1, "elapsed_s": 1.0}

    records = [
        record("C1-corpus-cpu", 10.0),
        record("C1-corpus-study", 10.1),
        record("C1-code-cpu", 5.0),
        record("C1-code-study", 5.2),
        record("positive-control", 10.1),
    ]
    records[-1]["kld"] = {"mean_kld": 0.0, "ppl_ratio": 1.0, "same_top_p": 99.9}
    summary = controls.summarize(records)
    assert summary["result"] == "Result: path DIFFERS C1:code:study"
    assert summary["control"]["passed"] is True
    assert summary["cpu_order"] == {"code": ["C1"], "corpus": ["C1"]}

    summary = controls.summarize(records[:2] + records[4:])
    assert summary["result"] == "Result: path CONSISTENT"


def test_summarize_cpu_order_is_by_ppl_not_name():
    def record(name, ppl):
        return {"name": name, "outcome": "ok", "ppl": ppl, "ppl_error": 0.1, "elapsed_s": 1.0}

    summary = controls.summarize(
        [record("C1-corpus-cpu", 6.7), record("C5-corpus-cpu", 5.6), record("C7-corpus-cpu", 5.5)]
    )
    assert summary["cpu_order"]["corpus"] == ["C7", "C5", "C1"]


from quant_study import clean  # noqa: E402


class CharTokens:
    def tokenize(self, text):
        return [ord(char) for char in text]

    def detokenize(self, tokens):
        return "".join(chr(token) for token in tokens)


def test_strip_markers_removes_only_literal_markers():
    text = "<|im_start|>user\nhi<|im_end|> <|a-b|> <|Mixed_1|>"
    stripped, count = clean.strip_markers(text)
    assert stripped == "user\nhi <|a-b|> "
    assert count == 3


def test_cut_agent_keeps_the_short_text_and_cuts_the_long_one():
    assert clean.cut_agent("abc", CharTokens(), 3) == ("abc", 3, False)
    assert clean.cut_agent("abcdef", CharTokens(), 3) == ("abc", 3, True)


def test_base_file_bytes_matches_the_deleted_c1_file():
    # T-230's corpus base.kld: 32,768 tokens, 8 chunks, vocab 248,320, 8,133,238,740 bytes.
    assert clean.base_file_bytes(248_320, 32_768, 8) == 8_133_238_740


def test_chunks_for_space_respects_the_floor():
    bases = [8 * 1024**3, 7 * 1024**3]
    assert clean.chunks_for_space(100 * 1024**3, bases) == 8
    assert clean.chunks_for_space(40 * 1024**3, bases) == 4


from quant_study import bcb  # noqa: E402

SAMPLING = {
    "temperature": 1.0,
    "top_p": 0.95,
    "top_k": 20,
    "min_p": 0.0,
    "presence_penalty": 0.0,
    "repetition_penalty": 1.0,
}


def test_bcb_seed_rule():
    assert bcb.seed_for(0) == 20261210
    assert bcb.seed_for(17) == 20261227


def test_bcb_request_building_uses_the_instruct_prompt_exactly():
    task = {"task_id": "BigCodeBench/1", "instruct_prompt": "Do the thing. Args: x (int)."}
    body = bcb.request_body(task, 3, SAMPLING)
    assert body["messages"] == [{"role": "user", "content": task["instruct_prompt"]}]
    assert body["reasoning_effort"] == "high"
    assert body["max_tokens"] == 32_768
    assert body["seed"] == 20261213
    assert body["stream"] is False
    for key, value in SAMPLING.items():
        assert body[key] == value


def test_bcb_schedule_blocks_and_order():
    tasks = [{"task_id": f"T{i}", "instruct_prompt": "x"} for i in range(25)]
    schedule = bcb.build_schedule(tasks, ["T3"])
    assert [len(block["task_ids"]) for block in schedule["blocks"]] == [10, 10, 4]
    assert "T3" not in {task["task_id"] for task in schedule["tasks"]}
    assert [task["index"] for task in schedule["tasks"]] == list(range(24))
    assert [(run["block"], run["model"]) for run in schedule["runs"][:6]] == [
        (0, "C2"),
        (0, "C6"),
        (1, "C6"),
        (1, "C2"),
        (2, "C2"),
        (2, "C6"),
    ]
    assert schedule["blocks"][0]["task_ids"][0] == "T0"
    assert schedule["blocks"][0]["task_ids"][-1] == "T10"


def test_bcb_failure_types():
    assert bcb.failure_type("pass", {}, "def f(): pass") is None
    assert bcb.failure_type("pass", {}, "  ") == "no code"
    assert bcb.failure_type("timeout", {}, "def f(): pass") == "timeout"
    assert bcb.failure_type("fail", {"ALL": "SyntaxError: invalid syntax"}, "x") == "syntax error"
    assert bcb.failure_type("fail", {"ALL": "IndentationError: bad"}, "x") == "syntax error"
    assert bcb.failure_type("fail", {"ALL": "ZeroDivisionError: x"}, "code") == "runtime error"
    assert bcb.failure_type("fail", {"test_1": "AssertionError"}, "code") == "test failure"


def test_bcb_task_results_pairs_status_with_sanitized_code():
    results = {
        "eval": {
            "A": [
                {"task_id": "A", "solution": "code", "status": "pass", "details": {}},
            ],
            "B": [
                {"task_id": "B", "solution": "", "status": "pass", "details": {}},
            ],
        }
    }
    got = bcb.task_results(results, {"A": "def f(): pass", "B": ""})
    assert got["A"] == {"pass": True, "failure": None}
    assert got["B"] == {"pass": False, "failure": "no code"}


def test_bcb_generate_skips_finished_pairs(tmp_path, monkeypatch):
    monkeypatch.setattr(bcb, "H2H", tmp_path)
    schedule = {
        "tasks": [
            {"index": 0, "task_id": "A", "block": 0},
            {"index": 1, "task_id": "B", "block": 0},
        ],
        "blocks": [{"block": 0, "task_ids": ["A", "B"]}],
    }
    schedule_path = tmp_path / "schedule.json"
    schedule_path.write_text(json.dumps(schedule))
    dataset_path = tmp_path / "dataset.jsonl"
    dataset_path.write_text(
        "\n".join(
            json.dumps({"task_id": task_id, "instruct_prompt": task_id}) for task_id in ("A", "B")
        )
        + "\n"
    )
    done = bcb.result_path("C2", "A")
    done.parent.mkdir(parents=True)
    done.write_text(json.dumps({"http_status": 200, "response": {"choices": []}}))
    seen = []

    def fake_poster(url, body, timeout):
        seen.append(body["messages"][0]["content"])
        return 200, {
            "choices": [
                {"message": {"content": "code", "reasoning_content": "r"}, "finish_reason": "stop"}
            ],
            "usage": {"prompt_tokens": 3},
            "timings": {"predicted_n": 1},
        }

    counters = bcb.generate(
        "C2",
        "http://example",
        schedule_path=schedule_path,
        dataset_path=dataset_path,
        poster=fake_poster,
        token_counter=lambda url, text: len(text),
    )
    assert seen == ["B"]
    assert counters == {"done": 1, "skipped": 1, "errors": 0}
    saved = json.loads(bcb.result_path("C2", "B").read_text())
    assert saved["http_status"] == 200
    assert saved["seed"] == 20261211
    assert saved["content"] == "code"
    assert saved["reasoning_tokens"] == 1
    assert saved["content_tokens"] == 4


def test_bcb_evaluate_selects_exactly_the_kept_tasks(tmp_path, monkeypatch):
    import subprocess

    schedule = json.loads(bcb.SCHEDULE.read_text(encoding="utf-8"))
    samples = tmp_path / "samples.jsonl"
    samples.write_text("", encoding="utf-8")
    (tmp_path / "samples-sanitized-calibrated.jsonl").write_text("", encoding="utf-8")
    monkeypatch.setattr(bcb, "write_samples", lambda model: samples)
    monkeypatch.setattr(bcb, "PROBE", tmp_path)
    calls = []

    def fake_docker_run(command, work_dir, gt_cache):
        calls.append(command)
        if "bigcodebench.evaluate" in command:
            (work_dir / "samples-sanitized-calibrated_eval_results.json").write_text(
                json.dumps({"eval": {}}), encoding="utf-8"
            )
        return subprocess.CompletedProcess(command, 0, "", "")

    monkeypatch.setattr(bcb, "docker_run", fake_docker_run)
    bcb.evaluate("C2")

    evaluate_call = calls[1]
    assert "--pass_k" not in evaluate_call
    selected = evaluate_call[evaluate_call.index("--selective_evaluate") + 1].split(",")
    assert selected == [entry["task_id"] for entry in schedule["tasks"]]
    assert not set(selected) & set(schedule["excluded"])
    assert len(selected) == 143


def test_h2h_ledger_hours_count_only_this_cards_quant_lines():
    records = [
        {"op": "start", "kind": "quant", "id": "a", "what": "quant h2h C2 block 0"},
        {"op": "end", "kind": "quant", "id": "a", "seconds": 1800},
        {"op": "start", "kind": "quant", "id": "b", "what": "quant h2h C6 block 0"},
        {"op": "end", "kind": "quant", "id": "b", "seconds": 900},
        {"op": "start", "kind": "quant", "id": "c", "what": "quant clean C2"},
        {"op": "end", "kind": "quant", "id": "c", "seconds": 3600},
        {"op": "start", "kind": "recon", "id": "d", "what": "recon", "reserve_minutes": 30},
    ]
    assert h2h.model_hours("C2", records) == 0.5
    assert h2h.model_hours("C6", records) == 0.25
    assert round(h2h.quant_hours(records), 3) == 1.75


def test_h2h_infrastructure_is_missing_or_5xx(tmp_path, monkeypatch):
    monkeypatch.setattr(
        h2h.bcb, "result_path", lambda model, task: tmp_path / (model + "-" + task + ".json")
    )

    def saved(task, status):
        (tmp_path / ("C2-" + task + ".json")).write_text(json.dumps({"http_status": status}))

    assert h2h.infrastructure("missing", "C2") is True
    saved("none", None)
    saved("server", 500)
    saved("client", 400)
    saved("ok", 200)
    assert h2h.infrastructure("none", "C2") is True
    assert h2h.infrastructure("server", "C2") is True
    assert h2h.infrastructure("client", "C2") is False
    assert h2h.infrastructure("ok", "C2") is False


def test_h2h_report_summary_and_percentile():
    assert h2h_report.percentile([1, 2, 3, 4], 0.9) == 3.7
    assert h2h_report.summary([1, 2, 3, 4]) == {"median": 2.5, "mean": 2.5, "p90": 3.7, "n": 4}
    assert h2h_report.summary([None]) == {"median": None, "mean": None, "p90": None, "n": 0}


def test_h2h_report_paired_counts_and_bootstrap():
    pairs = [(True, True), (True, False), (False, True), (False, False)]
    assert h2h_report.paired_counts(pairs) == {
        "both": 1,
        "only_c2": 1,
        "only_c6": 1,
        "neither": 1,
        "differing": 2,
        "n": 4,
    }
    first = h2h_report.bootstrap_difference(pairs)
    assert first == h2h_report.bootstrap_difference(pairs)
    assert first["point"] == 0.0
    assert first["low"] <= 0.0 <= first["high"]
    detect = h2h_report.detectability(pairs)
    assert detect["differing_share"] == 0.5
    assert round(detect["se"], 4) == 0.3535
    assert round(detect["half_width_95"], 4) == 0.693
