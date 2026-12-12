# Policy v1: designed from the dev smoke runs (R28, D31)

<!-- sources: data/bench/runs/s2-devsmoke/beever-ai__beever-atlas-102__B__0__a1.json, data/bench/runs/s2-devsmoke/conan-io__conan-19735_interface__B__0__a1.json, data/bench/runs/s2-devsmoke/koxudaxi__datamodel-code-generator-2993__B__0__a1.json, data/bench/runs/s2-devsmoke/koxudaxi__datamodel-code-generator-3071__B__0__a1.json, data/bench/runs/s2-devsmoke/line__line-bot-sdk-python-981_interface__B__0__a1.json, data/bench/runs/s2-devsmoke/oemof__tespy-921__B__0__a1.json, data/bench/runs/s2-devsmoke/pandas-dev__pandas-64104__B__0__a1.json, data/bench/runs/s2-devsmoke/python-wheel-build__fromager-1106__B__0__a1.json, data/bench/runs/s2-devsmoke/sissbruecker__linkding-1291__B__0__a1.json, data/bench/runs/s2-devsmoke/sunpy__sunpy-8548_interface__B__0__a1.json, docs/recon/step2/recon.md, effortctl/policies/passthrough.toml, effortctl/policies/v1.toml -->

Policy v1 is built only from the 10 `s2-devsmoke` run records: dev tasks, arm B, one
attempt each (T-218's S2 decision point). No milestone or Tier B task and no Step 1
milestone transcript was read (R28). R29 found effort switching cache-unsafe, so the
policy cannot change the level per request: every class keeps D23's level (`high`), and
the policy controls only the per-request reasoning budget through
`reasoning_budget_tokens`, which T-215 found changes neither the rendered prompt nor the
cache.

## What the dev data show per turn class

The proxy's turn class, computed identically in both arms (D31). Twelve success-class
replies carried no reasoning tokens (null); they are excluded from the median and p95 and
count as zero in the sum. Percentiles are nearest-rank.

| class | requests | reasoning tokens | median | p95 | reasoning time (s) | predicted time (s) | replies at the limit | runs resolved / with the class |
|---|---|---|---|---|---|---|---|---|
| first | 20 | 540 | 17 | 86 | 9.7 | 21.6 | 0 | 5/10 | <!-- derived: the 10 s2-devsmoke run records -->
| success | 701 | 375462 | 158 | 2196 | 4368.6 | 5861.4 | 1 | 5/10 | <!-- derived: the 10 s2-devsmoke run records -->
| error | 57 | 30948 | 200 | 2164 | 359.1 | 450.5 | 0 | 4/9 | <!-- derived: the 10 s2-devsmoke run records -->
| other | 81 | 160915 | 825 | 8192 | 1870.5 | 3077.1 | 0 | 5/9 | <!-- derived: the 10 s2-devsmoke run records -->
| repeat | 0 | 0 | — | — | 0.0 | 0.0 | 0 | 0/0 | <!-- derived: the 10 s2-devsmoke run records -->
| compaction | 0 | 0 | — | — | 0.0 | 0.0 | 0 | 0/0 | <!-- derived: the 10 s2-devsmoke run records -->

"Replies at the limit" counts the runs whose end reason is the token-limit kind ("max-tokens");
the one such run is classed success. "Runs resolved / with the class" is descriptive only:
a run counts for every class it contains, and no outcome is attributed to a class.

Two label gaps, both recorded by T-215. dsh 0.2.1-rc.5 sends no `purpose` field, so no
request is classed `compaction`. The 46 requests whose last message begins "You are now
acting as a compaction engine for this AI coding assistant" are classed `other`; they hold
145680 reasoning tokens and 2846.2 s of predicted time. <!-- derived: the 10 s2-devsmoke proxy logs' content markers, the 10 run records -->

Ten of the 20 `first` requests are title requests (their first developer message begins
"Create a concise title for an AI coding-assistant session"; 192 reasoning tokens and
5.1 s of predicted time). <!-- derived: the 10 s2-devsmoke proxy logs' content markers, the 10 run records -->

## The rule for each class

Budget rule: the largest D31 budget at or below the class's 95th-percentile reasoning
tokens (nearest rank), with a floor of 1024 tokens; `none` where the class had no observed
request. The level is `high` everywhere: D31's valid set includes it, and `apply_policy`
leaves the level alone while switching is cache-unsafe, so the level is the D23 baseline.

| class | level | budget | why |
|---|---|---|---|
| first | high | 1024 | all 20 replies used at most 96 reasoning tokens; 1024 is the smallest allowed budget above that observed maximum, so it caps a runaway first reply without touching any observed one. |
| success | high | 2048 | p95 is 2196, so 2048 is the largest allowed budget at or below it; 43 of 689 replies (6.2%) exceed it and hold 40.0% of the class's reasoning time. | <!-- derived: the 10 s2-devsmoke run records -->
| error | high | 2048 | p95 is 2164, so 2048 is the largest allowed budget at or below it; 4 of 57 replies (7.0%) exceed it and hold 33.3% of the class's reasoning time. | <!-- derived: the 10 s2-devsmoke run records -->
| other | high | 8192 | p95 is 8192, so 8192 caps none of the 81 observed replies; the class currently contains the 46 compaction requests, which a lower budget would truncate. |
| repeat | high | none | no dev-smoke request carried this class; there are no data to choose a cap. |
| compaction | high | none | no request carried this class (dsh sends no purpose field); the content-marker compaction requests are classed `other` and covered by its 8192 budget. |

The policy maps every D31 class to a level and a budget; `effortctl/tests/test_policy_v1.py`
checks that mapping, the header values, and that `apply_policy` changes only the budget
field under cache-unsafe switching. Arm E uses this file (`configs/bench/step2/arms.toml`).