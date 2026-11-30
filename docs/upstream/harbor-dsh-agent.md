# A dsh agent for Harbor: what this project runs and what an upstream issue would say

<!-- sources: pyproject.toml, configs/bench/arms.toml, docs/bench/dsh-agent.md, docs/recon/runner-spike.md, docs/recon/bench-commands.env, src/smallbench/run/harbor.py, src/smallbench/agents/dsh.py, .venv/lib/python3.14/site-packages/harbor/agents/nop.py, data/bench/runs/milestone/plan.json -->

Recorded 2026-11-30. Executor: see docs/recon/executor-model.txt (D18).

**Nothing has been filed upstream.** This document records what the project runs, the evidence,
and an issue text ready to file if the maintainers want it.

## What the dsh agent does here

Both Step 1 arms use plain dsh `0.2.1-rc.5`, the Step 0 pinned install, as the coding agent.
Harbor `0.26.0` supplies the container: a nop trial creates the task container from the
admitted image with the spike's no-network overlay, and then this project drives dsh inside
that container by `docker exec`:

```
timeout --signal=INT --kill-after=30 <cap_s> \
  /opt/node-runtime/bin/node /opt/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js \
  --profile headless --patch /tmp/dsh.cordis.patch.yml --json "$(cat /tmp/problem.txt)" \
  > /tmp/events.jsonl 2> /tmp/debug.log
```

The prompt is the problem statement only; the config is the unchanged Step 0 dsh template,
rendered from the running server's `/props` and copied in; the transcript is dsh's `--json`
event stream; the patch is `git diff HEAD` in the image's `/testbed`. The container reaches the
model only through a per-attempt unix socket bridge, and the host injects no credentials into
the container. The full mechanics are in `docs/bench/dsh-agent.md`; the spike that proved them
is `docs/recon/runner-spike.md` (S3, S5, S6 and the S6 re-run).

## How that differs from Harbor's installed agents

Harbor `0.26.0` ships many installed agents in `harbor/agents/installed/` — among them
`claude_code.py`, `codex.py`, `opencode.py`, `gemini_cli.py`, `qwen_code.py`,
`mini_swe_agent.py` and `swe_agent.py` — but no dsh module. The relevant differences:

- **Who launches the agent.** Harbor launches an installed agent from its registry and owns
  its command, environment and trajectory. Here Harbor launches only the nop container; dsh
  is started externally, under a `timeout` that enforces the benchmark's agent-time cap.
- **Model and auth resolution.** Harbor's installed agents reuse Harbor's built-in model
  parsing and auth resolution (the contribution guide requires this of new integrations). This
  project instead renders the Step 0 dsh config from the local server's `/props` and gives the
  container only a dummy key; the real key, where one exists, never enters the container.
- **Trajectory and patch.** Harbor's agents return a trajectory to Harbor. Here the transcript
  is dsh's own event stream, and the patch is captured with `git diff` and evaluated by this
  project in a fresh container. Harbor is the container provider, not the evaluation harness.
- **Behaviour under the cap.** dsh is never told its cap; the external timeout enforces it,
  which is what makes R18 re-scoring exact.

## Evidence

- `pyproject.toml` pins `harbor==0.26.0`; `harbor/agents/installed/` (package listing) has no
  `dsh` module, while `harbor/agents/nop.py` is the trial agent this project uses.
- `docs/recon/runner-spike.md` records S3 (Harbor downloads and runs the task image), S5
  (endpoint-only reachability from a `--network none` container with the bridge) and the S6
  re-run (the full trial mechanism), and records the runner decision "HARBOR".
- `docs/bench/dsh-agent.md` records the exact dsh command, mounts, environment allowlist and
  bridge mechanism used for all 204 measured records.
- `configs/bench/arms.toml` and `data/bench/runs/milestone/plan.json` show both arms and all
  measured tasks used that harness unchanged.

## Upstream contribution guidelines

Read on 2026-11-30 from
`https://github.com/harbor-framework/harbor/blob/main/CONTRIBUTING.md` (raw file
`https://raw.githubusercontent.com/harbor-framework/harbor/main/CONTRIBUTING.md`, HTTP 200).
The points that shape the issue text:

- Issues are for bug reports and feature requests; the first and last draft should be written
  by a human, with AI assistance in between, and the agent's involvement disclosed.
- Agent integrations are welcome, but at least one **user must have asked for the
  integration**, with evidence (for example a user comment).
- Agent integrations should reuse Harbor's built-in model parsing and auth resolution wherever
  supported before adding harness-specific parsing or credential and endpoint routing.
- Nothing has been filed; this repository makes no upstream request in Step 1.

## Ready-to-file issue text

> **Title:** Add a dsh (`@deepseek-ai/dsh`) installed agent
>
> **Problem.** Harbor 0.26.0 has installed agents for many CLIs but none for
> `@deepseek-ai/dsh`, so a dsh user has to use `--agent nop` and drive dsh inside the
> container themselves. That loses Harbor's trajectory handling and requires a bespoke
> bridge, mount and timeout setup.
>
> **Evidence of demand.** I maintain a public benchmark for a local llama.cpp server and run
> dsh `0.2.1-rc.5` on 43 SWE-rebench tasks through a Harbor nop trial; the setup and the
> spike evidence are in `docs/bench/dsh-agent.md` and `docs/recon/runner-spike.md` of
> `github.com/ZHarvett/local-ai-research`. I would use an official dsh agent for this
> benchmark and would be glad to test it.
>
> **What a dsh agent would do.** Launch dsh headless
> (`node .../dsh/lib/bin.js --profile headless --patch <config> --json <prompt>`), reuse
> Harbor's model parsing and auth resolution where the config allows it, and return the
> `--json` event stream as the trajectory. dsh's cap in this benchmark is enforced externally
> with `timeout`, because the benchmark never tells the agent its cap; an agent option that
> runs dsh under an external timeout would be enough.
>
> **Notes.** This is a feature request, not a bug; I have not proposed an implementation and
> have not opened a PR. Agents were used to prepare this draft, and I have reviewed and
> written its first and last draft.