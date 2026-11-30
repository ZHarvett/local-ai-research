# Review T-116 (cycle 2)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially from the committed tree at
`5e37710`, the 204 milestone records, the GPU ledger, the admission records and the analysis
JSON, without the executor's reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-116` myself at HEAD `5e37710` (run 4): **0 failures**.
The evidence hashes in run 4 equal the committed files and run 3's post-fix hashes. No gpu or
exclusive-machine task was in progress (`pgrep` found none), so nothing was DEFERRED.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/bench/test_report.py` → `27 passed in 0.20s`, exit 0. |
| A2 | PASS | `check_doc_numbers.py reports/bench/milestone.md` → `1 numbers verified, 4 sources`, exit 0. |
| A3 | PASS | Both required strings are in `reports/bench/milestone.md` (heading and cap-share clause), exit 0. |
| A4 | PASS | All five named files exit 0: README 146/72, `docs/bench/README.md` 3/13, `docs/bench/methodology.md` 9/17, `reports/bench-report.md` 53/56, `reports/bench-writeup.md` 16/10. |
| A5 | PASS | `## Benchmark` present in README; `v0.2.0` in CHANGELOG; write-up **977** words ≤ 1800; ATTRIBUTION and `docs/upstream/harbor-dsh-agent.md` non-empty. |
| A6 | PASS | No "pending tag"/"pending T-015" wording; "any OpenAI-compatible" absent from README, bench README and methodology. |
| A7 | PASS | "adaptive" present in `reports/bench-report.md` and `docs/bench/methodology.md`. |
| A8 | PASS | Every judgement clause holds on the committed documents; see the re-derivation below. The one residual issue found is in the internal progress log, not in any A8 document (F-1). |

### Cycle-1 findings re-checked (all eight fixes present)

- **F-1 fixed.** `reports/bench-report.md:80` now scopes the claim to admitted tasks. Re-derived
  from `data/bench/admission/records.jsonl`: 100 tasks, 36 final rejects = 27 genuine R15
  failures + 9 size-cap rejects; every one of the 64 admitted tasks' final record has
  `checks.d.pass = true` (the 7 admitted ENOSPC re-runs failed all checks in their earlier,
  rejected record and passed on re-run). The genuine-failure table re-derives exactly as
  a 8, b 10, c 0, d 13, e 0, f 0, g 2.
- **F-2 fixed.** 204 attempt records; 172 effective (`infra_kind` null) and all 172 carry
  `props.n_ctx_slot = 65536`; the 28 no-`props` attempts are exactly the 28 `server-health`
  ones (the 4 `container` attempts do carry props). `reports/bench-report.md:199` now says this.
- **F-3 fixed.** The write-up now cites E-023's two faults (compaction trigger negative at 64K;
  bridge 10 s cut on long prefill), which is exactly `docs/decisions.md:1535-1545`.
- **F-4 fixed.** `docs/upstream/harbor-dsh-agent.md:58` now says "the 172 effective runs".
- **F-5 fixed.** The exploratory section heading and caption now say "exploratory; R9 extras,
  not results"/"This table is exploratory (R9 extras); it is not a result."
- **F-6 fixed.** `docs/bench/methodology.md:73` now says "2 runs per arm, each with up to 2
  attempts", matching D14.
- **F-7 partly fixed.** The appended correction's `16 numbers / 10 sources` is right (re-ran
  A4), but its `954`/`unchanged since c17c6a9` is stale because the same commit edited the
  write-up — see F-1 below.
- **F-8 fixed.** Blank line added before the E-035 section in
  `docs/bench/milestone-conditions.md`.

### Independent re-derivation (not copied from the progress log)

- `data/bench/analysis/milestone.json`: Δ = 5.813953 pp, CI [−5.813953, 18.604651]; ratio
  1.166667, CI [0.851852, 1.684211]; time ratio 0.9741807, CI [0.862949, 1.096771]; rates
  S 0.348837 / T 0.406977; SDD 14.1383 pp (achieved = projected); cap share 55/172 =
  0.319767. All match the committed text.
- 172 effective runs, 0 excluded units, 32 infrastructure attempts (28 server-health +
  4 container). At-cap breakdown from the records: 55 runs ≥ 20 min = 44 `time-cap` +
  3 `request-cap` + 8 no-limit; 22 `time-cap` hits per arm — exactly the report's sentence.
- Extras table values (runs, turns, token rates, prefill/generation ms, max context, VRAM,
  paging) match `extras`; max context 54,371 (S) / 56,550 (T), near-context share 0.0.
- GPU ledger: `ledger.total_seconds` = 47.812966 h (244 paired start/end plus the one `add`
  line), i.e. the report's 47.81; no open start and no end without a start.
- Admission size-cap rejects: all 9 have an `f.detail` with an uncompressed size above 10 GB,
  so "9 images above 10 GB" is accurate.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/progress-log.md:1187`; `git show 656bb7c:reports/bench-writeup.md \| wc -w` = 954, HEAD = 977 | The cycle-1 correction line appended in `f24bfbf` says `wc -w` is **954** and "The write-up is unchanged since `c17c6a9`", but the same commit rewrote the write-up for F-3, so the committed file is **977** words. Append one more correction line (the progress log is append-only): the post-F-3 count is 977; `16 numbers / 10 sources` is unchanged. Fold it into T-117's progress-log entry, which already writes `docs/progress-log.md`; this does not affect any acceptance evidence or release artifact. |

## Task verdict

accepted

All seven mechanical acceptance items pass and the A8 judgement now holds: the report's
admission-scope claim is consistent with the records, the 172/204 distinction is used
correctly, the pilot narrative matches E-023, the exploratory tables are labelled, and every
key result re-derives from the analysis JSON. The eight cycle-1 findings are fixed as
specified. The only residue is the self-referential word count in the internal progress-log
correction (F-1, MINOR), cheaply folded into T-117's own progress-log entry.

## What I did not verify

- No benchmark run, GPU work, admission check or image operation was re-executed; all record,
  ledger and admission facts were re-derived statically from the committed JSON files. No gpu
  or exclusive-machine task was in progress, so no heavy item was deferred.
- I did not read all 204 run records line by line; I aggregated them programmatically and
  spot-checked the fields the report cites (`props`, `limit_hit`, `agent_seconds`,
  `infra_kind`, `attempt`, `cap_minutes`).
- I did not re-verify every number in every document; I re-derived the headline results, the
  variance/SDD values, the cap share, the at-cap breakdown, the ledger total, the admission
  counts and the changed lines, and relied on A2/A4 for the presence of the remaining cited
  numbers.
- I did not run the full 262-test bench suite, only A1's `tests/bench/test_report.py`.
- I did not verify the HDD archive files on `/mnt/hdd` themselves, nor the admitted images
  against their registries; I checked the records and the image-index fields.
- I did not check whether anything was filed upstream (no GitHub issue check); this task says
  nothing was filed.
- I did not verify the 43 measured tasks' licences beyond the ATTRIBUTION cross-check already
  done in cycle 1; ATTRIBUTION was unchanged by the cycle-1 fixes.
- The acceptance record now also holds my run 4 against HEAD `5e37710`; it is left for the
  normal bookkeeping commit. The run-3 record's `git_commit` is `656bb7c` while it tested the
  then-uncommitted fix tree; run 4 at the committed HEAD passes with the same evidence hashes,
  so the task's evidence is sound, but the field is a kit artifact rather than a commit that
  contains the tested bytes.