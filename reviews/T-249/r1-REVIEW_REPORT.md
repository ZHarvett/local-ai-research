# Review T-249 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017. The same model executed the task; this review re-derived every claim it could and did not read the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-249` myself (run 2, 6m25s, 0 failures). All
mechanical items passed; the judgement item was re-derived from the code, the
generated hub and the live command output.

| item | verdict | note |
|---|---|---|
| A1 | PASS | `uv run pytest -q -m "not gpu"`, `ruff check`, `ruff format --check` all exit 0; `git diff --quiet step-1-final -- src/smallbench/run/eval.py` quiet. Ran the two touched test files separately: `22 passed in 0.17s`, matching the progress-log claim. |
| A2 | PASS | Live `tierb hub psd-tools__psd-tools-593-001 --check` exited 0 with `verdict=OK` (`bug_fail=10/10 bug_pass=96/96 fix_pass=106/106`). Counts match the committed `fail_to_pass.json` (10) and `pass_to_pass.json` (96). |
| A3 | PASS | Step 1 test files unchanged from `step-1-final`; `test_admit.py`/`test_endpoint.py` unchanged from `1723d15`. The task diff (11 files) touches no Step 1 file, `loader.py` or `eval.py`. |
| A4 | PASS | `! pgrep -x llama-server`; progress log names T-249; `git status --porcelain -- data/bench` empty (the hub lives under the gitignored `data/bench/cache/`). |
| A5 | JUDGEMENT → PASS | Re-derived: the generated `tests/config.json` carries the Tier B statement and both lists and differs from the source config in exactly those three keys; the generated `tests/test.sh` contains no `git checkout` and no `__HARBOR_TEST_PATCH__`; only `tests/parser.py`, `task.toml` and `environment/` are byte-equal to the source hub; the hub SHA-256 (`2e18f625…3ab6ed`) matches the progress log. |

Cross-checks beyond the mechanical items:

- The generated hub's hash recomputes to `2e18f625a9d03e460de5c0870230d79a014df02028c0bed20ed7802c003ab6ed`, exactly the value recorded in the progress log.
- Every node id in `fail_to_pass.json` and `pass_to_pass.json` lives in one of the two test files the generated runner invokes (`tests/psd_tools/api/test_psd_image.py`, `tests/psd_tools/composite/test_composite.py`), so the lists and the runner agree.
- `_evaluate` reproduces `run/eval.py:19-56`'s container sequence line for line, with `patch=None` skipping only the `git apply` (eval.py cannot take an empty patch). The fixed round calls the real `eval_patch`.
- `ensure_image` uses `Docker.inspect`/`Docker.load` (a local `docker load`), verifies the archive SHA-256, and never calls `pull`/`ensure`.
- `ContainerRunner` uses `--network none --cpus 2`; the doc's "fresh `--network none` containers, CPU only" claim holds.
- No llama-server was running and no GPU/exclusive task was in progress, so the CPU container item was run rather than deferred.

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-CODE | `src/smallbench/tierb/sets.py:144-151` | `record["hub_dir"]` is `.resolve()`d against the process CWD, unlike `records_file`/`records_path` which are normalized against `REPO_ROOT`. A future record (T-220 writes this field) that stores a repo-relative `hub_dir` would pass or fail depending on the directory `tierb verify` is run from. Resolve a relative `hub_dir` against `REPO_ROOT`, or document that the field must be absolute. |
| F-2 | NOTE | DECIDE | `docs/progress-log.md:1736`; live `tierb verify` exits 1 with `hub_dir does not point at …/tierb-hubs/…` | Extending `verify` as the card orders makes the real set red until T-220 appends a record carrying the new `hub_dir` + `hub_sha256`. This is documented (E-073 rule 4) and the card requires it, so it is not a defect of this task — but T-220 must write an **absolute** `hub_dir` (ties into F-1) and the matching hash, or `tierb verify` stays red. |
| F-3 | NOTE | FIX-DOC | `docs/bench/step2/tierb-method.md` new "per-task hub" section | The text says the check runs "the same `run/eval.py` path a measurement uses"; the no-patch round is a faithful copy of `eval.py`'s sequence rather than a literal `eval_patch` call (eval.py refuses an empty patch). The code comment says so, but one clause in the doc would read more precisely if it said the no-patch round repeats eval.py's container sequence. Purely wording. |

## Task verdict

accepted

## What I did not verify

- The executor's chat reasoning (not available, by design).
- The content of the Tier B image itself beyond the fact that the live check produced the expected 10/10, 96/96, 106/106 counts; I did not inspect `data/bench/images/` archive internals.
- `parse_summary`/parser.py edge semantics beyond the observed report (e.g. XFAIL/XPASS handling for these 106 tests) — the live check's counts are the evidence.
- The `zstd`/archive-load path in a cold-cache state; the image was already loaded when I ran A2.
- T-220's future record format (see F-1/F-2); I did not run anything that writes an admission record.
- Whether any other in-progress task's worktrees or uncommitted state would affect a later merge; I only inspected the main tree.