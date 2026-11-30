# Review T-117 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially from the committed tree at HEAD
`6081799`, re-deriving every claim from the archive, the tracked SHA-256 file, the release-check
script and the progress log, without the executor's reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-117` myself at HEAD `6081799` (run 2 of the record): **0
failures**, each command's exit code re-checked. No gpu or exclusive-machine task was in progress
(`pgrep` found no `smallbench campaign run`, no `llama-server`; the cpu-heavy CI item ran, 6m17s
wall), so nothing was DEFERRED. The evidence hashes equal the committed files and run 1:
`docs/recon/scrub-report-step1.md` `41e0b864d707`, `scripts/release-check.sh` `af769df6c925`,
`data/bench/release/transcripts-v0.2.0.sha256` `2bb792d93b07`.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `bash scripts/release-check.sh` → `release-check: all checks PASS`, exit 0, 46s. All eleven checks a–k pass; a 1,591 tracked files + archive, 0 findings; f 7,545 files, 0 findings; h SHA-256 matches, 784 files, 43 tasks, 54 qualifying; i 64 set tasks, 0 missing; k largest tracked 2,103,874 bytes. |
| A2 | PASS | `shellcheck scripts/release-check.sh` → no output, exit 0. Re-ran independently. |
| A3 | PASS | `source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"` → exit 0 (6m17s with A1/A2). `uv sync --frozen`, ruff check/format, `pytest -m "not gpu and not docker"`, shellcheck all clean; `git status` shows no sync side effect. |
| A4 | PASS | `docs/recon/scrub-report-step1.md` is 7,200 bytes; `sha256sum data/bench/release/transcripts-v0.2.0.tar.zst` = `a8b324ce8e807a1d9a12ff22c4d8b2cd4da82e385e652658fc7e73b008854bfc`, equal to the tracked file's first field. |
| A5 | PASS | Judgement re-derived below. Check a was changed, but only under DECISION E-036, which explicitly authorises it; b–e are byte-unchanged. The archive holds only D17-qualifying tasks; the report holds no matched value; the script performs no writes. |

### A5 evidence (re-derived, not copied)

- **b–e unchanged.** `git diff c3f40f2^ c3f40f2 -U0 -- scripts/release-check.sh` has only three
  hunks: a header-comment insertion, the check-a block replacement (7 deleted / 46 added lines),
  and a 253-line insertion after the old check e. Nothing in the b–e line ranges changed.
- **Check a narrowing is approved.** DECISION E-036 (docs/decisions.md:1937) chose option B,
  required check a to cover `git ls-files` plus the archive contents, and required every other
  check b–k unchanged. The card's A5 wording predates that decision; the decision supersedes it,
  and the scrub report states the correct residual ("Every Step 0 check (b to e) is unchanged",
  `docs/recon/scrub-report-step1.md:11`).
- **Archive = exactly the D17-qualifying material.** 958 tar entries, 784 files, 43 task ids;
  every task id is in `data/bench/sets/milestone.json`; licences re-counted MIT 22, Apache-2.0 14,
  BSD-3-Clause 7 = 43, all in D17's permissive list; dataset licence `cc-by-4.0`; 54 of 54
  milestone tasks qualify. The 11 milestone tasks with no archive transcript have none in
  `data/bench/transcripts/milestone/` either, so nothing qualifying was dropped.
- **No matched value.** Scanning the archive, `reports/bench-report.md`, `reports/bench-writeup.md`
  and `docs/recon/scrub-report-step1.md` with `smallpc.scrub.Identity.current()` gives 0 identity
  findings; the two run-1 job-log findings are named by path and kind only.
- **No authorization or secret values.** Raw R19 scan of the five roots plus all 784 archive
  members: 279 pattern hits, all dummy/code expressions (`sk-…12345678` dummy keys and
  `token = …`/`api_key = …` code), 0 authorization-header lines, 0 bearer tokens.
- **Read-only.** No `open(..., "w"/"a")`, `write_text`, `mkdir`, `rename`, `unlink` or shell
  redirect in `scripts/release-check.sh`; every embedded Python block only reads, parses or
  hashes. (`uv run` may touch its own cache, not the repo; `git status` showed only the
  acceptance record.)

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | docs/progress-log.md:1196; docs/recon/scrub-report-step1.md:50-55 | E-036 rule 2 says the narrowing proof is recorded in the progress log. The T-117 entry records the E-036 outcome but not the proof; the rule-2(a)/(b) proof (staged scratch file made check a FAIL; `/tmp` archive-input copy flagged) lives only in the scrub report. Append the one-line proof to the T-117 entry. |
| F-2 | MINOR | FIX-DOC | docs/progress-log.md:1198; docs/recon/scrub-report-step1.md:11 | The A5 line says "every Step 0 check is still present and unchanged", but check a was changed under E-036. The scrub report correctly says b–e unchanged. Append a correction to the progress log (append-only): b–e unchanged, a changed per E-036. |
| F-3 | MINOR | FIX-DOC | docs/recon/scrub-report-step1.md:70 | The check-j counts cell says "0 commits since tag v0.1.0". There are 192 commits in that range and 0 with `Co-Authored-By` (`git rev-list --count v0.1.0..HEAD` = 192). Say "192 commits, 0 matching" so the pass is not misread as a vacuous empty range. |
| F-4 | MINOR | FIX-DOC | docs/progress-log.md:1187; `wc -w reports/bench-writeup.md` = 977 | The T-116 correction line still says the write-up is 954 words and "unchanged since `c17c6a9`"; the file is 977. T-116 cycle 2 (F-1) asked T-117's entry to carry the corrected 977 count (16 numbers / 10 sources unchanged), and it was not added. Append that correction line. |
| F-5 | NOTE | FIX-CODE | scripts/release-check.sh:193, 215-240 | Check f applies the `CODEY` filter (`[.{}$<>]` or leading `.`/`_`) to `Authorization`, bearer and `KEY=value` values. A real dotted bearer token (a JWT) or a password containing `.` would therefore be suppressed. Current data has no such value (raw scan: 0 bearer, 0 authorization lines), so nothing is missed now. Optional: filter `KEY=value` only, not bearer/fixed patterns. |
| F-6 | NOTE | FIX-DOC | scripts/release-check.sh:207; docs/recon/scrub-report-step1.md:80 | Check f's `reports/bench` root is the directory holding only `milestone.md`; the primary reports `reports/bench-report.md` and `reports/bench-writeup.md` are covered by check a (identity) and check g (doc numbers) but not by f's R19 secret patterns. An independent R19 scan of both found 0. State the coverage split so the report is not read as f covering them. |
| F-7 | NOTE | FIX-DOC | scripts/release-check.sh:401-403; docs/recon/scrub-report-step1.md:71 | Check k's "transcript or patch" pattern is Step 1-specific (`data/bench/transcripts/`, `__S|T__N__aN.(patch\|events.jsonl\|debug.log)`, `.sessions/`); tracked Step 0 `data/raw/*/events.jsonl` and `tests/fixtures/toy-task-solution.patch` are not flagged. That matches D17 and the frozen Step 0, but the report's "0 transcripts or patches tracked" is broader than the check proves. Reword to "0 Step 1 benchmark transcripts or patches". |
| F-8 | NOTE | FIX-DOC | scripts/release-check.sh:253-259 | The 40 MB archive is gitignored and no build script/command is committed; check f fails with "missing" if the archive is absent, so release-check passes only on a tree that still holds the local archive. T-118/T-119 must use the existing archive (its SHA is in git) and cannot expect a fresh clone to pass. Optional: record the exact rebuild command in the scrub report for T-119. |

## Task verdict

accepted

All four mechanical acceptance commands pass on an independent re-run, and the A5 judgement holds
once E-036 is taken as the plan amendment it is: b–e are unchanged, the archive contains exactly
the 43 qualifying milestone tasks that have transcripts, its SHA-256 is correct, the transcript
and doc set is clean of the identity and R19 patterns, and the script writes nothing. The eight
findings are documentation-precision and latent-robustness items; none touches a measurement, the
archive's contents, the SHA-256 or an acceptance command, so they do not warrant a second cycle.

## What I did not verify

- I did not re-execute E-036 rule 2(a)/(b), the planted-finding proofs: they write scratch files
  (a staged file under `docs/`, a `/tmp` copy), which is outside this reviewer's write budget. I
  verified only that the proof is described in the scrub report and that the narrowed check a
  scans the published set and the archive.
- I did not rebuild the archive to test the "same bytes" determinism claim; no build command is
  committed. I verified the archive listing (sorted, mtime 0, owner/group 0), the member counts and
  the tracked SHA-256 of the existing file only.
- I did not verify the completeness of `smallpc.scrub`'s identity patterns themselves, only that
  the current identity produces 0 findings over the archive and the publication paths.
- I did not inspect the two gitignored job logs that caused run 1 to stop; E-036 keeps them out of
  the published set, and they are not tracked.
- I did not open the 784 archive members individually; I decomposed them by extension and scanned
  every text member with the scrub and R19 patterns.
- I did not check whether the archive will still be present on this machine at T-119; see F-8.
- The acceptance record now also holds my run 2 against HEAD `6081799`; it is left for the normal
  bookkeeping commit. `git status` shows only that record modified by this review.