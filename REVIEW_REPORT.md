# Review report — T-107 (Tasks, image manager and admission validator)

- Running as: qwen4-max-preview (single model for executor and reviewer; adversarial re-derivation)
- Date: 2026-11-24
- Cycle: 1 (max_review_cycles = 2)
- Commit reviewed: `7a506bb` (work) + `065ac77` (bookkeeping)

## Task verdict

changes-requested (cycle 1, 5 findings)

One MAJOR FIX-CODE finding against card S2 / decision D16; all six acceptance items PASS.

## Acceptance items (re-run myself, `wf.sh accept T-107` run 2)

| Item | Check | Verdict | Evidence |
|---|---|---|---|
| A1 | pytest tasks/images/admit `-m "not gpu and not docker"` | PASS | re-ran: `53 passed, 2 deselected in 0.13s`, exit 0; matches run 1 |
| A2 | `admit status` one-line format (grep count 1) | PASS | live line `ADMISSION STOPPED processed=3 admitted=2 dev=2 milestone=0 rejected=1 reason=end-of-list` |
| A3 | `images status` one-line format (grep count 1) | PASS | live line `IMAGES ssd_gb=7.6 archive_gb=3.3 archived=2` |
| A4 | ruff check + format --check | PASS | accept run 2 exit 0 |
| A5 | candidates.json >= 150 | PASS | 215 rows; keys exactly `created_at,id,licence,repository` |
| A6 | manual judgement (7 sub-claims) | PASS | each sub-claim independently re-derived below |

Run 2 output hashes match run 1 for A1–A5; evidence-file hashes identical
(admission.md `472b95e5…`, candidates.json `f1ee644f…`, test_admit.py `982302f8…`).

### A6 sub-claims, independently verified

- **Agent text = problem statement only.** `loader.make_task` sets `agent_text=row["problem_statement"]`
  (loader.py:104); patch kept separately for validation. `test_agent_text_is_problem_statement_only`
  asserts patch/hints excluded. `check_agent_text` (checks.py:116) records line numbers only.
- **Every R15 check has a built-to-fail test.** a: test_admit.py:207; b: :213; c (flaky): :219;
  d: :180; e: :227; f (digest): :232 + size at manager level test_images.py:113; g: :238.
- **All image ops through one locked manager.** Independent grep of `src/smallbench` + `scripts`:
  no `pull/save/load/rmi` outside `images/manager.py` (the 4 ops are defined there). Every public
  op (`ensure`, `save_archive`, `remove`, `status`) holds `.locks/docker-images.lock` via `_lock`.
- **Nothing written to /mnt/hdd unless a mountpoint.** `save_archive` raises `not-mounted` first
  (manager.py:337); `test_no_archive_write_when_not_mounted`. `mountpoint -q /mnt/hdd` = mounted now.
- **Records append-only.** `append_record` opens `"a"` + fsync (job.py:57). The first two records
  retain their pre-fix schema and original timestamps (not rewritten); resume skipped them
  (job log heartbeats + `test_resume_skips_processed_tasks` asserts the prefix is untouched).
- **Containers have no network.** `--network none` (checks.py:52); `test_container_start_flags`;
  docker-marked `test_real_container_priority_and_no_network` asserts no eth0 on the real image.
- **No dataset text committed.** `git grep` for problem_statement/patch/test_patch/hints/FAIL_TO_PASS
  in the three committed data files: none. candidates.json carries only ids/repos/dates/licences;
  records carry counts, line numbers and hashes; `data/bench/cache/` is gitignored and uncommitted.

## Evidence I re-derived (not trusted from the executor's report)

- **Download sizes** (`data/bench/cache/sources/image-sizes-first100.json`, 100 sizes, 0 errors):
  sum **183.1 GB**, mean **1.83 GB**, max **7.53 GB**, keras **4.33 GB** — all match admission.md.
- **Archive integrity:** `sha256sum` of both `/mnt/hdd/local-ai-docker-archive/*.tar.zst` files
  equals index.json exactly (pandas `fada497d…`, tespy `61307e9d…`); file sizes 1678061800 /
  1612100832 B match index.json. Files are real, not hand-written.
- **Live Docker:** pandas/tespy `Id`, `Size` (5600604017 / 5729222780) and `RepoDigests` match the
  records and index.json; keras image is gone (removed after rejection); `docker system df` Images
  = 7.638 GB → `ssd_gb=7.6`.
- **D12 order:** candidates.json ids == `configs/bench/pool-2026.txt` (215) exactly; pool file
  predates T-107 (committed in T-104 `7b0cfe8`, decision E-018). Loader raises on any mismatch.
- **R15b correctness:** the source parser (`cache/hub/pandas…/tests/parser.py:515–519`) computes
  `resolved = fail_ok and pass_ok`, requiring every F2P **and** P2P to be PASSED/XFAIL — matches
  R8/R15b and the doc claim; `check_abc`'s b-check relying on `resolved` is therefore correct.
- **S5 run mechanism:** job status.json shows `job.run(candidates_path=/tmp/local-ai-research-t107/first3.json)`
  via run-detached (gpu:false, exit 0) — a scratch 3-candidate file; the committed 215-list was never
  truncated. Heartbeats exactly 60 s apart. `admit verify` exits 1 (STOPPED, not COMPLETE), as documented.
- **Step 0 freeze:** T-107 commit touches only files in `files_write`; no frozen path changed.
- **Pre-release dates:** all 215 candidates pre-date 2026-08-20 — a **decided** deviation (E-018
  replaces D11's fresh-candidate rule for Step 1), faithfully inherited by the loader, not a T-107 defect.

## Findings

| ID | Severity | Action | Finding | Evidence pointer |
|---|---|---|---|---|
| F-1 | MAJOR | FIX-CODE | SSD cap not enforced on the archive-load path. `ensure()` returns a successfully loaded image without calling `_enforce_ssd_cap()`; only the pull path enforces the cap. Card S2 and D16 require Docker's total SSD use kept under `docker_ssd_cap_gb` (40). Archive loads are the common path in T-112's full admission and the campaign (after eviction), so SSD use can grow past 40 GB unchecked. No test covers cap-on-load. Fix: enforce the cap after a successful archive load (evict LRU / `ssd-cap` as on the pull path) + one test. Not exercised by the current 3-candidate data (pandas local, tespy pulled), so no re-measure. | src/smallbench/images/manager.py:244–252 (load returns) vs :270 (pull enforces); configs/bench/limits.toml:10; card S2 / D16 |
| F-2 | MINOR | FIX-DOC | Record schema drift vs the documented format. Records 1–2 carry `d:{pass, leaked_lines:[]}` (pre-D17-fix); the current code emits `leak_count`/`leak_line_numbers` and admission.md says "d keeps the leak count and line numbers". Append-only was correctly respected (old records not rewritten), but the doc does not note the evolution. Fix: note that the first two records use the pre-fix `leaked_lines` field (empty, no leak); the format description applies from the D17 fix onward. | data/bench/admission/records.jsonl:1–2 vs src/smallbench/admit/checks.py:128 and docs/bench/admission.md:93–95 |
| F-3 | MINOR | FIX-DOC | E-018 contamination label absent from the admission table. E-018 rule 1 requires "pre-release tasks, contamination not excluded" on every table showing Step 1 task results; admission.md's per-task verdict table has no label. Scope is debatable (admission verdicts vs benchmark pass rates; the progress log defers the label to results tables). Fix: add the label (or a one-line note); Zack may rule it out of scope for admission. | docs/bench/admission.md:107–111 vs docs/decisions.md E-018 rule 1 |
| F-4 | NOTE | FIX-CODE | Error-path record discards already-run check results. For keras, check d ran and passed (admit_one computes d first) but the catch-all handler replaces all checks with `{pass:false, detail:<size error>}`, so the record shows d.pass=false. Documented honestly; verdict (rejected) is correct. Card S3 says "every check's result". Optional fix: preserve already-computed checks on the error path; not required for correctness. | src/smallbench/admit/job.py:202–204; records.jsonl:3; docs/bench/admission.md:117–119 |
| F-5 | NOTE | FIX-DOC | Admitted-but-unassigned tasks (set=null). When dev is full and the milestone repo cap blocks a task, it is recorded admitted/set=null (tested). D12 is ambiguous here; the reading is defensible and tested, but such a task consumes a processed slot and an archive save while joining no set. Fix: document the unassigned case in admission.md; planning chat may clarify D12 if desired. | src/smallbench/admit/job.py:206–213; tests/bench/test_admit.py:332–347 |

Informational note (no action): `registry_digest` equals `image_id` for both admitted images —
unusual, but confirmed against live Docker `RepoDigests` and T-106's accepted spike evidence
(named registry-API URL). Faithful recording, not a defect (records.jsonl:1–2;
spike-task.json:10,17; live `docker image inspect`).

## Why changes-requested

All six acceptance items pass and the measured evidence is sound. F-1 is a genuine, narrow
unimplemented requirement (card S2 / decision D16) on a code path later tasks will exercise
heavily; the fix is small and local. It is reported as MAJOR FIX-CODE rather than waved through,
so the gap is closed before T-112's full admission run and the campaign rely on archive loads.
F-2/F-3 are cheap doc fixes; F-4/F-5 are notes. No RE-MEASURE is needed (raw data valid).

## What I did not verify

- The two `docker`-marked tests were **not re-run** (excluded from acceptance A1; they need the real
  spike image and containers). I verified their assertions statically and confirmed the live image
  state they depend on, but did not execute them. The executor reports them passing.
- The full `BENCH_CI_CMD` suite (claimed 1198 passed) was not re-run; I re-ran only the three T-107
  test files (A1) and ruff (A4).
- I did not re-fetch the HF source rows or re-query the GitHub/Docker Hub APIs; I verified the cached
  sizes file and the committed pool/candidates against each other and against live Docker, not against
  the upstream services.
- I did not audit `src/smallbench` modules outside T-107's diff (cli, ledger, etc.) beyond confirming
  no image ops leak outside the manager.
- The `/tmp/local-ai-research-t107/first3.json` scratch file was not inspected (its content is implied
  by the job log processing exactly the pool's first three ids); /tmp scratch is allowed and ephemeral.
- F1's operational impact is reasoned from the code path, not observed: no archive load has yet pushed
  SSD use past the cap (current use 7.6 GB).