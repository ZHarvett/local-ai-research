# The dsh agent in the task container (T-108)

<!-- sources: src/smallbench/agents/dsh.py, src/smallbench/run/harbor.py, docs/recon/runner-spike.md, docs/recon/bench-commands.env, docs/recon/T-101.md, configs/harness.toml, configs/bench/arms.toml -->

Recorded 2026-11-24. Executor: see docs/recon/executor-model.txt (D18).

Both arms run plain dsh 0.2.1-rc.5 (configs/bench/arms.toml), unchanged, with no research
tool (D10). The agent is the Step 0 headless invocation (A27) with the D14 time cap:

```
timeout --signal=INT --kill-after=30 <cap_s> \
  /opt/node-runtime/bin/node /opt/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js \
  --profile headless --patch /tmp/dsh.cordis.patch.yml --json "$(cat /tmp/problem.txt)" \
  > /tmp/events.jsonl 2> /tmp/debug.log
```

run in /testbed. The prompt is the problem statement only (the source's
tests/config.json `problem_statement`; no patch, test patch or hints — R15 d). The config
is rendered on the host by the unchanged Step 0 dsh template
(smallpc.harness.render_dsh, HARNESS_RENDER_CMD) from the running server's /props and
docker-cp'd in; it carries the endpoint URL, contextWindow and maxTokens, and no sampling
keys (A27: sampling is the GGUF-embedded defaults, recorded from the request log). The
agent is never told its cap as a number it can read (R18): the timeout is the enforcement.

## How it runs (the T-106 mechanism, runner HARBOR)

- The container is a Harbor nop trial (`uv run harbor run --path <probe> --agent nop
  --env docker --n-concurrent 1 --yes`, RUNNER_CMD) of a generated probe task whose
  `[environment] docker_image` is the admitted task image, used prebuilt — never rebuilt.
  The probe's verifier is a keep-alive `sleep <cap_s + 600>` (the spike mechanism) with
  `timeout_sec` above the keep-alive and the task's own cpus/memory/storage
  (E-019 rule 6). The trial is driven externally by docker exec, exactly as the S6 re-run
  trial script did; afterwards the keep-alive sleep is SIGTERM'd (exact /proc cmdline
  match) so Harbor tears the trial down cleanly.
- The compose overlay is the spike's probe-nonet.yaml: `network_mode: none`,
  `cap_add: [NET_ADMIN]` (only to bring lo up), and the R11 environment allowlist —
  PATH (starting /opt/node-runtime/bin), HOME=/root, LANG=C.UTF-8, DSH_HOME=/opt/dsh-home,
  and the unchanged Step 0 DSH_ENV (DSH_TELEMETRY_MODE=DISABLED,
  DSH_PERMISSION_MODE=workspace-write, DSH_LOCAL_API_KEY=sk-local-dummy). No host
  environment variable reaches the container; the only extra variables are the image's
  own baked ones and docker's HOSTNAME, identical for both arms (spike S5's recorded
  reading). The endpoint URL reaches dsh through the rendered config file, not an env var.
- Mounts (R11): the Node runtime third_party/node-runtime → /opt/node-runtime and the dsh
  install third_party/node → /opt/dsh, both read-only, plus the per-attempt bridge socket
  /tmp/local-ai-research-bridge/<attempt>.sock → /bridge/<attempt>.sock. The task working
  tree is /testbed in the image's own overlay. Never the Docker socket, any home
  directory, ~/.ssh, ~/.config or other host configuration.
- The bridge (smallpc.netbridge, imported unmodified): the host listener
  serve_unix_to_tcp runs in the executor process; netbridge.py is docker-cp'd to
  /tmp/netbridge.py and run unmodified in the container
  (`run --bridge <port>:/bridge/<attempt>.sock -- sleep infinity`), bringing lo up and
  forwarding 127.0.0.1:<port> to the socket. The socket is created per attempt and
  removed afterwards. The container's only interface is loopback; every external target
  is unreachable (spike S5 proofs).
- The transcript is the --json event stream (/tmp/events.jsonl); the patch is
  `git diff HEAD` in /testbed, left in the working tree and copied out. The evaluation
  applies that patch in a fresh container (docs/bench/run-record.md). dsh's step_end
  events carry the per-step usage (inputTokens, outputTokens, totalTokens,
  cacheReadTokens); the k-th main-loop request is matched to the k-th step_end usage.

## What an image must provide (spike S4)

- glibc compatible with the official Node.js 26.13.0 linux-x64 build
  (configs/harness.toml [runtime]; the runtime archive is SHA-256-checked, D19).
- libatomic.so.1 (the SWE-rebench eval images ship it; else the spike's lib-extra copy
  with LD_LIBRARY_PATH pointing into the mounted runtime applies — R11 allows
  LD_LIBRARY_PATH only then).
- bash and git for the task scripts and the patch capture.
- a python3 for the in-container netbridge listener (the eval images: /opt/conda/bin).
- the repository at /testbed at the task's base commit (R15 g, checked at admission).

No network install happens at run time: the runtime and the dsh install are the pinned,
read-only mounts, and dsh's telemetry and auto-update paths are disabled by DSH_ENV.
