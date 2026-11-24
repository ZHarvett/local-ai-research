# Step 1 statistics (R9, R18, D13)

<!-- sources: src/smallbench/stats.py, src/smallbench/pilot.py, src/smallbench/report.py, docs/bench/design.md, configs/bench/budget.toml, configs/bench/limits.toml -->

This document states the formulas the benchmark tooling implements, why the resampling is
built the way it is, and the re-scoring rule. It is a methods reference, not a result: no
campaign outcome is reported here. The implementation lives in `src/smallbench/stats.py`
(R9, R18), `src/smallbench/pilot.py` (D13) and `src/smallbench/report.py` (the report).

## Outcomes and per-task means (R9)

For task `i` and arm `a` (S = stock, T = tuned):

```text
n_ia = number of valid runs (units whose effective result is not an infrastructure error)
p_ia = mean outcome over those runs (resolved = 1, unresolved = 0)
```

A missing run is never counted as unresolved. A task enters the paired calculations only if
both arms have `n_ia >= 1`; a task with no valid run in an arm is excluded, and every table
states the resulting N. The resolved rate of an arm is the mean of `p_ia` over included tasks:

```text
R_a = mean over included tasks i of p_ia
```

## The two results (R10)

Only these two comparisons are called results; everything else is exploratory.

```text
primary:   delta = R_T - R_S            (percentage points)
           ratio = R_T / R_S
secondary: time ratio = exp( mean over included tasks of (m_iT - m_iS) )
           m_ia = mean of ln t over the valid runs of task i, arm a
```

The ratio and its interval are reported only if `R_S > 0` and `R_S > 0` in at least 99% of the
bootstrap resamples; otherwise the report says the ratio is not defined and gives delta alone.

For the time comparison, `t` is the observed agent seconds; a run stopped by the time cap takes
the cap as its time, while a run that ended early (by finishing or by the request cap) keeps its
observed time. Infrastructure-error attempts never enter the time comparison; their count and
server time are reported separately.

## Why tasks are the resampling unit

Runs within one task share the same task text, the same repository state and the same model
behaviour on that task, so they are correlated. The independent experimental unit is the task,
not the run. Resampling runs directly would treat correlated runs as independent and understate
the variance. The bootstrap therefore resamples tasks with replacement, then resamples runs
within each sampled task.

## Why runs are not paired across arms

The two arms run independently on a task: there is no natural one-to-one pairing between an S
run and a T run (the runs are not matched by seed, order or any shared randomness). Pairing
would invent a dependence the design does not have. Within each sampled task the bootstrap
resamples each arm's valid runs with replacement, independently per arm; a single valid run is
resampled as itself.

## The two-level percentile bootstrap (R9)

```text
resamples = 10000, seed = 20261116
for each resample:
  draw N included tasks with replacement
  within each sampled task, draw that arm's n_ia valid runs with replacement,
    independently per arm (one draw carries both the outcome and ln t)
  recompute delta, the ratio and the time ratio
95% interval = the 2.5 and 97.5 percentiles of the resampled statistic
```

## Variance components and the smallest detectable difference (R9, B5)

Computed only after the campaign is COMPLETE. On the outcome scale (the same decomposition on
ln t gives the time comparison's ratios):

```text
d_i    = p_iT - p_iS
v_obs  = sample variance of d_i over included tasks
w_a    = mean, over included tasks where arm a has 2 valid runs,
         of the within-task sample variance of those runs
v_task = max(0, v_obs - mean over included tasks of (w_T / n_iT + w_S / n_iS))

SE_ach  = sqrt( sum over included tasks of (v_task + w_T / n_iT + w_S / n_iS) ) / N
SE_proj = sqrt( (v_task + (w_T + w_S) / 2) / N )      [assumes 2 valid runs per arm]

SDD = 2.80 x SE        (one two-sided 5% test at 80% power)
```

`SE_ach` uses each task's actual valid-run counts; `SE_proj` assumes the complete design (2 valid
runs per arm for every task). With every task at 2 valid runs per arm the two are equal. The
smallest detectable difference is reported in both versions, each labelled; there is no
detection target. If no included task has 2 valid runs in an arm, `w_a` and both SEs are reported
as not estimable. The outcome SDD is in percentage points; the ln t SDD is a ratio
`exp(2.80 x SE)`.

Also reported (exploratory): pass@2 per arm over the tasks with 2 valid runs in that arm (with
that N); per-turn new and generated tokens; prefill against generation time; cache reuse where
cache_n is reported; the largest context each run reached and the share of runs within 10% of
65536 tokens; VRAM and paging; limits hit and infrastructure errors.

## Re-scoring (R18)

A run done with cap `c0` is re-scored for a cap `c <= c0` as:

```text
resolved iff (it was resolved) and (its agent time <= c minutes)
agent time = min(t, c)
```

The agent is never told its cap, so this is exact. All analysis applies the decided cap to every
run of the campaign. Re-scoring never lowers the ledger's actual hours: the projection estimates
future use only.

## The pilot projection (D13) and the projected total (E-021)

The pilot pools both arms and is blind to the comparison. For each cap candidate c:

```text
block hours at c = 4 x ( mean measured non-agent server time per attempt
                         + mean over valid pilot runs of min(agent time, c) )
N_c = min( admitted milestone tasks,
           completed pilot blocks + floor((45 - ledger hours) / block hours at c) )
```

`N_c` is the number of tasks affordable within the 45-hour soft target. The **projected total
GPU hours** covers the full admitted milestone set (decision E-021, reading b):

```text
projected total = ledger hours + (admitted milestone tasks - completed pilot blocks) x block hours
```

The soft-target question — may the soft target be exceeded? — fires for every option whose
projected total exceeds 45 hours. This is the only reading under which D13's explicit question
and R16's approval mechanism have any effect: a total taken over `N_c` would be `<= 45` by
construction and could never trigger the question. `N_c` is reported unchanged as the affordable
count.

The recommendation: let K be the number of valid pilot runs resolved within 45 minutes. If
`K >= 10`, recommend the smallest c for which at least 90% of those K runs had agent time `<= c`;
if `K < 10` the recommendation is inconclusive and the cap is left to Zack. The pilot is flagged
as outside the measurable range if at most 1 of the valid runs, or all but at most 1, were
resolved.

## Assumed-variance illustration (assumption, not measured)

Before any pilot data, D13 fixes an assumed standard deviation of 0.30 for the per-task
difference on the 0-to-1 scale and 0.50 for the per-task difference of mean ln t. At an assumed
`N = 60` tasks the illustrative smallest detectable difference is:

- outcome: `2.80 x 0.30 / sqrt(60)` is about 0.1084, i.e. 10.84 percentage points. <!-- derived: 2.80 * 0.30 / sqrt(60) = 0.10844; x100 = 10.84 pp -->
- time: `exp(2.80 x 0.50 / sqrt(60))` is about 1.198. <!-- derived: exp(2.80 * 0.50 / sqrt(60)) = 1.198 -->

These are an **assumption, not measured**. The empirical smallest detectable difference is
computed only after the campaign is COMPLETE (R9, B5), from the measured variance components
above.

## Treatment-blinded adaptive cap selection

The cap is chosen from pooled pilot data that also enter the results, so the ordinary intervals
do not account for the uncertainty of choosing the cap from the same data, and the results are
never an independent fixed-cap validation. Pilot runs count as milestone data, re-scored under
R18; no outcome of the pilot is reported as a result. Results are on the milestone set, not a
held-out evaluation (D12).
