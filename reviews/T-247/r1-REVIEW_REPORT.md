# Review T-247 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (executor and reviewer share one configured model).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-247` myself (run 2, failures 0): A1–A4 exit 0, A5 is the
manual item and was re-derived from the tests, the code and the untouched real series state.
HEAD `dd56d70`. Both evidence files hash to the values recorded at accept time
(`docs/bench/step2/runbook.md` `506ea491…`, `tests/bench/test_step2_r24_segments.py`
`5eafab87…`).

| item | verdict | note |
|---|---|---|
| A1 | PASS | Re-ran the exact command: exit 0. Separately, `uv run pytest -q tests/bench/test_step2_r24_segments.py` → `13 passed in 0.26s`. The executor's claimed full-suite output was not captured by `accept` (only PASS is printed); the suite itself did run in the accept command. |
| A2 | PASS | Re-ran the exact command: exit 0. `authorize-change --help` resolves and `git status --porcelain -- data/bench/runs data/bench/env` is empty. The only working-tree change is the accept record re-write (`.workflow/acceptance/T-247.json`), which the kit itself produced. |
| A3 | PASS | Re-ran the exact command: exit 0. No Step 1 test file changed; `git diff --stat 2817314..dd56d70` touches only the five Step 2 modules, the new test, the runbook, the progress log and kit state. |
| A4 | PASS | Re-ran the exact command: exit 0. `pgrep -x llama-server` empty; `step2 series status s2-measured` says `NOT-STARTED`; `docs/progress-log.md` names T-247. Independently: `grep -rl '"segments"' data/bench/cache/step2-series/*/status.json` finds nothing, so no real series was authorized. |
| A5 | PASS | Manually re-derived: every S1 refusal has a test (`test_step2_r24_segments.py`: no first session, unrecorded decision, dirty tree, and each of the five protected paths parametrized); the runner-only success asserts the exact `R24-SEGMENT` line; a later frozen change is refused again; records are stamped and both record shapes pass `check_record`; status shows `segments=2`; the report asserts per-arm run/block counts. Code inspection confirms `PROTECTED` covers the policy, arms, model, server and series paths and that `r24_reason` is called with `r24_baseline(status)` at both enforcement points (`cli_series.py:100-101`, `series.py:1424-1428`). |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/bench/step2/runbook.md:82` vs `:197-198`; `src/smallbench/step2/series.py:461-534` | The start-precondition list still says R24 refuses "change under the frozen paths since the first session". After this task the comparison is against the newest segment's to-commit (first session only before any segment), as the new section and the code say. Reword item 5 in the same one-line style. |
| F-2 | NOTE | FIX-CODE | `src/smallbench/step2/report.py:166-183` | `_segments_summary(data_root, campaign, records)` never uses `campaign` and hardcodes series `"s2-measured"`. Harmless today (R34 only reports that series) but silently wrong if a report is ever produced for another series. Either resolve the series from `campaign` (as `record._campaign_series` does) or drop the parameter. |
| F-3 | NOTE | FIX-CODE | `src/smallbench/step2/record.py:141-156` | `current_segment` turns any read failure (missing/corrupt status or config) into segment 0, so a record written after a segment could be silently mis-stamped rather than failing. Acceptable as the documented default for *absent* segments; consider failing loudly on an unreadable status file during a measured run. |

## Task verdict

accepted

## What I did not verify

- The executor's chat reasoning and its final session report; a reviewer does not have them.
  I read the card, E-070, the progress-log entry, the commits, the tests and the code only.
- The full pytest count printed by the executor (`1795 passed`): I re-ran the suite through
  `wf.sh accept` (exit 0) but did not capture its stdout, so I only confirmed the new file's
  13 tests directly.
- Any real-series use of `authorize-change`: no series was started, reset or authorized, and
  the card forbids it. The behaviour was exercised only against the temporary git repositories
  in the new test file.
- Whether `authorize-change` could be invoked while a session is RUNNING: the card's S1 refusal
  list does not include it and the implementation does not check it; the runbook instructs
  running it "before the next start", which I treated as the operational guard rather than a
  code requirement.
- Markdown rendering of the new report table: every row appends the shared HTML-comment cell
  beyond the header's column count, matching the file's existing tables; I did not render the
  output to confirm GFM drops the extra cell (it is invisible even if it does not).
- GPU-side or measured-campaign provenance: none exists for this task (no GPU, no records).