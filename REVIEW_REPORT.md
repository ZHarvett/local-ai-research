# Review T-224 (cycle 2)

## Model

Running as: deepseek-v4.1-flash-1214. The same model executed the task; every statement below
was re-derived from the card, the committed documents, `docs/decisions.md` (E-047, E-050,
E-078, E-080, E-088, E-089), the code, the commands I re-ran and the cycle-1 report
(`reviews/T-224/r1-REVIEW_REPORT.md`) — not from the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-224` myself: run 4 appended to
`.workflow/acceptance/T-224.json`, **failures: 0**; evidence hashes printed and matching the
committed files: `reports/step2-report.md` `e992ee0b3782`, `reports/step2-writeup.md`
`53cd8fc44ad8`, `docs/bench/step2/methodology.md` `75cd5058eaff`, `effortctl/README.md`
`648bd596ef72`.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Re-ran `check_doc_numbers.py` on all six files; exit 0 each: `README.md` 169 numbers/101 sources, `reports/step2-report.md` 257/113, `reports/step2-writeup.md` 44/30, `docs/bench/step2/methodology.md` 10/23, `effortctl/README.md` 7/11, `reports/bench-addendum-months.md` 2/4. |
| A2 | PASS | Re-checked: `## Step 2: effortctl` in `README.md`, `v0.3.0` in `CHANGELOG.md`, addendum link `reports/bench-addendum-months.md` in `README.md`, `reports/step2-writeup.md` 1,296 words (≤ 1800). |
| A3 | PASS | Re-checked: `adaptive`, `truncated at the cap`, `no history` in `reports/step2-report.md`; `adaptive` in `docs/bench/step2/methodology.md`. |
| A4 | PASS | Cycle 1's single failing clause ("nothing is claimed beyond the data") is fixed: `reports/step2-writeup.md:39-44` now separates Tier A (blocks of four, two per arm) from Tier B (two runs, one per arm, under E-080 — matches `scope.json` `tierb_runs_per_arm: 1` and `s2-tierb.md` "0 of 30 valid runs"). All other clauses were re-confirmed: B level beside card recommendation ("none given") and template default ("high") at `reports/step2-report.md:97-98`; adaptive-cap caveat, truncation and censoring check statements; Tier B reported separately and never pooled; the Ornith statement at `:452-455`; two new drafts under `docs/upstream/` both marked NOT FILED, nothing filed. |

### Cycle-1 findings re-checked

| cycle-1 finding | status | what I verified |
|---|---|---|
| F-1 (MAJOR) | fixed | `reports/step2-writeup.md:39-44`: Tier A block-of-four / Tier B two-run wording matches `scope.json`, `s2-tierb.md` and E-080 ("Tier B at 1 run per arm"); caps sentence kept. |
| F-2 (MINOR) | fixed | `effortctl/README.md:76-87` and `effortctl/docs/design.md:102-150`: `compaction` is checked before `first` in `turns.py:81-85`; `COMPACTION_PROMPT` is the constant at `turns.py:12`; `passthrough.toml` has `effort_field = "none"` and `budget_field = "reasoning_budget_tokens"` with every budget `none`; `policies/v1.toml` exists and is listed; design.md policy example now matches `policy.py` (`BUDGETS`, `SWITCHING`, levels). |
| F-3 (MINOR) | fixed | `reports/step2-report.md:62-63` now says T-236 deleted it under E-047, confirmed by E-050 — matches `docs/decisions.md` E-047 scope and E-050 rule 3. |
| F-4 (MINOR) | fixed | `reports/step2-report.md:411-414`: second attempts stay in the records (marked not counted for unit outcomes) and in the ledger where their 1.51 hours count toward the budget — matches E-078 scope ("The 1.51 counted hours ... count toward the 20-hour pilot limit") and E-078 reason ("marked not counted"). |
| F-5 (NOTE) | fixed | `reports/step2-report.md:384-385` now says "run-to-run sampling variance". |
| F-6 (NOTE, DECIDE) | decided and done | E-088 (option B, delivered inside T-224, widened `files_write` to `effortctl/pyproject.toml` and `uv.lock`) and E-089 (amends rule 1's search). Verified: `effortctl/pyproject.toml:3` is `version = "0.1.0"`; `git show 3dff648 -- uv.lock` changes only the `effortctl` entry (line 804) and `smallpc` stays `0.1.0.dev0` (line 3153); `effortctl/CHANGELOG.md:5` carries the exact E-088 rule-3 sentence; `effortctl/README.md:12` keeps "Version 0.1.0 is its first release."; no code/test file uses effortctl's version string (grep over `effortctl/src`, `effortctl/tests`, `effortctl/scripts`, `tests`, `scripts`, `configs`; the only `0.1.0.dev0` in code is `src/smallpc/__init__.py:3`, the umbrella package, left untouched per E-089). Re-ran `uv run ruff check effortctl` ("All checks passed!"), `uv run ruff format --check effortctl` ("22 files already formatted"), `uv run python tools/check_doc_numbers.py effortctl/README.md` (7 numbers/11 sources, exit 0), `uv run --package effortctl pytest -q effortctl/tests` (47 passed, 1 deselected), and `uv run python -m smallbench step2 series verify s2-measured` (`VERIFY s2-measured problems=0`, exit 0). |

### Scope

Files touched across the T-224 commits (`f05f37d^..HEAD`): `README.md`, `CHANGELOG.md`,
`reports/step2-report.md`, `reports/step2-writeup.md`, `docs/bench/step2/methodology.md`,
`docs/bench/ATTRIBUTION.md`, `effortctl/README.md`, `effortctl/CHANGELOG.md`,
`effortctl/docs/design.md`, `docs/upstream/*.md`, `docs/progress-log.md`, plus E-088's
authorized `effortctl/pyproject.toml` and `uv.lock`, and kit/decision/bookkeeping files
(`docs/decisions.md`, `escalations/E-088.md`, `escalations/E-089.md`, `.workflow/`,
`PROGRESS.md`, `REVIEW_REPORT.md`, `reviews/T-224/`). No change under `effortctl/src`,
`src/`, `configs/`, `data/`, `reports/step2/`, `tests/`, `scripts/` or `tools/`.

## Findings

No blocking, major or minor findings. Two non-blocking documentation notes; neither warrants
re-opening a cycle, and no further review cycle is available (`max_review_cycles = 2`).

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC | `docs/progress-log.md:1950`; `docs/decisions.md` E-089 rule 3 | The E-089 rule-3 sentence was requested verbatim ("E-088 rule 1's only hit was src/smallpc/__init__.py:3, the umbrella package smallpc's own version, which is left at 0.1.0.dev0 (E-089)."); the entry has it with the two possessive `'s` dropped ("E-088 rule 1 only hit was ... package smallpc own version"). Meaning and facts are unchanged. Fix the wording if the file is next touched; no separate commit needed. |
| F-2 | NOTE | FIX-DOC | `reports/step2-writeup.md:42` (162 chars) | The F-1 fix merged two sentences onto one 162-character line, unlike the surrounding ~90-column wrapping. Cosmetic only; no lint or acceptance check enforces markdown line length. |

## Task verdict

accepted

## What I did not verify

- No GPU work was run and none is needed; no gpu/exclusive-machine task is in progress.
- I did not re-run the full `BENCH_CI_CMD` suite (recorded by the executor as 1,856 passed in
  346.41 s); I re-ran the effortctl package tests (47 passed, 1 deselected), ruff, format,
  `check_doc_numbers.py`, the six acceptance commands, and `step2 series verify s2-measured`.
- I did not re-render `reports/step2/s2-milestone.md` and `s2-tierb.md` (T-254 verified them
  byte-identical to a fresh render and T-224 did not modify them); I spot-checked the
  umbrella report's numbers and Tier B run counts against them and `scope.json`.
- I did not re-read all 248 run records, proxy logs or the 21 GB Ornith archive; I relied on
  the cycle-1 report's re-derivations (unchanged since), the rendered reports and targeted
  checks on the cycle-1 and E-088 fix commits.
- I did not verify external network facts (upstream drafts' URLs/quotes) or check for any
  filing activity beyond the drafts' "NOT FILED" status and their presence only under
  `docs/upstream/`.
- `review-open` was not run: the executor already opened cycle 2 (`wf.sh status` shows
  T-224 in-review; state `review_cycles.T-224 = 2`), so `review-open` would refuse. My
  `wf.sh accept` appended run 4 to `.workflow/acceptance/T-224.json`; `review-verdict` will
  archive this report and update kit state.