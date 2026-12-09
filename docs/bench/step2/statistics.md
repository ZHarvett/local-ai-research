# Step 2 statistics (R20, R21, R25 to R27, D32)

<!-- sources: src/smallbench/stats.py, src/smallbench/step2/stats.py, src/smallbench/step2/censoring.py, src/smallbench/step2/pilot.py, src/smallbench/step2/shares.py, src/smallbench/step2/devcheck.py, src/smallbench/step2/report.py, src/smallbench/step2/criteria.py, configs/bench/step2/limits.toml, configs/bench/step2/budget.toml, configs/bench/step2/series.toml, docs/bench/design.md, docs/recon/step1-agent-time-analysis.md -->

This document states the formulas the Step 2 tooling implements. It is a methods reference,
not a result: no campaign outcome is reported here. R20 applies Step 1's R9 (statistics), R18
(re-scoring) and R11's run protocol as written, with arms B and E in place of S and T; the
implementation reuses `src/smallbench/stats.py` with the arm names passed in, so Step 1's own
results are unchanged.

## Outcomes and per-task means (R9, R20)

For task `i` and arm `a` in {B, E}:

```text
n_ia = number of valid runs (units whose effective result is not an infrastructure error)
p_ia = mean outcome over those runs (resolved = 1, unresolved = 0)
```

A missing run is never counted as unresolved. A task enters the paired calculations only if
both arms have `n_ia >= 1`; a task with no valid run in an arm is excluded, and every table
states the resulting N. The resolved rate of an arm is

```text
R_a = mean over included tasks i of p_ia
```

## The two results (R20)

Only the time result and Δ are results; everything else is exploratory.

```text
primary:   Δ = R_E - R_B                 (percentage points)
           ratio = R_E / R_B
secondary: time ratio = exp( mean over included tasks of (m_iE - m_iB) )
           m_ia = mean of ln t over the valid runs of task i, arm a
```

The ratio and its interval are reported only if `R_B > 0` and `R_B > 0` in at least 99% of the
bootstrap resamples; otherwise the report says the ratio is not defined and gives Δ alone.

`t` is the observed agent seconds; a run stopped by the time cap takes the cap as its time,
while a run that ended early (by finishing or by the request cap) keeps its observed time.
Infrastructure-error attempts never enter the time comparison; their count and server time are
reported separately.

## The headline, the verdict and the guard (R20)

```text
x = 100 x (1 - time ratio)
interval limits mapped the same way: 100 x (1 - ratio limit)
headline = "effortctl changed agent time by x% (95% CI a% to b%)"

verdict = FASTER            if the ratio's 95% upper limit is below 1
          SLOWER            if the ratio's 95% lower limit is above 1
          NOT DETECTABLE    otherwise

guard = "solved rate fell"   if Δ's 95% upper limit is below 0
        "solved rate rose"   if Δ's 95% lower limit is above 0
        "no detectable change in solved rate; the design could detect a drop of <SDD> pp"
                             otherwise
```

A positive `x` means faster. `<SDD>` is the achieved-design smallest detectable difference on
the outcome scale (below); when the variance components are not estimable the guard says so
instead of quoting a number.

## The two-level percentile bootstrap (R9)

```text
resamples = 10000, seed = 20261116
for each resample:
  draw N included tasks with replacement
  within each sampled task, draw that arm's n_ia valid runs with replacement,
    independently per arm (one draw carries both the outcome and ln t)
  recompute Δ, the ratio and the time ratio
95% interval = the 2.5 and 97.5 percentiles of the resampled statistic
```

Tasks are the independent unit because runs within a task share the task text, the repository
state and the model's behaviour on that task. Runs are not paired across arms: the two arms
run independently and there is no shared randomness to pair.

## Variance components and the smallest detectable difference (B13)

Computed only after the campaign is COMPLETE. On the outcome scale (the same decomposition on
ln t gives the time comparison's ratios):

```text
d_i    = p_iE - p_iB
v_obs  = sample variance of d_i over included tasks
w_a    = mean, over included tasks where arm a has 2 valid runs,
         of the within-task sample variance of those runs
v_task = max(0, v_obs - mean over included tasks of (w_E / n_iE + w_B / n_iB))

SE_ach  = sqrt( sum over included tasks of (v_task + w_E / n_iE + w_B / n_iB) ) / N
SE_proj = sqrt( (v_task + (w_E + w_B) / 2) / N )      [assumes 2 valid runs per arm]

SDD = 2.80 x SE        (one two-sided 5% test at 80% power)
```

`SE_ach` uses each task's actual valid-run counts; `SE_proj` assumes the complete design. The
outcome SDD is in percentage points; the ln t SDD is a ratio `exp(2.80 x SE)`. If no included
task has 2 valid runs in an arm, `w_a` and both SEs are not estimable and the report says so.
There is no detection target.

### Tier B at one run per arm (R20's borrowing)

When the scope sets Tier B to 1 run per arm, its within-task variances `w_B` and `w_E` cannot
be estimated from its own runs, so they are taken from Tier A's decomposition and the report
labels the variance section "within-task variances borrowed from Tier A". `v_obs` still comes
from Tier B's own task means; the SEs and both SDDs use the borrowed within-task variances.

## Re-scoring (R18)

A run done with cap `c0` is re-scored for a cap `c <= c0` as:

```text
resolved iff (it was resolved) and (its agent time <= c minutes)
agent time = min(t, c)
```

The agent is never told its cap, so this is exact. All analysis applies the decided cap to
every run.

## The censoring check (R21)

R21 is a declared check, not a result. It is computed only after the series is COMPLETE.
Every time result is stated beside the pooled share of runs at the cap, because a run stopped
by the time cap has `t` equal to the cap.

### (a) Runs at the cap

```text
share_a = runs of arm a with agent time >= the decided cap / valid runs of arm a
difference = share_E - share_B
interval = R9's two-level bootstrap (tasks, then runs within each task)
```

### (b) Log-normal AFT with task fixed effects

```text
ln t_ij = mu_i + beta x_ij + e_ij,   x_ij = 1 for arm E, e_ij ~ Normal(0, sigma^2)
a run stopped by the time cap is right-censored at ln(cap)
ratio = exp(beta)
```

The fit is by maximum likelihood with the EM algorithm, because uv.lock provides numpy but no
optimiser (A53). The E step fills each censored `ln t` with its conditional mean
`m + sigma x lambda(alpha)`, where `alpha = (ln cap - m) / sigma` and
`lambda(alpha) = phi(alpha) / (1 - Phi(alpha))`, and adds the conditional variance to the
squared residual. The M step is the closed-form least squares of the filled values on task
dummies plus the arm indicator, and `sigma^2` is the mean of the filled squared residuals plus
the conditional variances. Each iteration stops when the largest change in `beta`, `sigma` and
the task means is below the fixed tolerance.

Tasks whose every run is censored carry no information about the arm effect under fixed
effects: they are left out of the fit and their number is reported. The interval comes from
2,000 resamples of R9's two-level bootstrap, refitting each. Resamples that fail to converge
are counted; if more than 5% fail, the check reports "not estimable". The report flags
"censoring may matter" when the fitted ratio lies outside the primary time ratio's 95%
interval or when (a)'s interval excludes 0. The flag changes no result.

## The pilot rule (R26) and R25's margin

The first 8 blocks of campaign s2-milestone are the pilot, at the pilot cap. The analysis is
blind to the comparison: the two arms are pooled before any statistic and no per-arm rate,
time, count or difference is computed or written. For each cap `c` in {20, 30, 45}:

```text
at-cap share  = share of valid pilot runs whose agent time is at or above c
                (a run stopped at the 45-minute pilot cap exceeds every candidate)
pooled rate   = pooled resolved rate re-scored at c, labelled "pilot, not a result"
block hours   = 4 x ( mean measured non-agent server time per attempt
                      + mean over valid pilot runs of min(agent time, c) )
projected     = counted hours so far
                + (54 - completed pilot blocks) x block hours at c
                + admitted Tier B tasks x block hours at c x (Tier B runs per arm / 2)
```

The cap is the smallest candidate whose at-cap share is at most 25%; if none meets that, the
cap is 45 and the share is reported. Tier B runs per arm is 2 when the projected total at the
chosen cap is at most 65.0 counted hours, otherwise 1.

R25's margin and the pause threshold are

```text
margin m          = 4 x (cap + O) - the projected block hours at the chosen cap
pause threshold   = 80.0 - m
```

`O` is the overhead reservation in `configs/bench/step2/limits.toml`. The pilot pauses and
escalates instead of setting the scope when any of these holds:

```text
fewer than 24 valid pilot runs
pooled pass rate at the pilot cap below 25% or above 80%
projected total at the chosen cap above the pause threshold even with Tier B at 1 run per arm
any configuration error (R27) in a pilot run
more than 10% of pilot runs ended by a reply at the response limit
more than 5% of pilot units excluded as infrastructure errors
```

Otherwise the scope is set by this rule with no decision needed. This is treatment-blinded
adaptive cap selection from pooled data that also enter the results: the intervals do not
account for choosing the cap from the same data, and the results are never an independent
fixed-cap validation.

The document's pooled diagnostic of how pilot runs ended uses these categories, in this
precedence: configuration error; transport or other infrastructure error; time cap; request
cap; a reply at the response limit ended the run; resolved; empty patch; failing patch; other.

## D32's shares of pooled agent time

Requests run one at a time, so their times add up. For every valid run, pooled over the series:

```text
reasoning        for each main request: first non-reasoning delta - first reasoning delta,
                 or last delta - first reasoning delta when there is no non-reasoning delta
output           for each main request: predicted_ms - its reasoning time
cache-miss prefill  prompt_ms of main requests whose cache_n is below the whole prompt
                 (prompt_n + cache_n) of the previous main request in the same run
other prefill    prompt_ms of the other main requests
compaction       prompt_ms + predicted_ms of compaction and other auxiliary requests
non-server       agent time - the sum of prompt_ms + predicted_ms over all requests
```

A reply with no timing deltas (a non-streamed reply) contributes zero reasoning time and its
whole `predicted_ms` to output. Each share is its pooled seconds over pooled agent time. The
verdict is KEEP when the reasoning share is at least every other share and at least 15.0% of
pooled agent time, otherwise ESCALATE.

For context only, Step 1's analysis (A55) defined server busy time as the sum of `prompt_ms`
and `predicted_ms` over all requests, and everything else as agent time minus that; its
reasoning share was a transcript-stream `dt` proxy, not a server field. Step 2's D32 definitions
above replace that proxy with the proxy log's first-delta times, so the two are not comparable
and no Step 2 figure is compared with a Step 1 figure (D21).

## The dev policy check (T-219)

A turn class is limited when the policy gives it a level below `arms.toml`'s `effort_level` or
any budget other than `none`. A limited class is judged when each arm has at least 10 main
replies in it, and reduced when arm E's mean reasoning tokens per main reply is below arm B's.
Limited classes with fewer replies are counted as insufficient and left out of `m`. The check
PASSes only if: no configuration error on a main or compaction request; every request's level
and budget match what the policy prescribes for its class; `m` is at least 1 and every judged
class is reduced; E has no more replies at the response limit than B; and solved_E is at least
solved_B - 2. The summed agent-time ratio E/B is descriptive only.

## Planned sensitivity (R20; derived, not measured)

From Step 1's variance components (Ornith's; Qwen4's will differ), with `SE_proj` and
`2.80 x SE`:

```text
Tier A: 54 tasks, 2 runs per arm -> about 12.6 pp, time ratio about 1.152
Tier B: 15 tasks, 2 runs per arm -> about 23.9 pp, time ratio about 1.308
```
<!-- derived: Step 1 v_task/w components from docs/step-1-closeout-snapshot.md §5, SE_proj(N) = sqrt((v_task + (w_S + w_T)/2)/N), SDD = 2.80 x SE, planning chat 2026-12-08 -->

These are a projection, not a measurement: the measured variance components are computed only
after the campaign is COMPLETE. There is no detection target.

## B8 to B14 (the Step 2 criteria)

- B8 Completeness: every block in the decided scope, Tier A and Tier B, has an effective
  result or an R27 exclusion for each unit, and at most 5% of units are excluded.
- B9 Validity: every Tier A task has an admission record passing R15, and every Tier B task
  one passing R31.
- B10 Context: every run record shows a per-slot context of 65,536 tokens from `/props`.
- B11 Request integrity: every main and compaction request reached llama-server with a
  template-valid effort (B: the D23 level; E: only the frozen policy's levels and budgets),
  and no such request met a configuration error.
- B12 Window: arm B's resolved rate on Tier A is between 20% and 80% inclusive; arm E is
  reported and flagged if outside.
- B13 Sensitivity: the report states the measured variance components and both SDD versions
  for Δ and the time ratio, for Tier A and Tier B.
- B14 Budget: the counted total is at most 80.0 GPU hours and every uncounted kind is within
  its D26 cap.