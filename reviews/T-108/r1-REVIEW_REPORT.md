# Review T-108 (cycle 1)

## Model

Running as: qwen4-max-preview (the config's single executor/reviewer model;
docs/recon/executor-model.txt reads "Qwen4 Max Preview").

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-108` myself (run 2, 0 failures). Heavy items: none
deferred — no gpu/exclusive-machine task was in progress (no llama-server, no containers,
GPU lock free), and the acceptance items are all cheap. I also re-ran the full
`BENCH_CI_CMD` and re-derived the evidence from raw artifacts.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q tests/bench/test_run.py tests/bench/test_dsh_agent.py -m "not gpu and not docker"` → **32 passed in 1.13s**. The tests are substantive fakes (FakeServer/FakeTrial/FakeEvalRunner/FakeMgr/FakeSampler), not stubs: every R8/R17 case, both limits, props<65536, ledger-start-before-launch, timestamp order, schema, never-healthy server, server-always-stopped/ledger-always-ended, watchdog at cap+O, health wait O−2, second-attempt own file, allowlist-only env, plus the two smoke-run regression tests. |
| A2 | PASS | `find … '*__[ST]__0__a1.json'` → exactly 2 (S a1, T a1); `run check-record data/bench/runs/smoke` → `CHECK-RECORD … records=3 problems=0`, exit 0. Note: the card's `a1` pattern matches the **infrastructure-error** T a1, not the effective T a2; I verified S4's stronger checks directly on the effective records: sum predicted_n 32246 (T a2) and 28586 (S a1), both > 0; per-slot 65536; 17 and 16 counted link samples, all "4, 8". |
| A3 | PASS | Keys present. Stronger: I re-ran `env.collect_baseline()` against the live machine — **every R13 hash matches** the stored baseline (kernel, driver, CUDA, libcudart, llama-server, model, dsh lockfile, dsh tree, Node runtime, bench-commands.env); `idle_link_check()` → (True, '4, 8'); `check_env(stored)` → []. |
| A4 | PASS | `overhead_minutes = 6` (int ≥ 5). Re-derived D14: spike S6 re-run 97 s + 121 s = 218 s (runner-spike.md:596); smoke T a2 4+13 = 17 s, S a1 6+13 = 19 s (from the records' timestamps/server_seconds/agent_seconds). 1.5×218/60 = 5.45 → ceil 6 → max(5,6) = 6. See F-1 for the inclusion-rule ambiguity. |
| A5 | PASS | ruff check + `ruff format --check` clean. Full `BENCH_CI_CMD` re-run: uv sync --frozen, ruff (All checks passed, 350 files formatted), **1232 passed, 4 deselected in 271.60s**, shellcheck — exit 0. Matches the progress-log claim exactly. |
| A6 | PASS | `! pgrep -x llama-server` true; `git status --porcelain -- src/smallpc configs scripts` empty. The committed diff 561583f..41c22ef touches **no** Step 0 frozen file (src/smallpc, configs/server|sweeps|harness|workloads|model, data/raw, data/analysis, reports, scripts, CLAUDE.md, pyproject.toml, uv.lock, ci.yml). |
| A7 | PASS (judgement) | Clause by clause: (1) fresh server per attempt through launch-server.sh/stop-server.sh — 3 ledger start/end pairs (402/514/493 s), each with its own data/logs/bench-… run dir, argv.txt (explicit port 8080, absolute paths) and stop-status.json; (2) cap limits agent time only (`timeout --signal=INT --kill-after=30 cap_s`), watchdog armed at (cap+O)×60 from server start (unit.py:468, tested); (3) every attempt its own record via O_EXCL (record.py:160, tested); (4) container overlay byte-equivalent to the spike's probe-nonet.yaml (network none, NET_ADMIN, R11 allowlist; only the DSH_LOCAL_API_KEY line order differs), mounts = node-runtime + dsh read-only + per-attempt bridge socket, no Docker socket/home; (5) outcomes follow R8/R17 (T a1 infra container, T a2 unresolved empty patch, S a1 unresolved resolved=False; 32 tests); (6) per-request timings re-derived from server.log with smallpc.requests + dsh.classify/attach_usage — **byte-for-byte equal** to both records' `requests` and `request_totals`; (7) ledger start fsynced before launch (ledger.py:32-33), end after stop, also on failure (tested); (8) no Step 0 file changed. |

Additional re-derivations (all match the records): patch SHA-256/bytes vs the gitignored
transcript `.patch`; `usage_totals` and `max_context_tokens` from `.events.jsonl`;
`telemetry` summary from `telemetry.csv` (976/1023 rows; min_free uses the real
memory.total 16311 MiB, confirmed via nvidia-smi); ledger total **GPU_HOURS 1.00**
(3588.87 s of end+add lines); detached job status.json for t108-smoke-T/T2/S
(gpu:true, with-gpu-lock.sh, exit 4/0/0, timestamps equal to the ledger); stock and tuned
bench server configs byte-identical to the Step 0 files; no username/home path in any
committed record or doc. The S agent patch is a genuine partial fix (construction.py +
an added test), consistent with the eval's 7 FAIL_TO_PASS FAILED / 1008 PASS_TO_PASS PASSED.
The ~2 s evaluation is real, not a stale report: the spike records pytest 0.77 s for these
two files (runner-spike.md:548), and T-107's admission passed R15(a)/(b)/(c) with the same
mechanism.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | docs/bench/run-record.md:134-148; configs/bench/limits.toml:9-13; docs/recon/runner-spike.md:426-430,486 | The O=6 derivation uses only the **passing** spike trial (S6 re-run, 218 s) and the two effective smoke attempts, without stating that failed attempts are excluded. The first S6 attempt's recorded timestamps give 40 s + 354 s = **394 s** non-agent (runner-spike.md:426-430,486), and smoke T a1 has no agent_start (402 s server lifetime). Under a strict reading of D14 ("the longest … measured in the spike and smoke runs") O would be ceil(1.5×394/60) = **10**. The card S4's pointer ("the non-agent server times of the spike (docs/recon/runner-spike.md)") resolves to that doc's single "Non-agent server times:" passage (218 s), so the executor's value follows the card, and O=6 leaves a 4-minute health window against ≤9 s observed startup — safe. Add one sentence to §S4 stating the inclusion rule (valid trials only; failed attempts excluded because their teardown includes a killed eval / escalation work) and the O=10 sensitivity, so the planning chat can overrule cheaply before any night. No re-measurement. |
| F-2 | NOTE | FIX-DOC | docs/bench/run-record.md:58-59 vs src/smallbench/run/record.py:35-67 | The doc says "Every field is written by unit.py and checked by record.py", but `REQUIRED` omits `infra_detail`, `usage_totals`, `turn_end_reason`, `patch_bytes` (and `transcript`). Soften the sentence to "the required fields", or add those keys to REQUIRED. The schema check covers every field R8/R11/D14/B3 depend on. |
| F-3 | NOTE | FIX-DOC | docs/bench/run-record.md:118; docs/progress-log.md T-108 S4; data/bench/cache/runs/smoke/…T__0__a2/dsh.cordis.patch.yml (maxTokens 16384); events last step_end totalTokens 62683 | "context limit" is loose: T a2's turn_end reason is `max-tokens` at 62683/65536 context with a rendered per-turn maxTokens of 16384 — the run did not reach the context window. Smoke is never reported (R10), but say "turn ended max-tokens at 62683/65536 context" so later analysis is not misled. |
| F-4 | NOTE | (Zack's cleanup; no repo change) | /tmp/local-ai-research-bridge/pandas-dev__pandas-64104__T__0__a1.sock (root:root empty directory, created 12:48:12Z); docs/progress-log.md T-108 open issue 1 | The orphaned T a1 trial left a root-owned empty directory where the per-attempt socket was (Docker recreated the unlinked bind source). Already disclosed in the progress log. R11's "removed afterwards" holds for the socket file; the directory needs Zack: `sudo rmdir /tmp/local-ai-research-bridge/pandas-dev__pandas-64104__T__0__a1.sock`. Harmless to later attempts (different socket names). |
| F-5 | NOTE | (informational) | data/bench/runs/smoke/*.json `commit` = 561583f; git diff 561583f..41c22ef -- data/bench/images/index.json | The smoke records carry the HEAD from **before** the T-108 code commit (41c22ef), because S4 commits after the runs — correct per the card, but they do not identify the code that produced them; the campaign's first night must record its own commit (R14). `data/bench/images/index.json` `last_used` advanced (12:11:35→12:58:55), outside files_write — an unavoidable side effect of the card-required ImageManager.ensure, the same pattern T-107 accepted. |

No BLOCKER or MAJOR. The executor's report and my re-run agree on every acceptance item
and every number I re-derived.

## Task verdict

accepted

## What I did not verify

- **No GPU or container work was re-run.** I did not start a server, a container, an image
  pull/load or a new smoke run. The smoke records were verified against their existing raw
  artifacts (server.log, telemetry.csv, events.jsonl, .patch, job status.json, ledger), not
  re-measured. A re-measurement was neither needed nor ordered.
- The real container's environment and network isolation were not re-probed in T-108; I
  relied on the spike S5 recorded proofs (runner-spike.md:340-388), the byte-equivalent
  overlay and the static allowlist test. The T-108 smoke containers themselves were not
  inspected (they are removed).
- The evaluation container's pytest output was not read directly (the container is gone);
  I cross-checked the ~2 s eval duration against the spike's recorded pytest 0.77 s and the
  report's 1015 test names, and T-107's R15 admission with the same mechanism.
- The orphaned Harbor trial's internal failure (harbor.log ends with DownloadVerifierDirError)
  was not re-derived; I accepted the doc's mixed-case-filter root cause, which the regression
  test (test_run.py:611) covers.
- The campaign path (block_position, 4-run blocks, R16 budget/deadline checks across a night,
  R12 night sampler, R14 frozen-code gate) is T-111's; only the standalone `run unit` contract
  was exercised here.
- I did not read PLAN.md whole, the executor's chat reasoning, or the T-109/T-110 cards.
- check_doc_numbers.py verified 6 numbers in run-record.md and 4 in dsh-agent.md; I did not
  independently re-derive every prose claim in those docs beyond the ones named above.
