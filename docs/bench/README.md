# smallbench — running agent tasks against a local model

<!-- sources: pyproject.toml, configs/bench/arms.toml, configs/bench/limits.toml, configs/bench/budget.toml, configs/bench/endpoints/example.toml, docs/bench/endpoints.md, docs/bench/design.md, docs/bench/run-record.md, docs/bench/admission.md, docs/bench/runbook.md, docs/bench/methodology.md, LICENSE, LICENSE-DATA.md -->

Recorded 2026-11-30. Executor: see docs/recon/executor-model.txt (D18).

`smallbench` is the Step 1 benchmark package: it admits public Python tasks, runs a coding
agent inside a Docker task image against a model, evaluates the patch in a fresh container,
and analyses paired runs of two server configurations. It is built for the Step 1 comparison
in this repository but its task, admission and run machinery work stand-alone.

## Install

Python 3.12 or newer is managed by `uv`. From the repository root:

```bash
uv sync --frozen
```

This installs `harbor==0.26.0` and the pinned dependencies. Docker Engine with local images is
required for task runs; the model server is llama.cpp `b12208` built by
`scripts/build-llama.sh` (see the repository README).

## Quick start against an endpoint

The fastest way to run one task is against an OpenAI-compatible chat-completions endpoint.
Copy `configs/bench/endpoints/example.toml` and set the base URL, model id, the name of the
environment variable that holds the key, and the context size:

```toml
base_url = "https://api.example.com/v1"
model = "example-model"
api_key_env = "EXAMPLE_API_KEY"
context_tokens = 65536
```

Then run one admitted task:

```bash
EXAMPLE_API_KEY=... uv run python -m smallbench run unit \
  --campaign stub --task <instance-id> --arm S --index 0 \
  --endpoint configs/bench/endpoints/example.toml
```

Support is claimed for the interface `dsh` uses and the stub tests: streaming and
non-streaming chat completions, tool calls, and usage fields including
`prompt_tokens_details.cached_tokens`. Other provider dialects are not claimed. The bridge
injects the key host-side, so it never enters the container, the record or a log. See
`docs/bench/endpoints.md`.

## llama-server extras

Without an endpoint file, `smallbench` starts and stops a llama-server from an arm TOML
(`configs/bench/arms.toml` names the two arms and their server configs). In that mode it also
uses the GPU lock, the GPU ledger, the `/props` per-slot context check, the server watchdog,
telemetry and the R12 link sampler. To start a server by hand, use
`scripts/launch-server.sh configs/bench/server/stock-64k.toml` or `tuned-64k.toml`.

## Task format

An admitted task is identified by its SWE-rebench instance id and carries the pre-built public
image, the problem statement, and the FAIL_TO_PASS and PASS_TO_PASS test lists. Admission
checks the image against the task before any run (`docs/bench/admission.md`): the tests fail
before the patch and pass with the reference solution, the problem text contains no reference
solution line, dsh starts in the image, the image is at most 10 GB, and the repository is at
the base commit. Sets live in `data/bench/sets/`; run records in
`data/bench/runs/<campaign>/`; transcripts and patches stay local and are gitignored.

## Repository layout

- `src/smallbench/` — admission, image manager, runner, dsh agent, endpoint bridge, campaign,
  ledger, criteria and report.
- `tests/bench/` — unit, fixture and stub tests; CI runs `pytest -m "not gpu and not docker"`.
- `configs/bench/` — arms, limits, budget, sources, server configs and endpoint examples.
- `data/bench/` — sources, admission records, images index, sets, run records, analysis, env
  snapshots and the GPU ledger (append-only).
- `reports/bench/` and `docs/bench/` — the rendered report and the methodology, adjudication
  and runbook documentation.

## Limitations

- Measured on one machine, one model, one quantization and one llama.cpp build; see the
  benchmark report for the exact pins and the smallest detectable difference.
- The agent-time cap is enforced by `timeout`, not by a model-visible instruction; a run that
  hits it is unresolved, and re-scoring at a smaller cap is exact because the agent was never
  told the cap.
- The benchmark measures task success and agent time only. It does not measure code quality,
  cost, energy or long-horizon use.
- The endpoint mode is an integration feature, not a benchmark arm.

## Licence

The code is MIT (`LICENSE`). The data, reports and write-up are CC BY 4.0 (`LICENSE-DATA.md`).
The model and llama.cpp keep their own licences; every admitted task's licence is recorded in
`docs/bench/ATTRIBUTION.md`.