# Review T-224 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1214. The same model executed the task, so every statement
below was re-derived from the card, the committed documents, the rendered reports, the
analysis/JSON inputs, `docs/decisions.md`, the code and my own re-run of the acceptance —
not from the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-224` myself: run 2 appended to
`.workflow/acceptance/T-224.json`, **failures: 0**; A1, A2, A3 PASS and A4 is the manual
judgement item. The four evidence hashes the accept run printed match the committed files
(`891c5378415b`, `efc930ee7456`, `75cd5058eaff`, `94c04b305bee`).

| item | verdict | note |
|---|---|---|
| A1 | PASS | `check_doc_numbers.py` re-run on all six files: exit 0 each (`README.md` 169 numbers/101 sources; `reports/step2-report.md` 257/113; `reports/step2-writeup.md` 44/30; `docs/bench/step2/methodology.md` 10/23; `effortctl/README.md` 7/11; `reports/bench-addendum-months.md` 2/4), matching the progress-log entry. |
| A2 | PASS | `Step 2: effortctl` heading in `README.md` (line 356), `v0.3.0` in `CHANGELOG.md`, addendum link to `reports/bench-addendum-months.md` in `README.md`, and `reports/step2-writeup.md` is 1,279 words (≤ 1800). |
| A3 | PASS | `adaptive`, `truncated at the cap` and `no history` in `reports/step2-report.md`; `adaptive` in `docs/bench/step2/methodology.md`. |
| A4 | FAIL | All clauses were re-derived against the sources and hold **except** "nothing is claimed beyond the data": `reports/step2-writeup.md:40-41` states "Every task ran in blocks of four runs (two per arm)", which is false for Tier B (scope.json `tierb_runs_per_arm: 1`; rendered Tier B report: 15 valid runs per arm for 15 tasks; the same writeup itself says "At one run per arm" at line 103). Also see F-2..F-4 for inaccurate doc statements in the evidence files (`reports/step2-report.md:62`, `:413`, and the tool docs). The remaining clauses were confirmed: the headline numbers and wording, both SDDs, the adaptive-cap caveat, the truncation and censoring-check statements, the B level beside the model-card recommendation and template default, the separate Tier B presentation (no pooling), the Ornith statement, and the two unfiled upstream drafts all check out against the rendered reports/analysis/decisions. |

Re-derived beyond the mechanical items (spot checks):

- Rendered reports `reports/step2/s2-milestone.md` and `s2-tierb.md` agree line-for-line with
  every Step 2 result/sensitivity/censoring/exploratory number quoted in
  `reports/step2-report.md` (headlines 9.3% [-6.3, 23.0], 2.0% [-36.3, 32.6]; ratio 0.907
  [0.770, 1.063], 0.980 [0.674, 1.363]; Δ 11.11 pp [-1.85, 23.15], 0.00 [0.00, 0.00];
  variance components/SDDs; censoring ratios 0.896 [0.747, 1.071], 0.980 [0.685, 1.357];
  shares, counters, pass-rate-by-month).
- Tier A/Tier B set sizes and Tier B licences: `data/bench/sets/milestone.json` has 54 tasks
  and 43 of them have Step 1 milestone run records (11 do not); `data/bench/sets/tierb.json`
  has 15 tasks from 8 repositories; newest `tierb-records.jsonl` records for the admitted
  15 are `checked` and give 11 MIT, 2 Apache-2.0, 2 BSD-3-Clause, matching
  `docs/bench/ATTRIBUTION.md`; the two `deepset-ai__haystack-10547` records are rejected at
  the hub check, matching `docs/bench/step2/tierb.md` and the `TIERB COMPLETE processed=81
  validated=20 rejected=61 reason=target` status line.
- B8..B14 lines in `reports/step2-report.md:336-344` match `docs/decisions.md:2832-2838`
  verbatim; the B14/E-086 notes at `:346-353` match `docs/decisions.md:2839-2840`. The
  E-086 numbers (124 attempts/arm, 9,342 arm B main+compaction requests, 0 failures, 0
  configuration errors, 3 allowed `client_disconnected` count differences, 0 unexplained,
  0 hash mismatches) match `docs/bench/step2/b11-proxy-check.md`.
- GPU ledger totals/conditions (69/69 blocks, 248 records, 0 excluded, 5 segments, 82.92
  counted, 24.91 uncounted, 7 sessions/84.43 wall hours) match
  `docs/bench/step2/measured-conditions.md` and the rendered reports; the budget-raise
  sentence in the report (line 304-306) and writeup (line 49-52) carries all four E-087
  rule-2 facts; B11 in the report is given only as the tool line plus E-086 note/counts.
- Provenance facts: pin `b13085`/`aa16847d…`, C2 file pins, `HEAD builtin OFFICIAL`/`HEAD q8
  OFFICIAL`, probe lines (`lazy-on`, `f16`, `4096/4096`, `on`, `4096`, MTP-off recheck
  `10240`), first-light 76.1 and speed-gate 87.0, MTP depth-1 `1/20` and `MTP-DIAG
  verdict=BUG`, decision-point shares `53.9…verdict=KEEP` and the 40.0%/24.2% content-marker
  sensitivity, dsh `0.2.1-rc.5` behaviour, Harbor `0.26.0` (`pyproject.toml`), environment
  strings in all seven start snapshots, and `ornith-archive.txt` ending in `note:` with its
  SHA-256 equal to `configs/model.toml` (and no Ornith file left under `models/`).
- `effortctl/README.md` install/run commands and flags exist in the code (`uv run --package`
  is a real uv flag; `--mode policy` requires `--policy`; health is not logged; 64 MiB body
  limit; 10 s connect timeout, no read/total timeout; header-free log record; `zstd
  --long=27`); `effortctl/docs/design.md` stub latency 0.093 ms matches the README claim.
- Card files: the T-224 commits touch only the card's `files_write` paths (plus kit
  bookkeeping); the rendered reports were not modified (`git show --stat f05f37d`).

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-DOC | `reports/step2-writeup.md:40-41` vs `reports/step2-writeup.md:103`, `data/bench/runs/s2-measured/scope.json` (`tierb_runs_per_arm: 1`), `reports/step2/s2-tierb.md:5` (15 valid runs per arm for 15 tasks), `docs/decisions.md` E-080 | The writeup says "Every task ran in blocks of four runs (two per arm)". That is true only for Tier A; Tier B ran two runs per task (one per arm, E-080). Replace with: "Each Tier A task ran in a block of four runs (two per arm); each Tier B task ran two runs (one per arm), as decided under E-080." Keep the 45-minute and 200-request caps sentence as applying to both. |
| F-2 | MINOR | FIX-DOC | `effortctl/README.md:76-87`, `effortctl/policies/passthrough.toml:15-16`, `effortctl/src/effortctl/turns.py:11-12,37-47,75-85`, `effortctl/docs/design.md:103-127`, `README.md:389-390` | Four inaccuracies in the tool docs: (a) README's "evaluated in order: `first` … `compaction`" reverses the code — `turn_class` checks `request_class` == compaction before the no-assistant-message test (`turns.py:84-85` before `:81`); (b) the compaction content marker is the hard-coded `COMPACTION_PROMPT` in `turns.py:12`, not "recorded in the policy" (the policy only has `compaction_purpose`); (c) `passthrough.toml` does not have "both fields `none`" — `effort_field = "none"`, `budget_field = "reasoning_budget_tokens"` (only every class's budget is `none`); (d) `policies/v1.toml` exists but README lists only passthrough/v2/example. Also update `effortctl/docs/design.md`'s stale turn-class list and policy example (`levels = ["high","medium","low"]`, `budget_field = "reasoning_budget"`, purpose-only compaction) or stop pointing readers there for the policy format from `README.md:389-390`. |
| F-3 | MINOR | FIX-DOC | `reports/step2-report.md:62`; `docs/decisions.md:2280` (E-047 scope), `docs/decisions.md:2336` (E-050 rule 3: "The separate Q8_0 head is out: T-236 deleted it under E-047") | The report says "the separate Q8_0 head was removed under E-050". It was deleted by T-236 under E-047; E-050 confirmed it is out. Rewrite to attribute the deletion to E-047/T-236 and the confirmation to E-050. |
| F-4 | MINOR | FIX-DOC | `reports/step2-report.md:413`; `docs/decisions.md:2725` (E-078 scope: "The 1.51 counted hours of the two second attempts stay in the ledger and count toward the 20-hour pilot limit"); `reports/step2/s2-milestone.md` Not-counted-attempts table | "left the two second attempts in the records and ledger as not counted (1.51 counted GPU hours)" contradicts itself and E-078: the ledger keeps 1.51 counted hours toward the budget; only the unit's outcome analysis marks the later attempts not counted. Rewrite e.g. "left the two second attempts in the records (marked not counted for unit outcomes) and in the ledger, where their 1.51 hours count toward the budget". |
| F-5 | NOTE | FIX-DOC | `reports/step2-report.md:383-384` | "It cannot separate the effect of the budget policy from model variance" is unclear/incorrect: both arms use the same model, so there is no model confound; say run-to-run/sampling variance (or drop the clause). |
| F-6 | NOTE | DECIDE | `effortctl/README.md:12`, `effortctl/CHANGELOG.md:3`, `effortctl/pyproject.toml:3` | README/CHANGELOG call v0.1.0 effortctl's first release while the package metadata is still `version = "0.1.0.dev0"` (and `effortctl/pyproject.toml` is outside this card's `files_write`). Options: (A) leave any version bump to the release/split task T-227 and add one line to README/CHANGELOG that the package version moves at the split; (B) decide now that v0.1.0 should be set in pyproject via a follow-up card. Not a T-224 blocker. |

## Task verdict

changes-requested

## What I did not verify

- No GPU work was run and none is needed for this light, documentation task; no
  gpu/exclusive-machine task was in progress (all tasks in `wf.sh status` are done,
  accepted or todo).
- I did not re-render `reports/step2/s2-milestone.md` and `s2-tierb.md` from the renderer;
  T-254 cycle 2 recorded them byte-identical to a fresh render and T-224 did not modify
  them, so I compared the umbrella report's numbers against the committed rendered files
  and the acceptance hashes instead.
- I did not re-run the full pytest or ruff suites; no source, test, config or effortctl code
  was changed by T-224 (`git show --stat f05f37d 23c4a7e 6768e53`), and I only re-ran the
  six `check_doc_numbers.py` commands and the acceptance.
- I did not re-read all 248 run records or proxy logs; I relied on the committed B11
  check output, the rendered analysis/reports and targeted checks of admission records,
  sets, Tier B records, ledger totals and measured-conditions.
- I did not verify external network facts (dsh's CONTRIBUTING URL, the GitHub issue list,
  the chat-template quote in `docs/recon/step2/scouting.md`); I checked the drafts against
  the committed recon/decision docs only, and confirmed nothing was filed (both drafts say
  so and are under `docs/upstream/` only).
- I did not re-hash the 21 GB Ornith archive on `/mnt/hdd`; I checked the recorded note and
  SHA-256 against `configs/model.toml` and that the original SSD file is absent (T-254
  cycle 1/2 verified the archive bytes).
- I did not audit every escalation E-001..E-087 for omission from the report's deviations
  section; I checked every decision the report cites and scanned E-043..E-087 for
  data-touching decisions not mentioned.
- I did not verify integer-only claims mechanically (the doc-number tool checks decimals
  only); the integers I checked were by targeted comparison against JSON/rendered/source
  files as listed above.
- `.workflow/acceptance/T-224.json` gained run 2 from `wf.sh accept`; `review-open` and
  `review-verdict` will touch kit state and archive this report.