# Release notes — v0.3.0 (Step 2: reasoning control with effortctl)

<!-- sources: CHANGELOG.md, reports/step2-report.md, docs/step-2-completion-report.md, data/bench/release/transcripts-v0.3.0.sha256, effortctl/README.md -->

Step 2 adds **effortctl**, a localhost reasoning-control proxy for `llama-server`, and a
measured comparison on Qwen4-35B-A3B. Two arms — B (proxy in pass-through mode) and E
(proxy in policy mode with the frozen policy v2) — ran 54 Tier A public tasks ("pre-release
tasks, contamination not excluded") and 15 synthetic Tier B tasks ("synthetic tasks created
after both models' release"), both with plain dsh `0.2.1-rc.5`, on the pinned llama.cpp
b13085 and the C2 quant, under a 45-minute agent-time cap. Tier B is reported separately
and never pooled with Tier A. Every number here is copied from a named repo file (the
`sources:` comment above) or marked derived; `tools/check_doc_numbers.py` verifies this.

## Headline (R20)

The proxy's mode is the only difference between the arms. Only the agent-time ratio and Δ
are results; every other table is exploratory.

| result | Tier A (primary) | Tier B (secondary, never pooled) |
|---|---|---|
| headline (R20) | effortctl changed agent time by 9.3% (95% CI -6.3% to 23.0%) | effortctl changed agent time by 2.0% (95% CI -36.3% to 32.6%) |
| verdict | NOT DETECTABLE | NOT DETECTABLE |
| time ratio E/B | 0.907 [0.770, 1.063] | 0.980 [0.674, 1.363] |
| Δ = R_E − R_B | 11.11 pp [-1.85, 23.15] | 0.00 pp [0.00, 0.00] |
| ratio R_E / R_B | 1.245 [0.967, 1.625] | 1.000 [1.000, 1.000] |
| guard statement | no detectable change in solved rate; the design could detect a drop of 15.1 pp | no detectable change in solved rate; the design could detect a drop of 38.1 pp |
| resolved rate, arm B / arm E | 0.454 / 0.565 | 100.0% / 100.0% (arm E flagged outside the 20–80% window) |

**Adaptive-cap caveat (R26).** The cap was chosen by treatment-blinded adaptive selection
from pooled pilot data that also enter the results, so the intervals do not account for
that choice and these results are not an independent fixed-cap validation. Agent time is
truncated at the cap: 22 of 216 valid Tier A runs (10.2%) are at the cap; the declared
censoring check is reported beside the ratio in `reports/step2-report.md`.

## Completeness and budget

Campaign `s2-measured` ended COMPLETE with 69/69 blocks, 248 attempt records, 0 excluded
units, 5 segments, 82.92 counted GPU hours and 24.91 uncounted GPU hours (B8, B14). The
counted budget was raised from 80 to 105 GPU hours after the pilot under E-080. B8–B15
pass; B16 is this release.

## Setup

- **Model.** Qwen4-35B-A3B, C2: ISTA-DASLab IQ3_XXS main file plus Unsloth's IQ4_NL
  embedding table (pinned in `configs/bench/step2/model.toml`), served by pinned llama.cpp
  b13085 with the official built-in MTP head and MTP off.
- **Arms.** Both use one 65,536-token slot (`configs/bench/step2/server/qwen4-64k.toml`),
  plain dsh `0.2.1-rc.5`, effort level `high`, and a fresh effortctl proxy per run. Arm B
  runs the proxy in pass-through mode; arm E runs policy v2 (level `high` everywhere;
  budgets 1024/2048, repeat none; effort switching cache-unsafe, so budget-only).
- **Method.** One block of four runs per Tier A task (two per arm), one block of two runs
  per Tier B task (one per arm), 45-minute agent-time cap, R9 percentile bootstrap. Full
  method: `docs/bench/step2/methodology.md`.

## Release contents

- **`effortctl/`** (`src/effortctl/`): the workspace-member proxy with pass-through and
  policy modes, full JSONL request/response logging, the D31 turn classifier, the frozen
  policy v2 (`policies/v2.toml`), its design and policy docs, and a rename script for the
  release split. Its own public repository is github.com/ZHarvett/effortctl (MIT licence,
  version 0.1.0).
- **Tooling**: the `smallbench step2` command group (run unit, series runner with
  continuity, health and watchdog, probes, Tier B generation and hub checks,
  pilot/criteria/report rendering, the B11 proxy-log check).
- **Data and reports**: the append-only Step 2 GPU ledger and 248 attempt records
  (`data/bench/`), the rendered reports `reports/step2/s2-milestone.md` and
  `reports/step2/s2-tierb.md`, the umbrella report `reports/step2-report.md`, the write-up
  `reports/step2-writeup.md`, and `docs/bench/step2/`.
- **Addendum**: `reports/bench-addendum-months.md` — Step 1's pass-rate-by-creation-month
  table, published with v0.3.0.
- **Transcripts**: scrubbed transcripts as `transcripts-v0.3.0.tar.zst` attached to this
  release (SHA-256 in `data/bench/release/transcripts-v0.3.0.sha256`).
- **Licences**: effortctl is MIT; data and write-ups are CC BY 4.0; Tier B repositories and
  licences are listed in `docs/bench/ATTRIBUTION.md`.

## Known caveats

- Tier A tasks predate the model's release (label above); only the paired difference
  between the arms is claimed to be free of contamination effects.
- Tier B resolved 100.0% in both arms (saturated); arm E's rate is flagged outside the
  declared 20–80% window.
- The cap was chosen from data that also enter the results (see the caveat above).
- effortctl is installed from source in this repository; the umbrella keeps `effortctl/`
  under its working name, which is also the released name.

## Where to look

- `reports/step2-report.md` — full results, B8–B16 evidence and deviations.
- `reports/step2-writeup.md` — public narrative.
- `docs/bench/step2/methodology.md` — declared method and caveats.
- `effortctl/README.md` — the tool in this repository; its own repository is
  github.com/ZHarvett/effortctl.
- `CHANGELOG.md` — release contents and history.