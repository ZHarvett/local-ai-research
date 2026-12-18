# E-083 decode audit — T-255 S1

Date: 2026-12-18. Scope: every subprocess call using `text=True`, `universal_newlines=True` or
`encoding=` and every `.decode(` call in `src/smallbench/admit`, `src/smallbench/run`,
`src/smallbench/step2` and `src/smallbench/tierb`, at the files as committed in `4b9685e`
(identical to the pre-change tree). The scan was done by AST (plus a grep for `.decode(`).
No subprocess call in these four packages used `universal_newlines` or `encoding=`; all text
mode hits used `text=True`. Every hit reached by the series run path was changed to
`text=True, errors="replace"` (same decoding form in every file). For valid UTF-8 this is
identical to strict decoding; the tests in `tests/bench/test_step2_decode.py` prove both
invalid-byte tolerance and valid-UTF-8 identity.

The five files widened by E-084 (`step2/server.py`, `step2/watchdog.py`, `step2/sessions.py`,
`step2/preflight.py`, `run/unit.py`) were changed only at the calls E-084 rule 1 names, and
each is marked "fixed under E-084" below. No other line in those five files changed.

## Series run path: fixed

Line numbers are the call-site start line in the fixed tree; where the line differs from
E-084's reference (the old `text=True` line), it is noted.

| file:line | call / function | series run path | status |
|---|---|---|---|
| `src/smallbench/admit/checks.py:66` | `ContainerRunner.start` (`docker run`) | yes: `eval_patch` start of the evaluation container | fixed |
| `src/smallbench/admit/checks.py:72` | `ContainerRunner.exec` (`docker exec`) | yes: `eval_patch` applies the patch and runs `eval-test.sh`; the E-083 crash site | fixed |
| `src/smallbench/run/harbor.py:36` | `_docker` (`docker ...`) | yes: agent container trial lifecycle | fixed |
| `src/smallbench/run/harbor.py:174` | `HarborTrial._wait_container` (`docker ps`) | yes: agent container startup | fixed |
| `src/smallbench/run/harbor.py:191` | `HarborTrial._setup_bridge` (`docker exec ... command -v python3`) | yes: agent bridge setup | fixed |
| `src/smallbench/run/harbor.py:198` | `HarborTrial._setup_bridge` (`docker exec -d ... netbridge.py`) | yes: agent bridge setup | fixed |
| `src/smallbench/run/harbor.py:226` | `HarborTrial._setup_bridge` (health check) | yes: agent bridge health | fixed |
| `src/smallbench/run/harbor.py:257` | `HarborTrial.run_dsh` (`docker exec ... bash -c dsh`) | yes: the agent run | fixed |
| `src/smallbench/run/harbor.py:283` | `HarborTrial._copy_session_logs` (`docker cp`) | yes: copies dsh session logs for every attempt | fixed |
| `src/smallbench/run/harbor.py:298` | `HarborTrial._read_out` (`docker exec ... cat`) | yes: reads `/tmp/events.jsonl` and `/tmp/debug.log` | fixed |
| `src/smallbench/run/harbor.py:321` | `HarborTrial.finish` (`docker exec ... command -v python3`) | yes: teardown of every agent attempt | fixed |
| `src/smallbench/run/unit.py:145` | `gpu_mem_total_mib` (`nvidia-smi`) | yes: `step2/run.Deps.mem_total` default | fixed under E-084 (E-084 unit.py:148) |
| `src/smallbench/run/unit.py:155` | `git_commit` (`git rev-parse HEAD`) | yes: `step2/run.Deps.commit` default | fixed under E-084 (E-084 unit.py:154) |
| `src/smallbench/run/unit.py:306` | `_nvidia_link_query` (`nvidia-smi`) | yes: `step2/run.Deps.link_query` default and the per-attempt sampler | fixed under E-084 (E-084 unit.py:310) |
| `src/smallbench/step2/preflight.py:46` | `tierb_container_running` (`docker ps`) | yes: every `preflight()` / `wait_for_tierb()` on the run path | fixed under E-084 (E-084 preflight.py:49) |
| `src/smallbench/step2/run.py:129` | `compress_log` (`zstd`) | yes: `step2/run.Deps.compress` default on the attempt path | fixed |
| `src/smallbench/step2/series.py:81` | `main_checkout` (`git rev-parse --git-common-dir`) | yes: series commands and session start | fixed |
| `src/smallbench/step2/series.py:323` | `_client_closed_ids` (`zstd -dc`, `Popen`) | yes: series record classification | fixed |
| `src/smallbench/step2/series.py:592` | `_git` (`git ...`) | yes: R24 and series state checks | fixed |
| `src/smallbench/step2/series.py:811` | `_run_text` (`nvidia-smi`, `nvcc`, `docker`, `ldd`) | yes: R23 identity collection at session start and block boundaries | fixed |
| `src/smallbench/step2/series.py:1170` | `_real_process_problems` (`pgrep`) | yes: pre-flight process check | fixed |
| `src/smallbench/step2/series.py:2030` | `_running_processes` (`pgrep`) | yes: reset-stale / running process check | fixed |
| `src/smallbench/step2/series.py:2034` | `_running_processes` (`docker ps`) | yes: reset-stale / running process check | fixed |
| `src/smallbench/step2/server.py:96` | `Step2Server.launch` (`launch-server-step2.sh`) | yes: every attempt's server launch | fixed under E-084 (E-084 server.py:107) |
| `src/smallbench/step2/server.py:143` | `Step2Server.stop` (`stop-server.sh`) | yes: every attempt's server stop | fixed under E-084 (E-084 server.py:145) |
| `src/smallbench/step2/sessions.py:229` | `link_query` (`nvidia-smi`) | yes: `series._start_link_sampler` | fixed under E-084 (E-084 sessions.py:229) |
| `src/smallbench/step2/sessions.py:351` | `_sunshine_running` (`pgrep`) | yes: `series.Deps.sunshine` default `sunshine_facts` | fixed under E-084 (E-084 sessions.py:351) |
| `src/smallbench/step2/sessions.py:381` | `_sunshine_on_gpu` (`nvidia-smi pmon`) | yes: `series.Deps.sunshine` default `sunshine_facts` | fixed under E-084 (E-084 sessions.py:380) |
| `src/smallbench/step2/watchdog.py:118` | `AttemptProbe._proxy_pids` (`pgrep`) | yes: the watchdog around every attempt | fixed under E-084 (E-084 watchdog.py:118) |
| `src/smallbench/step2/watchdog.py:231` | `abort_proxy` (`pgrep`) | yes: the watchdog's abort action | fixed under E-084 (E-084 watchdog.py:229) |

## Off the series run path: listed, unchanged

| file:line | call / function | series run path | status |
|---|---|---|---|
| `src/smallbench/admit/checks.py:104` | `ensure_hub` (`uv run harbor download`, `text=True`) | no: called from `admit/job.py` and `run/unit.py`'s own `run_unit`, not Step 2 | listed, unchanged |
| `src/smallbench/run/env.py:40` | `_run` (`text=True`) | no: Step 0/1 environment collector | listed, unchanged |
| `src/smallbench/run/unit.py:76` | `unit.Server.launch` (`text=True`) | no: `unit.Server` is not used by Step 2 (`Step2Server` is) | listed, unchanged |
| `src/smallbench/run/unit.py:110` | `unit.Server.stop` (`text=True`) | no: `unit.Server` is not used by Step 2 | listed, unchanged |
| `src/smallbench/step2/classify.py:33` | `load_entries`: `proc.stdout.decode("utf-8")` | no: offline reclassification tool, not the series run path | listed, unchanged (`:32` already uses `errors='replace'`) |
| `src/smallbench/step2/probe/base.py:403` | `VramSampler._used_total` (`text=True`) | no: probe tools | listed, unchanged |
| `src/smallbench/tierb/job.py:83` | `main_checkout` (`text=True`) | no: Tier B candidate-generation job | listed, unchanged |
| `src/smallbench/tierb/checks.py:192` | `check_copies`: base64 `.decode()` | no: decodes base64 payload, not subprocess/UTF-8 output | listed, unchanged |
| `src/smallbench/tierb/scan_blocks.py:30` | `tracked_files`: `.decode("utf-8", "replace")` | no: already tolerant | listed, unchanged |
| `src/smallbench/tierb/scan_blocks.py:58` | `scan_blocks`: `.decode("utf-8", "ignore")` | no: already tolerant | listed, unchanged |

Also found by the `.decode(` grep: `src/smallbench/run/harbor.py:219` contains
`".read().decode())"` inside the Python source string passed to the container; it is not a
host decode of subprocess output and is unchanged.

## Static check (E-084 rule 3)

`tests/bench/test_step2_decode.py::test_run_path_subprocess_calls_decode_tolerantly` reads the
run-path files above by AST and fails if any subprocess call there uses text mode
(`text=True`, `universal_newlines=True` or `encoding=`) without `errors="replace"`. The only
exemptions are the off-path calls listed above in the two mixed files: `ensure_hub` in
`admit/checks.py` and the `Server` class in `run/unit.py`.

## Tests reading the live budget (E-085)

Other tests that take `configs/bench/step2/budget.toml` from the live repo (listed only,
queued for after the release):

- `tests/bench/test_step2_unexpected_error.py::test_unexpected_evaluation_error_escalates_and_leaves_attempt` — `make_repo` copies the live `configs/bench/step2/budget.toml` (line 160) and `series.run_session` loads it.
- `tests/bench/test_step2_r24_segments.py::test_status_lists_the_number_of_segments` — the `repo` fixture copies the whole live `configs/bench/step2` directory (line 59), and `series.status_line` loads the copied `budget.toml`.
- `tests/bench/test_step2_devcheck_scope.py` (all tests using `_root`) — `_root` copies the whole live `configs/bench/step2` directory (line 49), including `budget.toml`; the DEVCHECK does not read its values.
- `tests/bench/test_step2_report.py` DEVCHECK tests using `_dev_root` — `_dev_root` copies the whole live `configs/bench/step2` directory (line 674), including `budget.toml`; those tests do not read its values.
