# Review T-253 (cycle 2)

## Model

Running as: deepseek-v4.1-flash-1017. The same model executed the task, so every claim below
was re-derived from the card, the committed code, the acceptance record and my own re-run —
not from the executor's chat reasoning.

Cycle 2 was already open when this review started (`review-opened`, event seq 1623,
2026-12-13T23:27:14Z; `review_cycles["T-253"] = 2`), so I did not call `review-open` again —
that would have asked for cycle 3, past the configured maximum of 2.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-253` myself: run 6 in
`.workflow/acceptance/T-253.json`, `2026-12-13T23:28:38Z` → `23:35:19Z`, commit `500e3f4`,
**failures: 0**.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Exit 0 in 383.7 s, output 2174 bytes, `sha256 b9097f66…`. I also ran `uv run pytest -q tests/bench/test_step2_identity_segments.py tests/bench/test_step2_report.py` → `41 passed in 1.85s`, and `uv run ruff check` / `ruff format --check` on the five changed Python files → `All checks passed!`, `5 files already formatted`. |
| A2 | PASS | Exit 0 in 16.8 s (output swallowed by the `grep`, 0 bytes). I reproduced the line on the real repo directly: `IDENTITY-REBASELINE s2-measured E-079 fields=effortctl_sha256` — real identity collection and real git diff, ignoring only `git status` because the sole dirty path is the kit's own `.workflow/acceptance/T-253.json` written by run 6 (the run itself evaluated A2 before writing that record). `git diff --quiet 550f12c -- data/bench/env/step2-baseline.json` → exit 0. The dry-run wrote nothing (`status.json` still has no `identity_entries`). |
| A3 | PASS | Exit 0. Re-derived all three clauses: protected configs/`effortctl/policies` unchanged since `f74cd4b`; every `step-1-final` test file except `test_admit.py`/`test_endpoint.py` unchanged; those two unchanged since `1723d15`. |
| A4 | PASS | Exit 0. `pgrep -x llama-server` empty; `git status --porcelain -- data/bench/runs data/bench/env` empty; `docs/progress-log.md` names T-253 (twice). The real `s2-measured` `status.json` is still `STOPPED`, last updated `2026-12-13T22:19:09Z` (before the task started), one segment (E-078), no `identity_entries` — no real rebaseline was written. |
| A5 | PASS (with F-5/F-6/F-7) | Re-derived. The command refuses an unrecorded decision, a dirty tree, a missing segment, a changed system field and a changed model hash; a segment that changed `effortctl/src` yields `fields=effortctl_sha256` and the start check then matches while the raw baseline still differs; a later change without an entry is refused again; a system-field change is refused before and after an entry. `compare_identity` is wired with the series at both call sites (`cli_series.py:117`; `Deps.identity` → `series.py:1127`, called at `:1569` and before every block at `:1712`), so both use the newest entry per field. `status` and the report list the entries. The remaining findings are textual/accuracy issues, not acceptance failures. |

### Cycle-1 findings

| cycle-1 | status | evidence |
|---|---|---|
| F-1 (MAJOR): policies change could be rebaselined | FIXED | `HASHED_NOT_REBASELINEABLE = ("effortctl/policies/",)` (`series.py:53-55`) is now in the default `_rebaseline_path` prefix set (`:683-689`) while `rebaselineable_fields` keeps only `REBASELINEABLE` (`:672-679`). I re-derived: `_rebaseline_path("effortctl/policies/v2.toml")` → `True`; `rebaselineable_fields([{"paths": ["effortctl/policies/v2.toml"]}])` → `[]`; `rebaselineable_fields([{"paths": ["effortctl/src/effortctl/proxy.py"]}])` → `["effortctl_sha256"]`; `_rebaseline_path("src/smallbench/step2/series.py")` → `False`. The new test `test_a_policies_change_after_the_newest_segment_is_refused` passes. |
| F-2 (MINOR): `identity=` token undocumented | FIXED | `docs/bench/step2/runbook.md:161-163` documents the token and its separators. |
| F-3 (NOTE): "same or later decision" implied an unenforced ordering | ADDRESSED | `runbook.md:127-128` now says the command accepts any recorded decision and does not enforce ordering. |
| F-4 (NOTE): non-empty report table untested | FIXED | `tests/bench/test_step2_report.py:327-343` writes an entry into the status and asserts `| 1 | E-079 | effortctl_sha256 | abc123 |` in the rendered report. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-5 | MINOR | FIX-CODE | `src/smallbench/step2/report.py:760` | The report's closing sentence says an entry moves "the code hashes of the paths **its decision's segment** changed". In the real E-079 sequence the entry is recorded under E-079 after segment 2, but the only rebaselineable path (`effortctl/src/...`) was changed by segment 1 under E-078; E-079's own segment 2 changes only `src/smallbench`, which hashes into no rebaselineable field. The sentence would therefore describe the opposite of what the real entry does. Reword to the runbook's wording: "the code hashes whose hashed path a recorded segment changed". |
| F-6 | MINOR | FIX-DOC | `docs/progress-log.md:1842-1843`; `tests/bench/test_step2_identity_segments.py` (14 `def test_` functions) | The log says the test file has "(13 tests)"; HEAD has 14 — the policies-guard test added by `9323d3e` is missing from the list. The S3 line also still says `1840 passed, 2 deselected`, while `uv run pytest -q -m "not gpu" --collect-only` now reports `1842/1844 tests collected (2 deselected)`. Since the progress log is append-only, either append a short cycle-1-follow-up line with the final counts or correct these two numbers. |
| F-7 | NOTE | FIX-CODE | `src/smallbench/step2/series.py:736-738` vs `:646-651`; `docs/bench/step2/runbook.md:124` | The refusal for a post-segment `effortctl/policies` (or other protected `configs/bench/step2`) change ends "; run authorize-change first". `authorize_change` refuses protected paths with "needs a new campaign, not a segment", so the suggested command cannot succeed. The runbook already gives the right advice; the CLI message could name both actions (authorize-change for non-protected paths, a new campaign for protected ones). |

No BLOCKER or MAJOR. The three remaining findings are wording/count accuracy in artifacts; none
affects a measurement path or the identity rules.

## Task verdict

accepted

## What I did not verify

- That no GPU was used during the executor session beyond the card's A4 checks. I confirmed no
  `llama-server` is running, `data/bench/runs`/`data/bench/env` are clean and the series status
  predates the task; I did not audit the GPU ledger for the session window.
- The real E-079 rule-3 sequence (`authorize-change` segment 2, a real `rebaseline-identity`,
  the start identity check). Card S3 forbids it in this task; only the `--dry-run` path was
  exercised, and no `identity_entries` were written to the real `status.json`.
- The rendered non-empty identity table on real series data. The series is `STOPPED` with no
  real entry, so the non-empty branch is verified only by the new unit test (F-4 fix).
- The literal pytest summary text/count produced inside `wf.sh accept` run 6; the kit stores
  only the output hash and byte count. I separately collected 1842 tests and ran the two
  affected test files.
- The refusal paths against the real repository (dirty tree, unrecorded decision, no segment,
  protected-path message). Only the unit tests exercise them; I did not make the real tree dirty
  beyond the kit's own acceptance record.
- `rebaseline-identity` against any series other than `s2-measured`.
- The `.workflow` kit internals beyond what this review ran. Run 6 appended to
  `.workflow/acceptance/T-253.json`; `review-verdict` will archive this report as `r2` and touch
  kit state.