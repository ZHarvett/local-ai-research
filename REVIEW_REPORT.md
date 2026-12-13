# Review T-220 (cycle 1)

## Model

deepseek-v4.1-flash-1017

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-220` myself twice (runs 2 and 3, 01:44:38Z–02:00:21Z, both at
`git_commit f28927c`): each time 4/4 mechanical items PASS, failures 0. I also re-derived the
judgement item's factual claims from the data rather than reading the executor's narrative.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `tierb verify` printed `TIERB SETS OK`; `step2 series status s2-measured` printed `STEP2 s2-measured NOT-STARTED blocks=0/8 ...`. Independently recomputed the set: 15 tasks, `records_file` names `data/bench/admission/tierb-records.jsonl`, and the `sha256` over the canonical task list is `f5c24790…266939`, matching the field. Licences: 11 MIT, 2 Apache-2.0, 2 BSD-3-Clause, as the doc states. |
| A2 | PASS | Baseline JSON loads and contains `kernel`, `driver`, `llama`, `effortctl`, `model`. I re-ran `collect_identity(REPO_ROOT, full=True)` (includes full SHA-256 of both model files, ~19 s): `identity_diffs(baseline, current, full=True)` returned `[]`; all 13 `SCALAR_IDENTITY` values and both model-file entries (SHA-256, size, mtime, inode, path) are byte-equal. The JSON block printed in `pre-measurement.md` is exactly the committed file. |
| A3 | PASS | Ran the exact acceptance command with no git identity: exit 0, `1817 passed, 5 deselected in 357.05s` and `45 passed, 1 deselected in 0.74s`. This matches the S6 job `data/logs/jobs/t220-ci-s6-20261213T013023Z` (`status.json`: exit 0, 01:30:23Z–01:36:23Z). |
| A4 | PASS | `tools/check_doc_numbers.py` passed on both `pre-measurement.md` and `tierb.md`. The archive-byte figures live on a `derived:` line, so I checked them by hand (below). |
| A5 | PASS (judgement) | Verified the parts that are checkable: (a) every card below T-220 and T-222/T-228 is `accepted` or `done` with `review: none` in `.workflow/state.json`; (b) the live system matches `docs/recon/T-202.md` (kernel 7.3.8-1-cachyos, driver 620.85.02 / CUDA 13.5, nvcc 13.5, Docker 29.10.1); (c) R31 (d) re-derived independently on all 15 admitted statements: 0 reference-fix lines (≥20 chars) and 0 changed-file paths appear in any statement; (d) the admission records are append-only across `8ee8a95→91faca4→4ecf11e→HEAD` (each version is a line-prefix of the next) and `latest_records` is last-wins; (e) plans re-derived: 54/15 blocks in set order, first 8 milestone blocks pilot at a 45-min cap, top-level `runs_per_arm=2`, and every block's `arm_order` equals `random.Random(20261208+p).randrange(2)`-derived R27 order (0 mismatches); (f) every plan image (54/54, 15/15) has an index entry and an archive file whose size equals `archive.bytes`. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | NOTE | FIX-DOC (optional) | `docs/bench/step2/tierb-review.md:135` and `:149` | The two `deepset-ai__haystack-10547` sections are headed `— admitted`, which is the R31 (i) reviewer verdict; both tasks were later rejected at the hub check and are absent from `data/bench/sets/tierb.json`. `tierb.md:63-70` already explains the rejection, so the record is not misleading. Optional clarity edit only; no effect on acceptance. |

No BLOCKER, MAJOR or MINOR findings. Every number I checked against the evidence (block counts, arm
orders, licences, per-task FAIL_TO_PASS/PASS_TO_PASS counts vs the `TIERB-HUB` lines, archive byte
totals 21,703,816,986 / 25,291,365,916 / 39,594,494,693, and the plan/set ordering) matches.

## Task verdict

accepted

## What I did not verify

- **Subagent freshness and input isolation.** The card requires each statement written by a fresh
  subagent that saw only test names and edited assertion output, and each review by a second fresh
  subagent. No transcript exists in the repo, so I cannot prove freshness or the input boundary. I
  verified the observable consequences instead: R31 (d) holds on all 15 statements, the 17 review
  verdicts are recorded verbatim, and I spot-read 3 of 17 reviews.
- **The gate release.** `.workflow/state.json` records `gate-wait` then `gate-release`, detail
  "Zack said go" five seconds later; I cannot verify who actually released it. The generation job
  is now `TIERB COMPLETE processed=81 validated=20 rejected=61 reason=target`.
- **The S5 free-space snapshot** (25,438,064,640 bytes on `/`, 67,379,707,904 on `/mnt/data`).
  Current values are 25,384,550,400 and 67,375,845,376, still above the 10 GB / 20 GB E-022
  minimums; the exact historical reading cannot be re-derived.
- **SHA-256 verification on image load.** The image manager's on-load check was not exercised here;
  I verified archive file existence and recorded sizes only, plus the archive-byte totals.
- **The hub evaluations themselves** were not re-executed (CPU containers). I cross-checked the
  recorded `TIERB-HUB` counts against the per-task `fail_to_pass.json`/`pass_to_pass.json` lengths
  (all 15 agree, `fix_pass = bug_fail + bug_pass`).
- **The inner content of all 17 R31 (i) reviews** was not fully audited; I read 3 in full and
  confirmed structure (17 sections, each with `VERDICT` and `REASON`) for the rest.