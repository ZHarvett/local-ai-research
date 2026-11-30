# Release notes — v0.2.0 (Step 1: the benchmark)

<!-- sources: CHANGELOG.md, reports/bench-report.md, docs/step-1-completion-report.md, docs/recon/bench-commands.env, data/bench/release/transcripts-v0.2.0.sha256 -->

Step 1 adds a measured stock-vs-tuned comparison on real coding tasks, on the same machine and
model as v0.1.0. Two arms — stock and tuned at 64K, both with plain dsh `0.2.1-rc.5` — ran 43
public SWE-rebench Python tasks, two runs per arm per task, under a 20-minute agent-time cap,
with every patch evaluated in a fresh container. Every number here is copied from a named repo
file (the `sources:` comment above) or marked derived; `tools/check_doc_numbers.py` verifies
this. The benchmark is an interval-based comparison, not a speed or quality claim.

**Task label (D11): every task below is a "pre-release task, contamination not excluded".**

## Headline (R10: Δ primary, agent-time ratio secondary)

| quantity | value | 95% CI | N |
|---|---|---|---|
| Δ = R_T − R_S | 5.81 pp | [−5.81, 18.60] | 43 tasks |
| ratio R_T / R_S | 1.167 | [0.852, 1.684] | 43 tasks |
| agent-time ratio | 0.974 | [0.863, 1.097] | 43 tasks |

The tuned arm resolved 40.7% of its runs and the stock arm 34.9% (R_S 0.349, R_T 0.407); the
interval on the difference includes zero, and so does the interval on the ratio. The tuned arm
took about 2.6% less agent time on average, also with an interval that includes 1.0. At N = 43
the smallest detectable difference is 14.14 pp on the resolved rate and 1.1716 on the time
ratio, so the observed effects are below what this design can resolve. 55 of 172 effective runs
sit at the 20-minute cap, which pulls the time ratio towards no difference.

**Cap-selection caveat.** The cap was chosen by treatment-blinded adaptive selection from pooled
pilot data that also enter these results (D13, E-027). The ordinary intervals therefore do not
account for the uncertainty of choosing the cap from the same data; these are not an independent
fixed-cap validation.

## Budget and completeness

43 tasks, 172 effective units, 204 run records, 32 infrastructure-error attempts each re-run
once and 0 units excluded (B1); 47.81 GPU hours in the Step 1 ledger, inside the 60.0-hour hard
cap (B6). B1–B6 pass; B7 is this release.

## Setup

- **Model.** Ornith-1.5-35B-A3B, Q4_K_M GGUF, SHA-256
  `42739874cc2ccfdb8523b23fbe52e29b2a7555c8176737ca9ca0b5d59859d41f` (`configs/model.toml`),
  served by mainline llama.cpp `b12208`.
- **Arms.** S = `configs/bench/server/stock-64k.toml` (4 slots, 65,536 tokens per slot); T =
  `configs/bench/server/tuned-64k.toml` (1 slot, 65,536 tokens per slot, expert cache, FP16 KV,
  MTP draft length 1). Both ran at 65,536 tokens of context; every run record's `/props`
  reports 65,536 per slot (B3).
- **Harness and runner.** dsh `0.2.1-rc.5`, plain, no research tool; Harbor `0.26.0` runs each
  task image with a fresh evaluation container. A fresh llama-server starts before every run.
- **Source.** The 215-id 2026 subset of the SWE-rebench leaderboard (E-018), because D11's
  fresh-task rule found no Python task created on or after 2026-08-20 with a pre-built image.
- **Method.** One block of four runs per task (two per arm), R17 re-run once, R18 re-scoring at
  the decided cap, R9 percentile bootstrap (10,000 resamples, seed 20261116). Full method:
  `docs/bench/methodology.md`.

## Release contents

- **`smallbench`** (`src/smallbench/`): Tier A sourcing and R15 admission, the image manager and
  HDD archive, the Harbor runner with the dsh agent and per-attempt endpoint bridge, D20
  OpenAI-compatible endpoint support, campaign nights and the GPU ledger, B1–B6 criteria, the R9
  statistics and report renderer.
- **Data**: admission records, image index, dev/milestone/reserved set manifests, 204 run
  records, six night snapshots and the append-only GPU ledger (`data/bench/`).
- **Reports and docs**: `reports/bench-report.md`, the rendered `reports/bench/milestone.md`,
  the write-up `reports/bench-writeup.md`, `docs/bench/methodology.md`, `docs/bench/README.md`,
  the runbook, per-task attribution in `docs/bench/ATTRIBUTION.md`, and the ready-to-file
  Harbor dsh-agent issue text in `docs/upstream/harbor-dsh-agent.md`.
- **Transcripts**: scrubbed task transcripts of tasks whose licences permit redistribution, as
  `transcripts-v0.2.0.tar.zst` attached to this release (SHA-256
  `a8b324ce8e807a1d9a12ff22c4d8b2cd4da82e385e652658fc7e73b008854bfc`).

## Known caveats

- Every task predates Ornith's release (D11 label above): contamination is not excluded, and only
  the paired difference between the arms is claimed to be free of contamination effects.
- The cap was chosen from data that also enter the results (see the caveat above).
- The 16,384-token per-response limit ended some pilot runs, identically in both arms (E-027);
  it was not investigated here.
- 43 of the 54 admitted milestone tasks were run; the reserved pool is held back by rule, not
  kept secret, and is not a held-out evaluation.
- Step 0's tuning claims do not transfer: in real agent turns, generation took most of the server
  time, so Step 0's synthetic turn under-weighted generation.

## Where to look

- `README.md` — quick start and rerun guide.
- `reports/bench-report.md` — full results, B1–B7 evidence, variance components and deviations.
- `reports/bench-writeup.md` — public narrative.
- `docs/bench/methodology.md` — declared method, rules R8–R19 and the cap-selection caveat.
- `CHANGELOG.md` — release contents and history.