# Can a reasoning-budget proxy make a local coding agent finish sooner?

<!-- sources: reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, reports/step2-report.md, data/bench/analysis/s2-milestone.json, data/bench/analysis/s2-tierb.json, data/bench/analysis/s2-pilot.json, data/bench/analysis/s2-devsmoke-shares.json, docs/bench/step2/measured-conditions.md, docs/bench/step2/pilot-decision.md, docs/bench/step2/decision-point.md, docs/bench/step2/tierb.md, docs/bench/step2/tierb-method.md, docs/bench/step2/policy-check.md, docs/decisions.md, configs/bench/step2/model.toml, configs/bench/step2/arms.toml, configs/bench/step2/server/qwen4-64k.toml, configs/bench/step2/budget.toml, effortctl/policies/v2.toml, effortctl/docs/policy.md, docs/recon/step2/model.md, docs/recon/step2/head-check.md, docs/recon/step2/pin.md, docs/recon/step2/first-light.md, docs/recon/step2/speed-gate.md, docs/recon/step2/probe.md, docs/recon/step2/recon.md, docs/recon/step2/mtp-diagnosis.md, docs/bench/ATTRIBUTION.md, docs/plans/project-plan.md -->

Recorded 2026-12-20. Executor: see `docs/recon/executor-model.txt` and H3 in `docs/decisions.md` (D27). Full evidence:
`reports/step2-report.md`; rendered tables: `reports/step2/s2-milestone.md` and
`reports/step2/s2-tierb.md`; method: `docs/bench/step2/methodology.md`.

## The problem

On a small local server, a coding agent spends much of its wall time thinking: in Step 2's measured baseline runs (Tier A, arm B), reasoning took 46.5% of pooled agent time. If a serving layer can cap how
long each reply reasons without hurting task success, the same hardware should finish more
work in the same time. Step 2 tests that idea with **effortctl**, a localhost HTTP proxy
that sits between the coding agent `dsh` and `llama-server` and, in policy mode, can limit
each request's reasoning budget.

## The approach

The model under test is Qwen4-35B-A3B in its C2 quantization (IQ3_XXS main weights with
Unsloth's IQ4_NL embedding table), on mainline llama.cpp b13085 and a 16 GB RTX 5060 Ti.
The server runs one 65,536-token slot with a 10,240 MiB VRAM expert cache, f16 K/V, flash
attention on and MTP off, with D21's thinking-mode sampling as defaults. Both arms use
plain dsh `0.2.1-rc.5` and a fresh server and proxy for every run.

Arm B (baseline) runs the proxy in pass-through mode: it forwards bytes unchanged and only
logs. Arm E (effortctl) runs the same proxy in policy mode with the frozen policy v2. The
proxy's mode is the only difference between the arms. Policy v2 keeps the effort level
`high` on every turn class and sets only a per-request reasoning-budget field:
`reasoning_budget_tokens`, with 1,024 tokens for the first turn and 2,048 for success,
error, other and compaction turns. Effort switching per request was not used because the chat
template renders the effort level into the prompt, so switching inside a
conversation broke the prompt cache (turn-2 cache ratio 0.00); the budget field changed
neither the prompt nor the cache.

The main task set (Tier A) is 54 public Python tasks from SWE-rebench, labelled "pre-release
tasks, contamination not excluded". A second set (Tier B) is 15 synthetic tasks built by
injecting one bug into permissive-licence repositories at their admitted base commits,
labelled "synthetic tasks created after both models' release"; their images carry no
repository history. Tier B is reported separately and never pooled with Tier A. Each Tier A
task ran in a block of four runs (two per arm); each Tier B task ran two runs (one per arm),
as decided under E-080, at a 45-minute agent-time cap and a 200-request cap; a run that hit either limit counted as unresolved. Each task enters the comparison as
a paired difference, with a two-level bootstrap for 95% intervals. Only the agent-time ratio
and the solved-rate difference are results; everything else is exploratory.

The 45-minute cap came from a treatment-blinded pilot: the first 8 blocks pooled both arms
and chose the smallest cap whose over-cap share was at most 25%. Because the cap was chosen
from pooled data that also enter the results, the intervals do not account for that choice,
and the results are not an independent fixed-cap validation. A run stopped at the cap takes
the cap as its time, so the time result is truncated at the cap; 22 of 216 Tier A runs
(10.2%) were at the cap. The counted budget was raised from 80 to 105 GPU hours after the
pilot under E-080, because Qwen4's runs are longer than Step 1's and the pilot projected
99.87 counted hours at the 45-minute cap.

## The result

On Tier A, **effortctl did not produce a detectable change**: the R20 headline is "effortctl
changed agent time by 9.3% (95% CI -6.3% to 23.0%)", verdict **NOT DETECTABLE**. At the point estimates arm E used 9.3% less agent time and had a resolved rate 11.11 percentage points higher, but neither interval excludes no effect, so neither gain is claimed. The
agent-time ratio E/B was 0.907 (95% CI [0.770, 1.063]). The resolved rate was 45.4% for arm
B and 56.5% for arm E, a difference of 11.11 percentage points (95% CI [-1.85, 23.15]) and
a ratio of 1.245 (95% CI [0.967, 1.625]); the guard is "no detectable change in solved
rate; the design could detect a drop of 15.1 pp". The censoring check agreed: runs at the
cap were 11.1% in B and 9.3% in E, and a censoring-aware log-normal fit gave a time ratio of
0.896 (95% CI [0.747, 1.071]), with no "censoring may matter" flag.

On Tier B the same picture: "effortctl changed agent time by 2.0% (95% CI -36.3% to
32.6%)", verdict **NOT DETECTABLE**, time ratio 0.980 (95% CI [0.674, 1.363]). Both arms
resolved 100.0% of Tier B runs, so the outcome difference was 0.00 pp (95% CI [0.00, 0.00])
and the design could detect only a drop of 38.1 pp.

Why no clearer effect? In the measured runs, the policy did reduce reasoning tokens per
run in both sets (Tier A: 49,379 in E against 53,681 in B), but arm E also took more turns
(9,906 against 8,343), and time spent running tools sits outside the server. The
binary pass/fail outcome and the 45-minute cap add noise. At 54 Tier A tasks the smallest
detectable difference was 15.11 pp and a time ratio of 1.2448; the observed effects were
smaller. This is a design that can rule out a large gain, not a test that can prove a small
one.

## What didn't work

- **MTP.** On this build and model, MTP at draft depths 1, 2 and 3 failed the R33 output
  check (at depth 1 only 1 of 20 greedy outputs matched MTP off, and the divergence was
  classified as a bug), so MTP stayed off even though it was faster (108.1 tokens/s against
  87.0 at the speed gate's prompt). The first-light forecast on a scout build had read 76.1
  tokens/s; the pinned speed gate read 87.0 tokens/s.
- **Effort switching per request.** Locked by the prompt cache: changing the effort level
  mid-conversation dropped the cache read to 0.00 on turn 2, so only the per-request budget
  could be used.
- **SWE-smith as a Tier B generator.** It needed registered profiles and a network clone, so
  the job used a small standard-library AST mutator with the same kinds of bug instead.
- **Policy v1.** Its compaction class never fired because dsh sends no `purpose` field; a
  content-based classifier was added and the budgets were tightened to policy v2 from dev
  smoke data only.
- **Run-length assumptions.** Step 1's budget estimate did not carry over to Qwen4: the
  pilot projected above the pause threshold, and the counted cap was raised from 80 to 105
  GPU hours after the pilot (E-080).

## Limitations

- **Adaptive cap and truncation.** The cap was chosen from pooled data that also enter the
  results, and agent time is truncated at the cap, which pulls slow runs towards the cap.
  The censoring check is reported beside the ratio and changes no result.
- **Tier B is small and saturated.** At one run per arm, both arms resolved every Tier B
  task, so its outcome comparison carries no information; its within-task variances are
  borrowed from Tier A.
- **Contamination.** Tier A tasks predate the model's release, so absolute pass rates may
  be inflated; only the paired arm difference is claimed to be free of that effect.
- **One setup.** One model and quantization, one build, one machine, one harness and one
  policy. The results do not transfer to other hardware, agents or policies, and no
  comparison with Ornith was run (none is public).

A full cost of 82.92 counted GPU hours bought 54 Tier A blocks, 15 Tier B blocks and a
careful answer of "not detectable" — plus a working, tested reasoning-control proxy and a
small methodology that can be rerun when the model or the policy changes.