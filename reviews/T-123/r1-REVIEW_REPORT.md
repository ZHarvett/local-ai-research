# Review T-123 (cycle 1)

## Model

deepseek-v4.1-flash-1017 (the config records one model for executor and reviewer).

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-123` myself (run 3, commit `3614b29`, **failures: 0**).
The acceptance was already re-run twice: run 1 failed A1 on the original card's `s['tasks']`
key; E-028 (recorded in `docs/decisions.md:1659`) re-issued A1 to read `s['n_tasks']`, and
runs 2 and 3 pass it.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `data/bench/runs/milestone/scope.json` has `cap_minutes` 20.0, `n_tasks` 43, `decision` E-027, `over_soft_approved` false, `campaign` milestone. Re-issued A1 in `PLAN-ADDED.md:135` is the command `wf-card.sh` prints and the one accept ran. The original `tasks` key was a card defect, escalated as E-028 and decided by the planning chat, not worked around. |
| A2 | PASS | `docs/decisions.md:1655` is exactly `- Pilot scope: cap 20 minutes, 43 tasks (E-027)`; the card regex matches. |
| A3 | PASS | `tools/check_doc_numbers.py` exits 0 on `docs/bench/pilot-decision.md` and `docs/bench/pilot-conditions.md`. |
| A4 | PASS | `git status --porcelain -- data/bench/runs data/bench/env docs/bench` is empty. |
| A5 | PASS (judgement) | Re-derived every claim, not just re-read it; see below. |

A5 re-derivation (all values computed from the committed records, not taken from the docs):

- **D13 shape.** The committed `docs/bench/pilot-decision.md` is byte-identical to
  `render_doc(json.load(open('data/bench/analysis/pilot.json')))`, so it is tool-generated,
  not hand-written. It is pooled, says "**pilot, not a result.**", and contains no per-arm
  term. Per cap it gives the pooled re-scored rate, the resolved-run time distribution, the
  share at the cap, block hours, N_c, projected total hours, and the assumed SDD/ratio
  labelled "assumption, not measured"; every option whose projection exceeds 45 h asks the
  soft-target question explicitly.
- **Numbers.** From the 28 `a2` records I independently get: valid runs 28; K 10 resolved
  within 45 min (all 10 at most 17.75 min); completed pilot blocks 7; ledger 12.9082 h
  (matches `gpu_hours=12.91`); mean non-agent server time 21.536 s; block hours
  0.8796/1.0710/1.2233 h; N_c 43/36/33; projected totals 54.25/63.24/70.40 h; assumed SDD
  12.8/14.0/14.6 pp and ratios 1.24/1.26/1.28. All match `pilot.json` and the document.
- **Recommendation.** K = 10 ≥ 10; the smallest c for which at least 90% of K had agent
  time ≤ c is 20 min (10/10 at ≤ 20). The doc says 20. Matches D13's rule.
- **Scope.** `scope.json` records exactly E-027 (cap 20, N 43, no soft-target approval;
  `approved_projection_hours` 44.575 ≈ 44.58). Matches `docs/decisions.md:1638` and the
  required decisions line.
- **R14.** `git diff --stat 1f50661..HEAD -- src scripts configs pyproject.toml uv.lock
  docs/recon/bench-commands.env` is empty; `first_commit` is `1f50661e…` in `status.json`,
  the night snapshot, and every run record.
- **Pooled tables.** From the 28 `a2` records: termination categories 10 resolved / 2 time
  cap / 3 request cap / 0 context / 13 other (4 max-tokens, 9 completed); compaction_events
  0/2/10 (sum 95) and compaction_completed 0/2/9 (sum 90); 19 runs with at least one event;
  largest context 54,367. All match `pilot-conditions.md:66,79`.
- **Conditions.** Night 2026-11-26 19:10:24 → 2026-11-27 03:45:46, 8.59 h wall, 8.569 GPU h,
  56 attempt records (28 a1 infrastructure errors, 28 a2 valid), 998 counted night samples,
  1,006 record samples (987 counted, all "4, 8", 19 uncounted), 32 pilot-v1 log dirs moved
  and 0 of the 144 remaining dirs present — all re-derived and matching.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | DECIDE | `PLAN.md:595` vs `PLAN-ADDED.md:135` | The frozen plan still quotes T-123's original A1 with `s['tasks']`; the authoritative card (PLAN-ADDED.md and `wf-card.sh`) has the E-028 `s['n_tasks']` version. PLAN.md may change only through `wf-plan-import --amend`, so no session action is needed now; the planning chat may fold the corrected item into the next amend. Does not block this task. |
| F-2 | NOTE | NONE | `src/smallbench/pilot.py:100-105`; `data/bench/runs/milestone/*__a1.json` | D13 says "mean measured non-agent server time per attempt". The analysis averages over the 28 completed `a2` attempts only, because the 28 `a1` records have `server_seconds: null` (the server never became healthy). This is the defensible reading for a projection of future completed attempts (including the ~0.7 s failed attempts would understate the block hours); it is a wording ambiguity, not an error, and the decision was taken from this document. No action. |
| F-3 | NOTE | NONE | `data/bench/runs/milestone/status.json:5-6`; `src/smallbench/campaign/book.py:193`; `PLAN.md:488` | The status is now `STOPPED`, not `INTERIM`: `set-scope` deliberately moves INTERIM to STOPPED at the scope decision's timestamp (09:28:05, same as `scope.json`). E-027's "status is INTERIM" and the conditions doc's "reached INTERIM" are historical end-of-night facts; the current state is the documented post-decision state. No action. |
| F-4 | NOTE | NONE | `docs/bench/pilot-conditions.md:35,53` | Every one of the pilot's 28 first attempts died on stale pilot-v1 log directories, so all valid pilot data is second attempts. The root cause was fixed once by E-027 rule 3, but the per-night pre-flight is manual (E-023 rule 6 forbids the code change). T-115 must run it before every measured night or the collision repeats. Already documented; no action for this task. |

## Task verdict

accepted

## What I did not verify

- I did not re-run the pilot night or any GPU work (that is the task's heavy step and would
  be a RE-MEASURE, not a review re-run). Everything above is re-derived from the committed
  records, snapshots and ledger.
- I did not verify the R13 baseline hashes against the live machine or the installed dsh
  tree; I only verified that the snapshot records them and that the status is not ESCALATE.
- I did not read the gitignored transcripts/session logs, the full per-request logs, or the
  night's R12 sampler log. The link claims were checked from the records' `link_samples`
  (1,006 stored, 987 counted, all "4, 8", 19 uncounted); the night-level 998 counted samples
  are supported only by the snapshot count plus the absence of ESCALATE.
- I did not see the planning chat's E-027/E-028 replies; I read only their recorded decision
  text. I therefore cannot confirm that the re-issue is what the chat said beyond the record.
- I did not run the test suite: no code changed since the first night, so R14 makes it
  irrelevant to this task.
- I did not verify `data/bench/images/index.json` last-used timestamps or the image archive's
  integrity on disk, nor the 32 moved log directories' contents (only that 32 exist and 0 of
  the 144 expected dirs remain).
- I cannot observe whether any session "inspected" per-arm values before COMPLETE; I can only
  confirm the analysis code drops arm labels and that the committed documents contain no
  per-arm figure.