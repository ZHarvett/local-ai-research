# Review T-244 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (executor and reviewer share one configured model).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-244` myself (run 2, failures 0): A1–A4 exit 0, A5 is the
manual item and was re-derived independently from the committed records and proxy logs. Git
HEAD `a80d866`. The three evidence files still hash to the values recorded at accept time
(`policy-options.md aa7f1e4c…`, `policy.md 142a8c98…`, `v2.toml 8eb2cc81…`).

| item | verdict | note |
|---|---|---|
| A1 | PASS | Re-run exit 0, 392.1 s: `pytest -q -m "not gpu"`, `--package effortctl pytest`, `ruff check`, `ruff format --check`. Matches the progress log's claim (1765 passed / 2 deselected; 45 passed / 1 deselected). |
| A2 | PASS | Re-ran the exact command: `v2.toml` exists, `[arms.E]` points at it, `v1.toml` equals `fb6a912` and `decision-point.md` equals `75ec5bd` (`git diff --quiet` both clean), and both policy docs pass `tools/check_doc_numbers.py`. |
| A3 | PASS | Re-ran both guards: every `tests/bench` file present at `step-1-final` (except `test_admit.py`/`test_endpoint.py`) is byte-identical, and those two equal `1723d15`. Only new/modified `test_step2_*` files changed, which the card allows. |
| A4 | PASS | `pgrep -x llama-server` empty; `STEP2 s2-devpolicy NOT-STARTED blocks=0/10 runs=0 …`; `docs/progress-log.md` contains the T-244 entry. |
| A5 | PASS | Independently re-derived from `data/bench/runs/s2-devsmoke/*.json` and the proxy logs (see Findings for two documentation notes, neither affecting this item): (a) classifier counts are exactly 46 compaction, 10 title, 803 main among 859 chat requests, and no other body matches; (b) `step2 shares s2-devsmoke --reclassify` reproduces `s2-devsmoke-shares-v2.json` byte-for-byte (`SHARES reasoning=40.0 … compaction=24.2 … KEEP`); (c) every per-class row and every budget row in `policy-options.md` reproduces (sums, nearest-rank p75/p90/p95, max, reasoning/predicted seconds, excess tokens and seconds); (d) the E-063 rule-2 audit reproduces exactly: 9 replies at 8,192 reasoning tokens (1 line, 8 oemof), all `finish_reason=length`, 0 content tokens, 0 usable; all 46 → 34 usable / 37 non-empty / 34 in format / 37 carried; (e) `v2.toml` loads to exactly `first 1024, success 2048, error 2048, other 2048, compaction 2048, repeat none`, level `high`, same header fields as v1; the E-063 total 1,684.4 s / 13.73% recomputes; (f) `v1.toml` and `decision-point.md` are unchanged, and the decision point's sensitivity paragraph already carries 40.0/24.2. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `effortctl/docs/policy-options.md` (corrected-class table and "Percentiles are nearest-rank" note) vs `effortctl/docs/policy.md` (v1 table) | The "median" column is the conventional median (first 18.0, compaction 2069.5; mean of the two middle values) while the v1 table reports the nearest-rank p50 (first 17, compaction 2065) and the note says percentiles are nearest-rank. No budget or criterion uses the median, so this is wording only: state the median method (`median = conventional; p75/p90/p95 = nearest-rank`) so the two documents read consistently, or use one method throughout. |
| F-2 | NOTE | FIX-DOC | `src/smallbench/step2/cli_analysis.py:84-88`, `src/smallbench/step2/devcheck.py` (`compute` returns `per_task`) | E-063 rule 3 says the per-task table is "written into its JSON output", but `step2 devcheck` has no JSON output: it prints the table and returns `per_task` in the `compute()` dict. The progress log calls that dict "the tool's JSON output". The printed table (which T-219 S2 records) is correct and tested; either reword the claim or add a JSON output path before T-219 depends on it. |

## Task verdict

accepted

## What I did not verify

- The executor's chat reasoning and final session report; a reviewer does not have them. I read
  only the card, the E-062/E-063 decisions, the progress-log entry, the commits, the evidence
  files and the raw dev records/logs.
- The GPU-side provenance of the 10 `s2-devsmoke` runs (T-218/T-243's accepted scope). I took
  the record and proxy-log files as given and re-derived every T-244 number from them.
- T-215's probe, R29's cache-unsafe outcome and the pinned build (GPU work, outside this card).
- `step2 devcheck` on real `s2-devpolicy` data: that series is NOT-STARTED and T-219 is gated,
  so the per-task table was exercised only by the fixture tests, not against a real E series.
- The semantics of `tools/check_doc_numbers.py`: it only proves a decimal token appears in a
  named source, so I re-derived the key figures myself instead of trusting its exit 0.
- The full content of every proxy-log line; I parsed the request bodies, `timings`/`usage`,
  finish reasons and response deltas needed for classification and the rule-2 audit.
- The exact pass counts in the re-run (the accept tool reports PASS/exit 0, not the pytest
  summary); the progress log's 1765/390.90 s is consistent with the 392.1 s re-run but I did
  not capture the summary line.
- No heavy (GPU or exclusive-machine) acceptance item existed and no heavy task was in
  progress, so nothing was deferred.