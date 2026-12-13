# Review T-253 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017. The same model executed the task, so every claim below
was re-derived from the card, the committed code, the acceptance record and my own re-run —
not from the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-253` myself: run 4 in
`.workflow/acceptance/T-253.json`, `2026-12-13T23:10:45Z` → `23:17:25Z`, commit `1838a59`,
**failures: 0**. The two earlier failing runs (1 and 2) failed only A2 before the `b49f597`
guard fix; run 3 and this run pass it.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Exit 0 in 383.0 s, output 2174 bytes, `sha256 9333d53bab6f…`. The hash differs from run 3 (`3aa53fcdc685…`) only because timings differ; the byte count is identical across runs 1–4 (2174). I also ran `uv run pytest -q tests/bench/test_step2_identity_segments.py` → `13 passed in 0.16s`, and `uv run ruff check` on the four changed Python files → `All checks passed!`. |
| A2 | PASS | Exit 0 in 16.9 s (output swallowed by the `grep`, 0 bytes). I ran it directly: `IDENTITY-REBASELINE s2-measured E-079 fields=effortctl_sha256`, and `git diff --quiet 550f12c -- data/bench/env/step2-baseline.json` → exit 0. |
| A3 | PASS | I ran all three clauses directly: protected configs/policies unchanged since `f74cd4b` (exit 0); every `step-1-final` test file except `test_admit.py`/`test_endpoint.py` unchanged (exit 0); those two unchanged since `1723d15` (exit 0). |
| A4 | PASS | Ran directly: `pgrep -x llama-server` empty; `git status --porcelain -- data/bench/runs data/bench/env` empty; `docs/progress-log.md` names T-253. The real `s2-measured` `status.json` was last updated `2026-12-13T22:19:09Z`, before the task started (`22:47:27Z`), and holds no `identity_entries`. |
| A5 | PASS (with F-1/F-4) | Re-derived. The command refuses an unrecorded decision, a dirty tree, a missing segment, a changed system field and a changed model hash; a segment that changed `effortctl/src` yields `fields=effortctl_sha256` and the start check then matches while the raw baseline still differs; a later change without an entry is refused again; the baseline file is untouched; status and report list the entry. Caveat: F-1 shows the "only for a frozen path a recorded segment changed" rule can be violated by a protected `effortctl/policies` change; F-4 shows the non-empty report table branch has no test. |

Cross-checks beyond the mechanical items:

- `REBASELINEABLE` (`series.py:53-58`) matches the card's three fields; `expected_identity`
  (`series.py:684-690`) applies entries oldest-first, so the newest value wins per field, and
  both identity call sites are covered: `cli_series._check` passes `args.series`, and
  `Deps.identity` is wired through `deps.series` set in `run_session` (`series.py:1119-1123,
  1470`). The start check and the pre-block check therefore both use the entries.
- The status-line addition is safe for the only parser I found: `scripts/step2-campaign.sh:128-131`
  reads fields 1–3 (`STEP2 <series> <state>`), so inserting `identity=` after `reason=` does not
  disturb it. The `identity=` token is not documented — F-2.
- The dry-run on the real repo reports exactly one field because T-252's authorized
  `effortctl/src` change and T-253's own `src/smallbench` change (not hashed by any
  rebaselineable field) are the only frozen changes since segment 1; the acceptance output
  matches that. No real entry was written (`status.json` is unchanged, no `identity_entries`).
- `data/bench/env/step2-baseline.json` is unchanged since `550f12c`, and `effortctl/policies`
  is unchanged since `f74cd4b` — both confirmed directly with `git diff --quiet`.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-CODE | `src/smallbench/step2/series.py:880-881` (effortctl_sha256 = tree hash of `effortctl/src` **plus** `effortctl/policies`); `:53-58` (`REBASELINEABLE["effortctl_sha256"] = ("effortctl/src/",)`); `:722-727` (the post-`b49f597` guard only checks paths matching a rebaselineable prefix); `:740-747` (`others` excludes the whole field) | The `b49f597` narrowing (needed so T-253's own `src/smallbench` commit does not block the dry-run) also stops checking `effortctl/policies/`, even though R23 hashes that path into the same `effortctl_sha256`. Consequence, reproduced in a temp repo with the test helpers: with segment 1 present (it changed `effortctl/src/effortctl/proxy.py`), a committed `effortctl/policies/v2.toml` change after the newest segment makes `rebaseline_identity` print `IDENTITY-REBASELINE s2-measured E-079 fields=effortctl_sha256` and record `{"effortctl_sha256": "src-plus-changed-policies"}`. That moves a field partly for a frozen path **no recorded segment changed**, contrary to E-079 ("only for a frozen path a recorded segment changed") and to T-247, which classifies a policies change as needing a new campaign, not a segment. Mitigation: `r24_reason` (`:764-777`, `effortctl/` is `FROZEN`) independently refuses the start, so no measurement can run with that entry; the defect taints the append-only identity record and leaves the operator without a clean recovery. Minimal fix: extend the `unrecorded` check at `:722-727` to every path hashed by a rebaselineable field — add `effortctl/policies/` as a blocking path while keeping it out of `REBASELINEABLE` — and add a test next to `test_a_non_rebaselineable_frozen_change_does_not_block` (`tests/bench/test_step2_identity_segments.py:162-170`). Correct `docs/bench/step2/runbook.md:120`, which says R23 hashes only `effortctl/src`, to name `effortctl/policies` as hashed but never rebaselineable. |
| F-2 | MINOR | FIX-DOC | `docs/bench/step2/runbook.md:139-153` vs `src/smallbench/step2/series.py:566-577` | "The status line" section documents `blocks`, `runs`, `excluded`, `counted_hours`/`uncounted_hours` and `reason`, but not the new `identity=<index>:<decision>:<field>=<value>[;…]` token that S2 added and that `status` now prints. A reader of a line with an entry has no key for that token. Add one bullet (and optionally an example) beside `reason=`. |
| F-3 | NOTE | FIX-DOC | `docs/bench/step2/runbook.md:122`; `src/smallbench/step2/series.py:718-721` | The runbook says to record under "the same or a later decision", but the command only checks that *some* `## DECISION E-NNN` heading exists; an earlier, unrelated recorded decision is accepted. This matches card S1 ("refuses when the decision is not recorded") but the prose implies an ordering the code does not enforce. Either say the command accepts any recorded decision, or compare against the newest segment's decision. |
| F-4 | NOTE | FIX-CODE | `src/smallbench/step2/report.py:741-760`; `tests/bench/test_step2_identity_segments.py:190-201`; `tests/bench/test_step2_report.py:327` | The new identity-entries table's non-empty branch is not exercised: `test_status_and_report_list_the_entries` asserts `report._identity_entries(...)` returns the entry, not that `render_report` emits its row, and the existing render test has no entry (so only the "No identity entries" branch runs). Low risk — the render is a straight loop — but A5's "entries appear in … the report" is checked at the data layer only. Add one assertion on `render_report` output for an entry, or state the limitation. |

No BLOCKER. F-1 is a containment gap in the new guard (R24 still blocks the start), not a path to a
measurement with a wrong identity.

## Task verdict

changes-requested

## What I did not verify

- The literal pytest summary text (`1840 passed` as claimed in the progress log). `wf.sh accept`
  stores only the output hash and byte count; A1 exited 0 with the same 2174-byte output as the
  earlier passing run, and I ran the 13 new tests and ruff separately, but I did not capture the
  full-suite counts.
- That no GPU was used during the executor session. I confirmed no `llama-server` is running, the
  series `status.json` predates the task and has no entries, and `data/bench/runs`/`env` are
  clean; I did not audit the GPU ledger for the session window.
- The real E-079 rule-3 sequence (authorize-change, real rebaseline, start check). Card S3
  forbids it in this task; only the `--dry-run` path was exercised.
- The rendered non-empty identity table on real data: the series is `STOPPED`, so
  `analyze_campaign` does not render a real report; F-4 records that the branch is untested.
- The refusal paths in the real repository (dirty tree, unrecorded decision, no segment) — only
  the unit tests exercise them; I did not make the real tree dirty.
- `rebaseline-identity` against any series other than `s2-measured`.
- The `.workflow` kit internals. My acceptance re-run appended run 4 to
  `.workflow/acceptance/T-253.json`, and `review-open`/`review-verdict` will touch kit state;
  these are left as the kit writes them.