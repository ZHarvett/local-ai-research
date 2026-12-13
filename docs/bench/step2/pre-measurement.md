# Step 2 pre-measurement checks

Date: 2026-12-13. Executor: see `docs/recon/executor-model.txt` (D27).

<!-- sources: data/bench/cache/tierb-job/status.txt, data/bench/sets/tierb.json, data/bench/admission/tierb-records.jsonl, data/bench/runs/s2-milestone/plan.json, data/bench/runs/s2-tierb/plan.json, data/bench/env/step2-baseline.json, data/bench/images/index.json, docs/bench/step2/runbook.md, data/logs/jobs/t220-ci-s6-20261213T013023Z/status.json, data/logs/jobs/t220-ci-s6-20261213T013023Z/job.log -->

## Tier B result

The generation job stopped COMPLETE:

```
TIERB COMPLETE processed=81 validated=20 rejected=61 reason=target
```

Of the 20 validated candidates, 17 were processed in the seed-20261208 order: 15 were
admitted and 2 were rejected at the hub check; admission stopped at 15 as D25 requires.
`data/bench/sets/tierb.json` holds the 15 admitted tasks (11 MIT, 2 Apache-2.0, 2
BSD-3-Clause) and names `data/bench/admission/tierb-records.jsonl` as its records file.
`uv run python -m smallbench tierb verify` printed `TIERB SETS OK`.

## Campaign plans

`data/bench/runs/s2-milestone/plan.json` has 54 blocks in `data/bench/sets/milestone.json`'s
order; the first 8 are the pilot at a 45-minute cap and the other blocks take their cap from
the scope decision. 23 blocks run the R27 arm order B,E,E,B and 31 run E,B,B,E, each with 2
runs per arm.

`data/bench/runs/s2-tierb/plan.json` has 15 blocks, one per admitted Tier B task in
`data/bench/sets/tierb.json`'s order; 6 blocks run B,E,E,B and 9 run E,B,B,E, each with 2 runs
per arm (the final runs per arm is set with the scope).

## Identity baseline

The committed baseline (`550f12c`, `data/bench/env/step2-baseline.json`) is unchanged. Under
E-076 rule 3, `collect_identity(<repo root>, full=True)` was run once and every R23 value was
compared with that commit: all 13 `SCALAR_IDENTITY` values, both model files' SHA-256, size,
mtime and inode, and both recorded paths are equal (`identity_diffs(full=True)` returned `[]`).
Only `captured_utc` is new; it is a timestamp, not an identity value. No value changed, so no
regeneration was needed, the earlier version stays as committed, and no measured session has
used it.

```
{
 "captured_utc": "2026-12-13T00:39:31+00:00",
 "kernel": "7.3.8-1-cachyos",
 "nvidia_driver": "620.85.02",
 "driver_cuda_version": "13.5",
 "nvcc_version": "13.5",
 "docker_version": "29.10.1",
 "libcudart_sha256": "778df7779c28e74c9b03d2a7bf97badbd520fed5ac4b6a292a0dda1afb6ec749",
 "libcudart_path": "/opt/cuda/targets/x86_64-linux/lib/libcudart.so.13.5.76",
 "llama_server_sha256": "7cae865639971930f7e8e70de4a383deefa3be4788c5bfeac1edf58bafbb2bd6",
 "llama_server_path": "/mnt/data/local-ai-research/third_party/llama.cpp-b13085/build/bin/llama-server",
 "model_files": [
  {
   "path": "models/qwen4/quant-study/C2/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf",
   "sha256": "6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033",
   "bytes": 15537914144,
   "mtime_ns": 1796927771828254850,
   "inode": 7895103
  },
  {
   "path": "models/qwen4/252c8a4e6592fd0e6e9a603f0230eb55eddcbe5c/UD-Q4_K_XL/Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf",
   "sha256": "419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4",
   "bytes": 11520258240,
   "mtime_ns": 1796764408577514209,
   "inode": 6778986
  }
 ],
 "dsh_lockfile_sha256": "d21af6e8f2daea1e6903e42b81268f4fde9385fbade49e78eec7d190e79ccb77",
 "dsh_tree_sha256": "8d86a5eeb4319ca8f22642d3cc908a1581329c58e7b600aeb8ab35add5f21a7c",
 "node_runtime_sha256": "0adde40d1b7dfa57c8bc83cbc319758c3ec6ebba21363bb2fa752ea6b267ad1b",
 "effortctl_sha256": "11f5c06bf4995e9e1ee7831d79d93f9cac1000548d98d6099590e971305dcb11e28cd5c3bdb36bfd01b9e8e2fe9045f3227364cc5b17aa420d02f447a9b3596c",
 "bench_commands_sha256": "5aca36c1d164a943601c55302fc6114d92d070a0f28c2c19a94fb3afa1b336bb",
 "configs_step2_sha256": "4fda2398e0dfe689f0feeb2fded989f4b109ef146121cb760b11af8e071e9dd1"
}
```

## Image check

Every image in both plans has an archive entry with its recorded size: 54/54 milestone and
15/15 Tier B. `/mnt/hdd` is mounted, and the image manager verifies each archive's SHA-256 on
load. Free space met the E-022 minimums at S5 (25,438,064,640 bytes on `/` and 67,379,707,904
bytes on `/mnt/data`).

## CI

The exact acceptance command was run with no git identity:

```
env -u EMAIL -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 bash -c 'source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"'
```

It ended `exit_code 0` (job `t220-ci-s6-20261213T013023Z`, 01:30:23Z to 01:36:23Z):

```
1817 passed, 5 deselected in 357.05s (0:05:57)
45 passed, 1 deselected in 0.74s
```

`uv sync --frozen`, ruff check, ruff format, pytest, the effortctl suite and shellcheck all
passed.

## Zack's commands for the measured series

From `docs/bench/step2/runbook.md`, run from the main checkout `/mnt/data/local-ai-research`:

```
bash scripts/step2-campaign.sh start s2-measured
bash scripts/step2-campaign.sh status s2-measured
bash scripts/step2-campaign.sh health
bash scripts/step2-campaign.sh stop s2-measured
bash scripts/step2-campaign.sh stop-soon s2-measured
bash scripts/step2-campaign.sh stop s2-measured --wait
bash scripts/step2-campaign.sh reset-stale s2-measured
```