# Review T-116 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially from the committed tree, the 204
milestone records, the GPU ledger, the admission records, the set/plan manifests and the
analysis JSON, without the executor's reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-116` myself: run 2 at HEAD `61cc2a6`, **0 failures**. Every
evidence hash on disk matches the run-1 record in `.workflow/acceptance/T-116.json`. A1–A7
PASS; the A8 judgement FAILS on claims that the evidence contradicts (F-1, F-2, F-4 below).

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/bench/test_report.py` → `27 passed` (also `tests/bench -m "not gpu and not docker"` → `262 passed, 3 deselected`). |
| A2 | PASS | `check_doc_numbers.py reports/bench/milestone.md` → `1 numbers verified, 4 sources`, exit 0. |
| A3 | PASS | Both required strings are in `reports/bench/milestone.md` (heading line 17; share line 21), and the renderer only emits them from `src/smallbench/report.py`. |
| A4 | PASS | All five named files exit 0: README 146/72, `docs/bench/README.md` 3/13, `docs/bench/methodology.md` 9/17, `reports/bench-report.md` 53/56, `reports/bench-writeup.md` 16/10. |
| A5 | PASS | `## Benchmark` exists (README:323); `v0.2.0` in CHANGELOG; write-up 954 words ≤ 1800; ATTRIBUTION 64 task rows; harbor doc non-empty. |
| A6 | PASS | No "pending tag"/"pending T-015" wording; "any OpenAI-compatible" is absent from README, bench README and methodology. |
| A7 | PASS | "adaptive" present in `reports/bench-report.md` and `docs/bench/methodology.md`. |
| A8 | FAIL | The measured/result clauses pass, but "nothing is claimed beyond the data" does not: F-1 is contradicted by the report's own admission table and records, and F-2/F-4 are counts the records do not support. F-5 (R10 exploratory labelling) is also incomplete. |

Independent re-derivation (not copied from the progress log):

- Δ = 5.813953 pp, CI [−5.813953, 18.604651]; ratio 1.166667, CI [0.851852, 1.684211]; time
  ratio 0.9741807, CI [0.862949, 1.096771]; per-arm rates 0.348837 / 0.406977; pass@2 0.441860 /
  0.511628 — all match `data/bench/analysis/milestone.json` and the report.
- Units/records: 172 effective units = 43 × 4; 204 attempt records; 32 infrastructure errors
  (28 `server-health` + 4 `container`); every infra unit has exactly one `a2` re-run; 0 excluded.
  Pre-re-scoring outcomes are 67 resolved; after R18 at cap 20 they are 65. Exactly two
  effective runs were resolved before re-scoring with agent time ≥ 20 min — both S units of
  `raullenchai__rapid-mlx-289` (1974 s and 1707 s, `limit_hit` null, cap 45) — so the report's
  E-035 rule 3 statement is correct.
- `cap_share`: 55 of 172 = 0.319767 (32.0%); at-cap breakdown 44 `time-cap` + 3 `request-cap` +
  8 no-limit runs ≥ 20 min; 22 time-cap hits per arm — all match.
- Ledger: 244 paired start/end lines, 47.806827 h = milestone 46.6827 + smoke 0.5247 + spike
  0.5994; the 28 stale-directory attempts cost 19.81 s of ledger time; no start lacks an end.
- Admission: 64 admitted / 36 rejected (27 genuine R15 failures + 9 f size-cap); genuine
  failures by check a8 b10 c0 d13 e0 f0 g2; 12 ENOSPC re-runs with 7 admitted; the images
  archive is 92.853 GB over 64 images and every `registry_digest` equals its image id.
- Sets/plan/appendix: dev 10, milestone 54, reserved 115; the 43 appendix rows match
  `data/bench/runs/milestone/plan.json` positions 0–42 and their image ids exactly.
- ATTRIBUTION: 64 rows match the newest admission record per task (52 repositories; MIT 33,
  Apache-2.0 21, BSD-3-Clause 9, BSD-2-Clause 1).
- Ruff: `ruff check` and `ruff format --check` clean on the two changed Python files.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-DOC | `reports/bench-report.md:80`; admission table `:87-89`; `data/bench/admission/records.jsonl` | The sentence "The admission address-identity check (R15 d) found no reference-solution line in the problem text" is contradicted by the same report's table (`d` = 13 rejected tasks) and by the records (`checks.d.pass = false`, `leak_count` > 0 on 13 tasks). It is true only for the 64 admitted tasks. Rewrite to say "Every admitted task's problem text passed the R15 d leak check"; nothing else changes. |
| F-2 | MINOR | FIX-DOC | `reports/bench-report.md:199`; 204 records vs `report.load_records` | "204 records show per-slot context 65536" is the criteria check's count, but only 172 effective records carry `props`; 28 server-health attempts have `props: null` (4 container attempts do have props). The B3 criterion itself is met. Say "172 effective run records show per-slot context 65536 (the 28 attempts whose server never became healthy have no props)". Optionally fix the same loose message in `src/smallbench/criteria.py:125` (not T-116's files_write). |
| F-3 | MINOR | FIX-DOC | `reports/bench-writeup.md:56-57`; `docs/decisions.md:1533-1565` (E-023) | The write-up presents pilot v1 as thrown away after an "executor-model switch". E-023 superseded it for two configuration faults (compaction never fired; the bridge's 10 s read cut), and D18 makes the executor switch irrelevant to run validity. Replace the clause with E-023's actual reason (the switch may be mentioned separately, if at all). |
| F-4 | MINOR | FIX-DOC | `docs/upstream/harbor-dsh-agent.md:58`; milestone records | "used for all 204 measured records" overstates it: dsh ran in 172 effective runs; the 32 infrastructure-error attempts (28 no healthy server, 4 container failures) never ran the harness. The linked source (`docs/bench/dsh-agent.md`) states no such count. Say "the 172 effective runs" or "every measured run". |
| F-5 | MINOR | FIX-DOC | `reports/bench-report.md:154-177`; R10 | R10 says everything other than Δ and the time ratio is "labelled exploratory", but the "Time, tokens, cache and context" section and its two tables carry no exploratory label (the rendered `reports/bench/milestone.md` does). Add "exploratory" to the heading/table caption. |
| F-6 | NOTE | FIX-DOC | `docs/bench/methodology.md:73` | "2 attempts per arm" mislabels the design: each arm has 2 runs (units) per task, and each unit has up to 2 attempts (first run + one R17 re-run, D14). Say "2 runs per arm, each with up to 2 attempts". |
| F-7 | MINOR | FIX-DOC | `docs/progress-log.md:1181,1183` | The recorded S3/S5 results do not reproduce: `wc -w reports/bench-writeup.md` is **954** (logged 949), and `check_doc_numbers.py reports/bench-writeup.md` is **16 numbers / 10 sources** (logged 16/9). The committed write-up has not changed since `c17c6a9`. Append a one-line correction (do not rewrite the append-only entry). |
| F-8 | NOTE | FIX-DOC | `docs/bench/milestone-conditions.md:102-103` | The new E-035 section heading is appended directly after the previous bullet with no blank line. Add the blank line (rendering only). |

## Task verdict

changes-requested

All seven mechanical acceptance items and every measured value re-derive correctly: the
results, intervals, variance components, cap share, ledger, admission counts, sets, appendix
and attribution are sound, and the E-035 renderer change does exactly what it claims (labels,
55 of 172 share, only `generated_utc` + `cap_share` changed in the analysis JSON). F-1 is a
real, published-facing contradiction in the benchmark report — the report says the R15 d leak
check found no leakage while its own table records 13 d-failures — and F-2/F-4 repeat counts the
records do not support. These are cheap documentation fixes, not re-analysis or re-measurement,
but they must be fixed before T-117/T-118/T-119 carry the report toward release.

## What I did not verify

- No measured run was re-executed and no GPU work was done; all runs, ledger lines, admission
  rows and night snapshots were re-derived statically. No gpu or exclusive-machine task was in
  progress, so nothing was deferred.
- `check_doc_numbers.py` proves that a number appears in a named source file, not that the prose
  meaning is right; I spot-checked the key report numbers against the analysis JSON and records
  rather than every number in every document.
- I did not read all 204 run records line by line; I aggregated them programmatically and
  spot-checked field shapes (`props`, `limit_hit`, `infra_kind`, `cap_minutes`, `attempt`).
- I did not verify the HDD archive on `/mnt/hdd` itself (outside the repo); I checked the image
  index's archive sizes/SHA-256 fields, not the files on disk.
- I did not verify the admitted images against their registries or re-run the admission checks;
  I checked the recorded admission evidence and re-derived its counts.
- I did not verify that "nothing has been filed upstream" beyond the repository (no GitHub
  issue check); I did fetch Harbor's raw `CONTRIBUTING.md` (HTTP 200 on 2026-11-30) and confirm
  the three guideline points the doc cites.
- I did not re-run the 262-test bench suite under the exact CI marker beyond the command above,
  and I did not verify any hardware, driver or link state outside the recorded snapshots.