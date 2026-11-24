# Review T-107 (cycle 2)

## Model

Running as: qwen4-max-preview (single model for executor and reviewer; adversarial
re-derivation — nothing trusted that I could not re-derive).

Cycle 2 was already open (event seq 617, opened 2026-11-24T12:11:44Z by the
address-review bookkeeping); `wf.sh review-open` was correctly skipped — it requires
`done`/`changes-requested` and would have refused. This verdict closes the open cycle
(max_review_cycles = 2).

Commits reviewed: `db60b42` (F-1 code fix + F-2/F-3/F-5 doc fixes) and `4156b0a`
(index `last_used` churn from re-running the docker-marked tests), on top of the
cycle-1 work commit `7a506bb`.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-107` myself (run 4, at HEAD `4156b0a`, 0 failures).

| item | verdict | note |
|---|---|---|
| A1 | PASS | re-ran: `55 passed, 2 deselected in 0.13s`, exit 0 — 53 from cycle 1 + the 2 new F-1 tests. The 2 deselected are exactly the docker-marked tests, which I ran separately (below). |
| A2 | PASS | live line `ADMISSION STOPPED processed=3 admitted=2 dev=2 milestone=0 rejected=1 reason=end-of-list`; grep count 1; output hash identical to runs 2–3. |
| A3 | PASS | live line `IMAGES ssd_gb=7.6 archive_gb=3.3 archived=2`; grep count 1; hash identical to runs 2–3. |
| A4 | PASS | ruff check + format --check, exit 0; hash identical to runs 1–3. |
| A5 | PASS | candidates.json: 215 rows (>= 150); keys exactly `created_at,id,licence,repository`; id order equals `configs/bench/pool-2026.txt` (the E-018 pool) exactly. |
| A6 | PASS | all 7 sub-claims re-derived (below). |

Evidence-file hashes in run 4 match run 3 exactly (admission.md `1a86acbd…`,
candidates.json `f1ee644f…`, test_admit.py `982302f8…`). `tools/check_doc_numbers.py
docs/bench/admission.md`: 4 numbers verified, 7 sources.

**Heavy item run, not deferred:** no gpu or exclusive-machine task was in progress
(status: T-107 in-review, nothing running; no campaign, no llama-server). I re-ran the
two docker-marked tests myself: `uv run pytest -q tests/bench/test_admit.py -m docker`
→ **2 passed in 19.57 s** on the real pandas image — `test_real_spike_task_passes_r15`
(all R15 checks pass, digest/size/archive match spike-task.json) and
`test_real_container_priority_and_no_network` (cpu.weight < 100, cpu.max quota 200000,
nice 10, io.weight 100, no eth0). These tests advance `index.json` `last_used`; I
restored that file to HEAD afterwards (`git restore`, hash `d2a21078…` before = after)
so the tree is clean; no containers were left behind (`docker ps -aq --filter
label=smallbench` = 0). This is the same legitimate churn the executor committed in
`4156b0a`.

### A6 sub-claims, independently re-derived

- **Agent text = problem statement only.** `loader.py:104` `agent_text=row["problem_statement"]`;
  patch kept separately for validation; `test_agent_text_is_problem_statement_only`.
- **Every R15 check has a built-to-fail test.** Confirmed in test_admit.py (a/b/c-flaky/d/e/f-digest/g)
  plus size at manager level; unchanged since cycle 1 (test_admit.py hash identical).
- **All image ops through one locked manager.** Grep of `src/smallbench`: the only
  `pull/save/load/rmi` definitions are in `images/manager.py`; the hits in job.py /
  loader.py / `__init__.py` are a comment, a docstring and re-exports. Every public op
  holds `.locks/docker-images.lock` via `_lock`.
- **Nothing written to /mnt/hdd unless a mountpoint.** `save_archive` raises
  `not-mounted` first (manager.py:349); `test_no_archive_write_when_not_mounted`.
- **Records append-only.** `git diff 7a506bb..HEAD -- records.jsonl` is empty — the 3
  records are byte-identical to the work commit; records 1–2 keep the pre-fix
  `leaked_lines: []` schema (verified empty). `append_record` opens `"a"` + fsync.
- **Containers have no network.** `--network none` (checks.py:52); re-proven on the
  real image by the docker-marked test I ran (no eth0).
- **No dataset text committed.** candidates.json carries only ids/repos/dates/licences;
  records carry counts, statuses, line numbers and commit hashes (inspected record 1:
  a = per-run test-status counts, d = empty leak list, g = commit hashes);
  `data/bench/cache/` is gitignored (`git check-ignore` confirms).

### Numbers re-derived from raw evidence (not from the executor's report)

- image-sizes-first100.json: 100 sizes, sum **183.1 GB**, mean **1.83 GB**, max
  **7.53 GB** — all match admission.md. The rejected keras-22642 entry is
  4329866252 B = **4.33 GB** compressed (the doc's derived number picks the right
  keras entry; there are 3 keras candidates in the first 100).
- Archive: `sha256sum` of both `/mnt/hdd/local-ai-docker-archive/*.tar.zst` files
  equals index.json (pandas `fada497d…`, tespy `61307e9d…`); sizes 1678061800 /
  1612100832 B match index.json and spike-task.json. Real files, not hand-written.
- Records: minutes 0.13 / 1.46 / 3.12 match the doc table; keras reason
  `uncompressed 14115176463 B > image_max_gb` (14.1 GB derived correctly); all 7
  checks in the keras record carry the size error as detail (the doc says so, and
  cycle-1 F-4's rejection covers it).
- Job logs: both detached job dirs exist; the resume job's 3 HEARTBEAT lines are
  exactly 60 s apart (11:44:13 / 11:45:13 / 11:46:13) with `op=admit keras-team__keras-22642`.
- limits.toml: 40 / 10 / 400 / 20 GB and max_parallel_containers 2 — all match the doc.
- `admit verify` exits 1 (STOPPED, 3 of 215 processed, not COMPLETE) — correct per S3.
- Progress-log entry present with `executor model: Qwen4 Max Preview`, matching
  docs/recon/executor-model.txt (D18).
- Step 0 freeze: the task's full diff (`7a506bb^..4156b0a`) touches only files_write
  paths plus kit bookkeeping (.workflow/, PROGRESS.md, reviews/, REVIEW_REPORT.md).
  No frozen path changed.

## Cycle-1 findings: disposition verification

| r1 finding | disposition | verified |
|---|---|---|
| F-1 MAJOR FIX-CODE (cap on archive load) | accept → fixed in `db60b42` | **Verified.** `ensure()` now calls `_enforce_ssd_cap()` after a successful load (manager.py:252–260), with `ssd-cap` rollback that keeps the index entry. Eviction keeps evicted archived entries (manager.py:335–338). I proved the 2 new tests fail without the fix (monkeypatched `_enforce_ssd_cap` to a no-op in memory: eviction test → AssertionError, stop test → DID NOT RAISE) and pass with it. |
| F-2 MINOR FIX-DOC (schema drift note) | accept → fixed | **Verified.** admission.md:105–108 notes records 1–2 carry pre-fix `d:{pass,leaked_lines:[]}` (empty); confirmed against the actual records. |
| F-3 MINOR FIX-DOC (E-018 label) | accept → fixed | **Verified.** "Pre-release tasks, contamination not excluded (E-018 rule 1)" above the verdict table (admission.md:118). E-018 exists in docs/decisions.md and authorizes the 215-id pool. |
| F-4 NOTE (error-path discards partial checks) | reject | **Rejection accepted.** Optional by the finding's own wording; the keras verdict (rejected) is correct, the behavior is documented (admission.md:130–132), and append-only means the existing record could not be altered anyway. |
| F-5 NOTE FIX-DOC (set=null case) | accept → fixed | **Verified.** admission.md:25–28 documents the admitted/set=null case; matches job.py and test_admit.py:332–347. |

## Findings

One new finding (numbering continues the task's sequence). The cycle-1 fixes
themselves are sound; this is an edge case the fix faithfully mirrored from the
pull path, where it pre-existed cycle 1.

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-6 | MINOR | FIX-CODE | src/smallbench/images/manager.py:320–342 (`_enforce_ssd_cap`), call sites :255 and :279 | Self-eviction edge: when fixed unlabelled SSD use is under the cap but the incoming image pushes over it, and no other evictable image exists, the LRU loop evicts the just-loaded/pulled image itself (it is index-listed and local), `system_df` drops under the cap, and the function returns success — so `ensure()` returns an entry whose image no longer exists. Proven in-memory with the test FakeDocker on **both** paths (cap 1.5 GB, unlabelled 1.2 GB, incoming 1 GB: ensure returned `sha256:aaaa`, image removed). Pre-existing on the pull path; the F-1 fix mirrored it onto the load path. Consequence: a downstream container-start failure (task rejected / infra error) instead of a clean `ssd-cap` stop; the cap itself is never breached and no data is lost. Trigger is narrow: unlabelled use within one image-size of 40 GB (currently ~2 GB of spike-era images). Cheapest fix: pass the incoming image id into `_enforce_ssd_cap` from both call sites and skip it as an eviction candidate, so the loop ends in `SsdCapError` and the existing rollback runs; +1 test. Disposition before T-112's full admission relies on the manager (a follow-up card or riding along with the next manager-touching card is fine — it does not block T-107's acceptance). |

## Task verdict

accepted (cycle 2, 1 finding)

All six acceptance items pass on my own re-run, the real-docker tests pass on my own
re-run, every r1 disposition is verified (F-1's fix provably catches the bug), every
doc number re-derives from raw evidence, and the freeze/append-only/privacy rules hold.
F-6 is a narrow, pre-existing edge case with a cheap fix and no cap-breach or data-loss
consequence; with the review-cycle budget exhausted (2 of 2), blocking acceptance over
it would force an escalation disproportionate to the finding. It is recorded for
disposition before T-112.

## What I did not verify

- The full CI suite was not re-run; only the three T-107 test files (A1), the two
  docker-marked tests, and ruff (A4).
- The S5 detached job was not re-run end to end. Its records, both job logs,
  heartbeats, status.json and the live image/archive state were re-derived, and
  `admit_one` on pandas was re-run for real via the docker-marked spike test; tespy's
  R15 run was verified statically (record + archive hash + live Docker), not re-run.
- Upstream services were not re-queried (HF source rows, GitHub/Docker Hub APIs, the
  registry manifest API). The cached sizes file, the committed pool/candidates and
  live Docker were verified against each other. The `registry_digest == image_id`
  oddity was confirmed against live Docker in cycle 1; I did not re-check it.
- F-6 was proven on the FakeDocker, not on real Docker near the cap (that would need
  ~38 GB of unlabelled images; I did not manufacture that state).
- `src/smallbench` modules outside the task diff (cli, ledger, etc.) were not audited
  beyond the image-op grep.
- The `/tmp/local-ai-research-t107/first3.json` scratch file was not inspected (its
  content is implied by the job log processing exactly the pool's first three ids).
- My in-memory probes used /tmp scratch dirs (`t107-review-*`); the only repo writes
  this review made are REVIEW_REPORT.md, the kit's own acceptance run-4 record
  (`.workflow/acceptance/T-107.json`, written by `wf.sh accept`), and the
  restored-to-HEAD index.json after the docker tests.
