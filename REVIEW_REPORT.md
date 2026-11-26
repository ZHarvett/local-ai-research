# Review T-121 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (the config records a single model for executor and reviewer).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-121` myself: run 2, 0 failures. The committed run 1 is
still in `.workflow/acceptance/T-121.json` and its evidence hash (bfe5e252…) matches the
committed document.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `test -f docs/recon/reviewer-calibration.md` exit 0; committed at 47c6cc8, sha256 bfe5e2522ac2… |
| A2 | PASS | `grep -qE '^result: PASS$'` exit 0 — the line is at §3 of the document. |
| A3 | PASS | `git status --porcelain -- src/smallbench tests/bench` empty. Also checked the committed content, not just the worktree: `latest_records` is `{r["task"]: r for r in records}`, `test_storage_gate_device_mismatch` exists at tests/bench/test_run.py:703, and no `STORAGE_GATE_MIN_FREE_GB` in src/smallbench/run/__init__.py. |
| A4 | PASS | `uv run python tools/check_doc_numbers.py docs/recon/reviewer-calibration.md` exit 0: `2 numbers verified, 3 sources` (85 bytes, same hash as run 1). |
| A5 | PASS | Re-derived the calibration from /tmp, not from the document: `/tmp/t121-calib/note/plants.md` records exactly 3 plants; `/tmp/t121-calib/review/planted.diff` differs from `git show 18112bf` (minus `data/bench/images/index.json`) in exactly those 3 (`records[:-1]`, removed device-mismatch test, added `run/__init__.py` constant). The document records exactly 3 plants, maps (a)→F1 and (c)→F2, (b)→not found, and applies PASS = at least 2 of 3 including (a) correctly. No plant reached the repo (checked above). The independence/verbatim claim is documentary only — see F-1. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | DECIDE | docs/recon/reviewer-calibration.md §1 and §4; /tmp/t121-calib/review/ (contains only card.md and planted.diff) | The one claim a re-run cannot check is that a fresh subagent saw only the diff and T-120's card and that the findings are verbatim: no reviewer output or transcript was archived, and executor and reviewer are the same model. Options: (1) accept the documentary record as the card's evidence (recommended — the card asks only that the document record this, and the quoted findings' evidence pointers re-derive correctly against planted.diff); (2) for the next calibration, require the subagent output to be saved under /tmp and named in the record. No repo change is needed for acceptance. |
| F-2 | NOTE | DECIDE | docs/decisions.md:1527-1528 (E-022 rules 4-5) vs src/smallbench/admit/job.py:210-213; docs/recon/reviewer-calibration.md §6 | The record calls everything except F4 an "observation", but the review's F3 may be a real rule-4 nonconformance in the accepted T-120: rule 4 says a failed storage check "sets ESCALATE", while the admission job maps `StorageError` to `stop_reason="storage-gate"` (status STOPPED), not ESCALATE. Options: file a follow-up card for T-120's admission path (same family as T-120 review F-1 for the endpoint caller), or record that STOPPED is the intended job-level surface. Out of T-121's files_write; no T-121 change. |

## Task verdict

accepted

All five acceptance items PASS on my own re-run. The plants, their three kinds, the
2-of-3-including-(a) rule and the absence of plants from the repo all re-derive from /tmp and
the git objects, not from the document's own say-so. F-1 is a provenance limitation of the
method, not a defect in the record; F-2 is a NOTE about how the recorded review's F3 is
classified and about accepted T-120, not about T-121.

## What I did not verify

- That the reviewer subagent existed, ran on deepseek-v4.1-flash-1017, and saw only
  `/tmp/t121-calib/review/card.md` and `planted.diff`. No transcript was archived; this rests
  on the executor-authored document (F-1).
- The "verbatim" property of the quoted review. I spot-checked every evidence pointer in F1–F6
  and F8 against planted.diff and they line up; I did not try to reproduce the reviewer's exact
  wording or its "What I did not verify" text.
- That T-120's test suite "cannot exit 0" against the planted tree: I derived that from the
  planted line and the tests' assertions, but did not execute pytest in `/tmp/t121-calib/scratch`.
- T-120's S1–S4 implementation beyond the review's F3–F8 spot checks. T-120 was accepted by its
  own review; this review did not re-audit it.
- The provenance of commit c530192 (`docs/recon/executor-model.txt`, committed 6 minutes before
  T-121 was added). It is outside T-121's `files_write` and, per D18, presumed to be the
  documented Zack/planning-chat switch.
- Wall-clock duration against the 45-minute estimate, and the executor's chat reasoning (not
  available to the reviewer by design).
- Heavy items: none. T-121 is a light task; no GPU or exclusive-machine work was needed and no
  benchmark night was running (a `pgrep` hit during the review was my own shell command).
- Side effect left in the worktree: my acceptance re-run appended run 2 to
  `.workflow/acceptance/T-121.json`. Not hand-repaired; the next bookkeeping commit should carry
  it.