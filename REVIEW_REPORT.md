# Review T-205 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially from the committed tree at HEAD
`77f8591` (work commit `862f5d5`), re-deriving every acceptance item and reading the evidence
files and code, without the executor's reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-205` myself (run 2, failures: 0; evidence hashes matched the
card's `/mnt/data/local-ai-research/.workflow/acceptance/T-205.json`). One row per item:

| item | verdict | note |
|---|---|---|
| A1 | PASS | `shellcheck scripts/build-llama-pinned.sh scripts/launch-server-step2.sh` → exit 0, no output. Re-ran directly. |
| A2 | PASS | `uv run pytest -q tests/test_build_llama_pinned.py tests/test_launch_server_step2.py` → `15 passed in 1.26s` (7 + 8, matching `docs/recon/step2/build.md:129,134`). Only the pytest timing differs between acceptance runs, hence the changed A2 output hash. |
| A3 | PASS | `ruff check` + `ruff format --check` on both test files → exit 0. |
| A4 | PASS | `bash scripts/build-llama-pinned.sh b12999 --dry-run` prints exactly the block in `docs/recon/step2/build.md:37-46` (clone, checkout, configure, build, sha256sum, write); `git status` clean for `launch-server.sh`, `build-llama.sh`, `data/env/build-info.json`, `third_party`. |
| A5 | PASS | Judgement item, re-derived: (a) the script's only write destinations are `$TP`, `$TP/llama.cpp-$tag{,/build}` and `data/env/step2/build-info-*.json`; the clone is `--reference`/`--dissociate` (reads b12208, writes only the new tree), and a target equal to `third_party/llama.cpp` is impossible because TAG must match `^b[0-9]+$`; (b) the CMake flag array and `TARGETS` are byte-for-byte Step 0's, and the test compares both lists; (c) A50 (`docs/recon/T-202.md:208-220`) says a server TOML cannot name the binary, so the S2 "otherwise" branch applies and Step 0's launcher is untouched (diff is limited to the binary/model block); (d) every acceptance item is an enumerated command or the recorded manual check in `docs/recon/step2/build.md:126-141`. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/recon/step2/build.md:5`; `docs/progress-log.md:1294`; `tests/test_launch_server_step2.py:88-93` | The prose says "No build was run and no server was started", but the launcher test starts the fake fixture `tests/fixtures/fake_llama_server.py` through `launch-server-step2.sh`. Rephrase to "no real build ran and no real llama-server was started; the launcher tests start the fake fixture" so the claim is literally true. |
| F-2 | NOTE | FIX-DOC | `docs/progress-log.md:1290-1297`; `docs/plans/step-0-baseline.md:817-819` | §12.5 requires date, WP, status, **commit**, key results and open issues; this entry omits the commit. Add the work commit `862f5d5` to the status line (T-201/T-202 have the same omission, so this is consistency, not a T-205 regression). |
| F-3 | NOTE | FIX-DOC | `docs/recon/bench-commands.env:39-42`; `docs/recon/step2/build.md:61-63`; card S2 | The card's S2 says the launch command carries `$CONFIG` and `$PORT`; `STEP2_LAUNCH_CMD` carries `$CONFIG` only. No functional gap — the port is the TOML's `port` key and the launcher refuses a rendered argv without `--host/--port` — and the env comment already says so. No change required; if touched, make the `$PORT`-comes-from-`$CONFIG` relationship explicit in the variable's comment. |
| F-4 | NOTE | FIX-CODE (optional) | `tests/test_launch_server_step2.py:162-178` | The "diff limited" test accepts any added line containing `binary`, `model`, `render_toml`, `argv[0]` or starting with `#`, so an unrelated line carrying one of those words would pass. It does satisfy the card's S3 requirement; tighten with an equality on the exact added-line set only if this guard matters later. No functional defect. |

No BLOCKER or MAJOR findings. The evidence content matches the code: the documented dry-run
output is reproduced verbatim, the test counts (7/8) and the shellcheck claim are correct, the
CMake flags/targets equal Step 0's, and the recorded evidence hashes still match after re-running
acceptance. The numbers in `build.md` (b12969, 6/4 jobs) are plan rules, and
`tools/check_doc_numbers.py` reports no decimal numbers in the file.

## Task verdict

accepted

## What I did not verify

- No real clone, build or llama-server launch was performed (all checks were `--dry-run`, the fake
  fixture server, or code reading). The existence/fetchability of upstream tag `b12999` and the
  real `--reference`/`--dissociate` clone were not exercised.
- No real Step 2 server TOML exists yet (T-216/T-220 write it); the launcher/renderer were tested
  only with a synthetic schema-valid config. TOML formatting variants (single quotes, `binary` in a
  table, multiline values) are not covered by the `sed` extractors or the tests.
- A4's `git status --porcelain -- ... third_party` path cannot detect writes inside the gitignored
  `third_party/` tree (it is `.gitignore:3` and a nested repo). I verified the "b12208 untouched"
  property by reading the script (fixed `TARGET`, read-only `--reference`, no other write commands)
  rather than by this mechanical check.
- The `--scout` path was checked only by dry-run; the OOM-retry branch and the JSON writer were not
  executed.
- I did not run the full repository test suite or CI, and did not re-check the nvcc binary's version
  at build time beyond the absolute `/opt/cuda/bin/nvcc` path (A44 records 13.5; Step 0's November
  `data/env/build-info.json` records 13.4).
- I did not read or ask for the executor's chat reasoning (unavailable by design).