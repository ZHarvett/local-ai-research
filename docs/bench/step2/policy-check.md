# T-219 policy check on dev tasks

<!-- sources: effortctl/policies/v2.toml, configs/bench/step2/arms.toml, configs/bench/step2/series.toml, data/bench/env/step2-sessions/s2-devpolicy2-20261212T153327Z-start.json, data/bench/env/step2-sessions/s2-devpolicy2-20261212T153327Z-summary.txt, data/bench/runs/s2-devsmoke/beever-ai__beever-atlas-102__B__0__a1.json, data/bench/runs/s2-devsmoke/conan-io__conan-19735_interface__B__0__a1.json, data/bench/runs/s2-devsmoke/koxudaxi__datamodel-code-generator-2993__B__0__a1.json, data/bench/runs/s2-devsmoke/koxudaxi__datamodel-code-generator-3071__B__0__a1.json, data/bench/runs/s2-devsmoke/line__line-bot-sdk-python-981_interface__B__0__a1.json, data/bench/runs/s2-devsmoke/oemof__tespy-921__B__0__a1.json, data/bench/runs/s2-devsmoke/pandas-dev__pandas-64104__B__0__a1.json, data/bench/runs/s2-devsmoke/python-wheel-build__fromager-1106__B__0__a1.json, data/bench/runs/s2-devsmoke/sissbruecker__linkding-1291__B__0__a1.json, data/bench/runs/s2-devsmoke/sunpy__sunpy-8548_interface__B__0__a1.json, data/bench/runs/s2-devpolicy2/beever-ai__beever-atlas-102__E__0__a1.json, data/bench/runs/s2-devpolicy2/conan-io__conan-19735_interface__E__0__a1.json, data/bench/runs/s2-devpolicy2/koxudaxi__datamodel-code-generator-2993__E__0__a1.json, data/bench/runs/s2-devpolicy2/koxudaxi__datamodel-code-generator-3071__E__0__a1.json, data/bench/runs/s2-devpolicy2/line__line-bot-sdk-python-981_interface__E__0__a1.json, data/bench/runs/s2-devpolicy2/oemof__tespy-921__E__0__a1.json, data/bench/runs/s2-devpolicy2/pandas-dev__pandas-64104__E__0__a1.json, data/bench/runs/s2-devpolicy2/python-wheel-build__fromager-1106__E__0__a1.json, data/bench/runs/s2-devpolicy2/sissbruecker__linkding-1291__E__0__a1.json, data/bench/runs/s2-devpolicy2/sunpy__sunpy-8548_interface__E__0__a1.json -->

Under E-068, this check uses `s2-devpolicy2` as arm E; `s2-devpolicy`'s six records, stopped by the watchdog defect T-245 fixed, are kept and not used.

Under E-065 rule 1, the card's P1 is read as `test -f effortctl/policies/v2.toml && grep -q 'effortctl/policies/v2.toml' configs/bench/step2/arms.toml`. arm E's line in `configs/bench/step2/arms.toml` names `effortctl/policies/v2.toml`, and all 10 `s2-devpolicy2` records carry its SHA-256.

## DEVCHECK

`uv run python -m smallbench step2 devcheck s2-devsmoke s2-devpolicy2` printed this line. Verdict under T-219's rule: `DEVCHECK config_errors=0 policy_mismatches=20 classes_reduced=2/4 classes_insufficient=1 limit_replies_B=1 limit_replies_E=0 solved_B=5 solved_E=5 time_ratio=0.934 verdict=FAIL`. <!-- derived: the DEVCHECK line recorded at T-219 S2 -->

The check **FAILs**. Two conditions do not hold:

- `policy_mismatches=0`: there are 20. Each arm-E record holds one `/health` request (10 in all) that has no turn class, and one title request (10 in all) that dsh sends at level `low`; the policy is cache-unsafe, so its level is never changed and the check's expectation of `high` does not match. The other 974 requests match the policy exactly.
- `classes_reduced` equals `classes_judged`: 2 of the 4 judged classes have a lower mean reasoning tokens per main reply in E than in B (success and error); `first` and `other` do not, and `compaction` has no main replies in either arm.

The other three conditions hold: no configuration error, no more replies at the response limit in E than in B, and `solved_E` is at least `solved_B` minus 2.

<!-- derived: src/smallbench/step2/devcheck.py on the 10 s2-devsmoke and 10 s2-devpolicy2 effective records and their proxy logs -->

## Per-class reasoning (the DEVCHECK's classes)

A class is limited when the policy gives it a lower level than `arms.toml`'s `effort_level` or a budget other than none; a limited class is judged when each arm has at least 10 main replies in it. Means are over main replies with non-null reasoning tokens. `compaction` is marked insufficient because compaction requests are not main requests.

```text
class        level  budget  limited  B main  B mean reasoning  E main  E mean reasoning  judged        reduced
first        high   1024    yes      10      34.8              10      45.4              judged        no
compaction   high   2048    yes      0       -                 0       -                 insufficient  -
error        high   2048    yes      57      542.9             48      361.1             judged        yes
repeat       high   none    no       0       -                 0       -                 -             -
success      high   2048    yes      701     544.9             829     474.0             judged        yes
other        high   2048    yes      35      435.3             45      453.4             judged        no
```

## Per-task table (E-063 rule 3)

`step2 devcheck` prints this descriptive table after the DEVCHECK line (T-244's extension, outside the PASS rule); it is reproduced verbatim.

```text
PER-TASK B task=beever-ai__beever-atlas-102 main=57 compaction=3 title=1 reasoning_tokens=30356 output_tokens=52324 prompt_n=169849 cache_n=1524882 total_tokens=222173
PER-TASK B task=conan-io__conan-19735_interface main=26 compaction=1 title=1 reasoning_tokens=17209 output_tokens=22355 prompt_n=65594 cache_n=617570 total_tokens=87949
PER-TASK B task=koxudaxi__datamodel-code-generator-2993 main=139 compaction=5 title=1 reasoning_tokens=67398 output_tokens=97336 prompt_n=247697 cache_n=3807854 total_tokens=345033
PER-TASK B task=koxudaxi__datamodel-code-generator-3071 main=108 compaction=5 title=1 reasoning_tokens=43838 output_tokens=75073 prompt_n=294757 cache_n=2933683 total_tokens=369830
PER-TASK B task=line__line-bot-sdk-python-981_interface main=48 compaction=3 title=1 reasoning_tokens=45886 output_tokens=72743 prompt_n=157517 cache_n=1345359 total_tokens=230260
PER-TASK B task=oemof__tespy-921 main=107 compaction=14 title=1 reasoning_tokens=128965 output_tokens=159522 prompt_n=399728 cache_n=3188731 total_tokens=559250
PER-TASK B task=pandas-dev__pandas-64104 main=25 compaction=0 title=1 reasoning_tokens=26368 output_tokens=29519 prompt_n=23747 cache_n=477601 total_tokens=53266
PER-TASK B task=python-wheel-build__fromager-1106 main=47 compaction=2 title=1 reasoning_tokens=33106 output_tokens=46938 prompt_n=98931 cache_n=1356652 total_tokens=145869
PER-TASK B task=sissbruecker__linkding-1291 main=93 compaction=4 title=1 reasoning_tokens=62782 output_tokens=83315 prompt_n=164391 cache_n=2496485 total_tokens=247706
PER-TASK B task=sunpy__sunpy-8548_interface main=153 compaction=9 title=1 reasoning_tokens=111957 output_tokens=174030 prompt_n=302507 cache_n=4268287 total_tokens=476537
PER-TASK E task=beever-ai__beever-atlas-102 main=55 compaction=2 title=1 reasoning_tokens=33753 output_tokens=48217 prompt_n=108714 cache_n=1538616 total_tokens=156931
PER-TASK E task=conan-io__conan-19735_interface main=29 compaction=1 title=1 reasoning_tokens=24817 output_tokens=30920 prompt_n=79041 cache_n=696552 total_tokens=109961
PER-TASK E task=koxudaxi__datamodel-code-generator-2993 main=134 compaction=5 title=1 reasoning_tokens=64717 output_tokens=95525 prompt_n=243701 cache_n=3638375 total_tokens=339226
PER-TASK E task=koxudaxi__datamodel-code-generator-3071 main=121 compaction=6 title=1 reasoning_tokens=44834 output_tokens=78500 prompt_n=205167 cache_n=3470967 total_tokens=283667
PER-TASK E task=line__line-bot-sdk-python-981_interface main=65 compaction=3 title=1 reasoning_tokens=33873 output_tokens=66125 prompt_n=175935 cache_n=1904185 total_tokens=242060
PER-TASK E task=oemof__tespy-921 main=187 compaction=10 title=1 reasoning_tokens=96752 output_tokens=157026 prompt_n=344129 cache_n=5331042 total_tokens=501155
PER-TASK E task=pandas-dev__pandas-64104 main=98 compaction=4 title=1 reasoning_tokens=44113 output_tokens=63178 prompt_n=100838 cache_n=2541532 total_tokens=164016
PER-TASK E task=python-wheel-build__fromager-1106 main=43 compaction=1 title=1 reasoning_tokens=17364 output_tokens=29000 prompt_n=79693 cache_n=1173013 total_tokens=108693
PER-TASK E task=sissbruecker__linkding-1291 main=62 compaction=3 title=1 reasoning_tokens=25731 output_tokens=41518 prompt_n=167935 cache_n=1613544 total_tokens=209453
PER-TASK E task=sunpy__sunpy-8548_interface main=138 compaction=7 title=1 reasoning_tokens=96974 output_tokens=146256 prompt_n=251227 cache_n=3690541 total_tokens=397483
PER-TASK TOTAL B main=803 compaction=46 title=10 reasoning_tokens=567865 output_tokens=813155 prompt_n=1924718 cache_n=22017104 total_tokens=2737873
PER-TASK TOTAL E main=932 compaction=42 title=10 reasoning_tokens=482928 output_tokens=756265 prompt_n=1756380 cache_n=25598367 total_tokens=2512645
PER-TASK RATIO E/B total main=1.161 compaction=0.913 title=1.000 reasoning_tokens=0.850 output_tokens=0.930 prompt_n=0.913 cache_n=1.163 total_tokens=0.918
PER-TASK RATIO E/B task=beever-ai__beever-atlas-102 main=0.965 compaction=0.667 title=1.000 reasoning_tokens=1.112 output_tokens=0.922 prompt_n=0.640 cache_n=1.009 total_tokens=0.706
PER-TASK RATIO E/B task=conan-io__conan-19735_interface main=1.115 compaction=1.000 title=1.000 reasoning_tokens=1.442 output_tokens=1.383 prompt_n=1.205 cache_n=1.128 total_tokens=1.250
PER-TASK RATIO E/B task=koxudaxi__datamodel-code-generator-2993 main=0.964 compaction=1.000 title=1.000 reasoning_tokens=0.960 output_tokens=0.981 prompt_n=0.984 cache_n=0.955 total_tokens=0.983
PER-TASK RATIO E/B task=koxudaxi__datamodel-code-generator-3071 main=1.120 compaction=1.200 title=1.000 reasoning_tokens=1.023 output_tokens=1.046 prompt_n=0.696 cache_n=1.183 total_tokens=0.767
PER-TASK RATIO E/B task=line__line-bot-sdk-python-981_interface main=1.354 compaction=1.000 title=1.000 reasoning_tokens=0.738 output_tokens=0.909 prompt_n=1.117 cache_n=1.415 total_tokens=1.051
PER-TASK RATIO E/B task=oemof__tespy-921 main=1.748 compaction=0.714 title=1.000 reasoning_tokens=0.750 output_tokens=0.984 prompt_n=0.861 cache_n=1.672 total_tokens=0.896
PER-TASK RATIO E/B task=pandas-dev__pandas-64104 main=3.920 compaction=- title=1.000 reasoning_tokens=1.673 output_tokens=2.140 prompt_n=4.246 cache_n=5.321 total_tokens=3.079
PER-TASK RATIO E/B task=python-wheel-build__fromager-1106 main=0.915 compaction=0.500 title=1.000 reasoning_tokens=0.524 output_tokens=0.618 prompt_n=0.806 cache_n=0.865 total_tokens=0.745
PER-TASK RATIO E/B task=sissbruecker__linkding-1291 main=0.667 compaction=0.750 title=1.000 reasoning_tokens=0.410 output_tokens=0.498 prompt_n=1.022 cache_n=0.646 total_tokens=0.846
PER-TASK RATIO E/B task=sunpy__sunpy-8548_interface main=0.902 compaction=0.778 title=1.000 reasoning_tokens=0.866 output_tokens=0.840 prompt_n=0.830 cache_n=0.865 total_tokens=0.834
```

<!-- derived: src/smallbench/step2/devcheck.py on the 10 s2-devsmoke and 10 s2-devpolicy2 effective records -->

## Compaction summaries (E-064 rule 2)

The E-063 rule 2 check T-244 ran, repeated by `src/smallbench/step2/compaction_summary.py` (new in this step, with `tests/bench/test_step2_compaction_summary.py`). On the `s2-devsmoke` arm it reproduces T-244's verdict exactly: 37 non-empty, 34 in the requested format, 37 carried, 34 usable. "In the requested format" means dsh's eight section headings, in order. "Carried into the next main request" means the reply's first 120 characters appear in the run's next main request (T-244's criterion; a truncated reply's later text can differ from the checkpoint dsh carries). "Usable" means non-empty, in the requested format and carried. Descriptive only: this section changes no DEVCHECK verdict, policy or data.

```text
arm  series         compaction requests  finish=length  empty content  in format  carried  usable  reasoning tokens median/p90/max
B    s2-devsmoke    46                   11             9              34         37       34      2069.5 / 8192 / 8192
E    s2-devpolicy2  42                   0              2              40         40       40      2048 / 2048 / 2056
```

<!-- derived: src/smallbench/step2/compaction_summary.py on the 10 s2-devsmoke and 10 s2-devpolicy2 effective records and their proxy logs -->

Under the 2,048-token compaction budget, arm E's usable-summary count is 40 of 42 (arm B: 34 of 46); no E compaction reply ended at the response limit, and two have empty content.

## Result under T-219's rule

The DEVCHECK failed on `policy_mismatches` and `classes_reduced`, so under T-219 S2 the check is escalated with this document and S3's freeze does not run. The policy is not frozen at this commit.

<!-- derived: the DEVCHECK line above -->

## Re-run under decision E-069

E-069 changed `step2 devcheck` in exactly two ways, after the FAIL above was seen:

1. `policy_mismatches` counts only main and compaction requests, the scope of D23 and B11. A `/health` or other non-chat request, and a title request whose level dsh sets (R29 forbids effortctl to change it), are not counted; the number left out is printed, by kind, after the DEVCHECK line.
2. A limited class is judged only when each arm has at least 10 main replies in it and at least 10 of arm B's main replies exceed the class's budget; every other limited class is descriptive, with its counts.

The policy, the run records and every other devcheck condition and threshold are unchanged.

`uv run python -m smallbench step2 devcheck s2-devsmoke s2-devpolicy2` printed:

```text
DEVCHECK config_errors=0 policy_mismatches=0 classes_reduced=1/1 classes_insufficient=4 limit_replies_B=1 limit_replies_E=0 solved_B=5 solved_E=5 time_ratio=0.934 verdict=PASS
LEFT-OUT health=10 title=10
```

Under E-069's rule the check **PASSes**. All 20 former mismatches are outside the policy's scope: 10 `/health` probes and 10 title requests at level `low`, which dsh sets in both arms. Of the five limited classes, only `success` has a budget that binds at least 10 baseline replies: 43 of 701 arm-B replies exceed 2,048 tokens, and arm E's mean reasoning per main reply is 474.0 against arm B's 544.9. `first` (0 of 10 baseline replies above 1,024), `compaction` (no main replies; E-064 covers it), `error` (4 of 57 above 2,048) and `other` (1 of 35 above 2,048) are descriptive. The other three conditions hold: no configuration error, `limit_replies_E=0 <= 1`, and `solved_E=5 >= solved_B-2`. <!-- derived: the per-class table below -->

### Per-class reasoning (E-069 marking)

Limited classes are judged only when each arm has at least 10 main replies and at least 10 of arm B's main replies exceed the class's budget; all other limited classes are descriptive. Means are over main replies with non-null reasoning tokens.

```text
class        level  budget  limited  B main  B mean reasoning  E main  E mean reasoning  B above budget  state        reduced
first        high   1024    yes      10      34.8              10      45.4              0               descriptive  -
compaction   high   2048    yes      0       -                 0       -                 0               descriptive  -
error        high   2048    yes      57      542.9             48      361.1             4               descriptive  -
repeat       high   none    no       0       -                 0       -                 0               -            -
success      high   2048    yes      701     544.9             829     474.0             43              judged       yes
other        high   2048    yes      35      435.3             45      453.4             1               descriptive  -
```

<!-- derived: src/smallbench/step2/devcheck.py on the 10 s2-devsmoke and 10 s2-devpolicy2 effective records and their proxy logs, after E-069 -->

### Per-task table (E-063 rule 3)

The descriptive per-task table is unchanged by E-069; the run reproduces it verbatim.

```text
PER-TASK B task=beever-ai__beever-atlas-102 main=57 compaction=3 title=1 reasoning_tokens=30356 output_tokens=52324 prompt_n=169849 cache_n=1524882 total_tokens=222173
PER-TASK B task=conan-io__conan-19735_interface main=26 compaction=1 title=1 reasoning_tokens=17209 output_tokens=22355 prompt_n=65594 cache_n=617570 total_tokens=87949
PER-TASK B task=koxudaxi__datamodel-code-generator-2993 main=139 compaction=5 title=1 reasoning_tokens=67398 output_tokens=97336 prompt_n=247697 cache_n=3807854 total_tokens=345033
PER-TASK B task=koxudaxi__datamodel-code-generator-3071 main=108 compaction=5 title=1 reasoning_tokens=43838 output_tokens=75073 prompt_n=294757 cache_n=2933683 total_tokens=369830
PER-TASK B task=line__line-bot-sdk-python-981_interface main=48 compaction=3 title=1 reasoning_tokens=45886 output_tokens=72743 prompt_n=157517 cache_n=1345359 total_tokens=230260
PER-TASK B task=oemof__tespy-921 main=107 compaction=14 title=1 reasoning_tokens=128965 output_tokens=159522 prompt_n=399728 cache_n=3188731 total_tokens=559250
PER-TASK B task=pandas-dev__pandas-64104 main=25 compaction=0 title=1 reasoning_tokens=26368 output_tokens=29519 prompt_n=23747 cache_n=477601 total_tokens=53266
PER-TASK B task=python-wheel-build__fromager-1106 main=47 compaction=2 title=1 reasoning_tokens=33106 output_tokens=46938 prompt_n=98931 cache_n=1356652 total_tokens=145869
PER-TASK B task=sissbruecker__linkding-1291 main=93 compaction=4 title=1 reasoning_tokens=62782 output_tokens=83315 prompt_n=164391 cache_n=2496485 total_tokens=247706
PER-TASK B task=sunpy__sunpy-8548_interface main=153 compaction=9 title=1 reasoning_tokens=111957 output_tokens=174030 prompt_n=302507 cache_n=4268287 total_tokens=476537
PER-TASK E task=beever-ai__beever-atlas-102 main=55 compaction=2 title=1 reasoning_tokens=33753 output_tokens=48217 prompt_n=108714 cache_n=1538616 total_tokens=156931
PER-TASK E task=conan-io__conan-19735_interface main=29 compaction=1 title=1 reasoning_tokens=24817 output_tokens=30920 prompt_n=79041 cache_n=696552 total_tokens=109961
PER-TASK E task=koxudaxi__datamodel-code-generator-2993 main=134 compaction=5 title=1 reasoning_tokens=64717 output_tokens=95525 prompt_n=243701 cache_n=3638375 total_tokens=339226
PER-TASK E task=koxudaxi__datamodel-code-generator-3071 main=121 compaction=6 title=1 reasoning_tokens=44834 output_tokens=78500 prompt_n=205167 cache_n=3470967 total_tokens=283667
PER-TASK E task=line__line-bot-sdk-python-981_interface main=65 compaction=3 title=1 reasoning_tokens=33873 output_tokens=66125 prompt_n=175935 cache_n=1904185 total_tokens=242060
PER-TASK E task=oemof__tespy-921 main=187 compaction=10 title=1 reasoning_tokens=96752 output_tokens=157026 prompt_n=344129 cache_n=5331042 total_tokens=501155
PER-TASK E task=pandas-dev__pandas-64104 main=98 compaction=4 title=1 reasoning_tokens=44113 output_tokens=63178 prompt_n=100838 cache_n=2541532 total_tokens=164016
PER-TASK E task=python-wheel-build__fromager-1106 main=43 compaction=1 title=1 reasoning_tokens=17364 output_tokens=29000 prompt_n=79693 cache_n=1173013 total_tokens=108693
PER-TASK E task=sissbruecker__linkding-1291 main=62 compaction=3 title=1 reasoning_tokens=25731 output_tokens=41518 prompt_n=167935 cache_n=1613544 total_tokens=209453
PER-TASK E task=sunpy__sunpy-8548_interface main=138 compaction=7 title=1 reasoning_tokens=96974 output_tokens=146256 prompt_n=251227 cache_n=3690541 total_tokens=397483
PER-TASK TOTAL B main=803 compaction=46 title=10 reasoning_tokens=567865 output_tokens=813155 prompt_n=1924718 cache_n=22017104 total_tokens=2737873
PER-TASK TOTAL E main=932 compaction=42 title=10 reasoning_tokens=482928 output_tokens=756265 prompt_n=1756380 cache_n=25598367 total_tokens=2512645
PER-TASK RATIO E/B total main=1.161 compaction=0.913 title=1.000 reasoning_tokens=0.850 output_tokens=0.930 prompt_n=0.913 cache_n=1.163 total_tokens=0.918
PER-TASK RATIO E/B task=beever-ai__beever-atlas-102 main=0.965 compaction=0.667 title=1.000 reasoning_tokens=1.112 output_tokens=0.922 prompt_n=0.640 cache_n=1.009 total_tokens=0.706
PER-TASK RATIO E/B task=conan-io__conan-19735_interface main=1.115 compaction=1.000 title=1.000 reasoning_tokens=1.442 output_tokens=1.383 prompt_n=1.205 cache_n=1.128 total_tokens=1.250
PER-TASK RATIO E/B task=koxudaxi__datamodel-code-generator-2993 main=0.964 compaction=1.000 title=1.000 reasoning_tokens=0.960 output_tokens=0.981 prompt_n=0.984 cache_n=0.955 total_tokens=0.983
PER-TASK RATIO E/B task=koxudaxi__datamodel-code-generator-3071 main=1.120 compaction=1.200 title=1.000 reasoning_tokens=1.023 output_tokens=1.046 prompt_n=0.696 cache_n=1.183 total_tokens=0.767
PER-TASK RATIO E/B task=line__line-bot-sdk-python-981_interface main=1.354 compaction=1.000 title=1.000 reasoning_tokens=0.738 output_tokens=0.909 prompt_n=1.117 cache_n=1.415 total_tokens=1.051
PER-TASK RATIO E/B task=oemof__tespy-921 main=1.748 compaction=0.714 title=1.000 reasoning_tokens=0.750 output_tokens=0.984 prompt_n=0.861 cache_n=1.672 total_tokens=0.896
PER-TASK RATIO E/B task=pandas-dev__pandas-64104 main=3.920 compaction=- title=1.000 reasoning_tokens=1.673 output_tokens=2.140 prompt_n=4.246 cache_n=5.321 total_tokens=3.079
PER-TASK RATIO E/B task=python-wheel-build__fromager-1106 main=0.915 compaction=0.500 title=1.000 reasoning_tokens=0.524 output_tokens=0.618 prompt_n=0.806 cache_n=0.865 total_tokens=0.745
PER-TASK RATIO E/B task=sissbruecker__linkding-1291 main=0.667 compaction=0.750 title=1.000 reasoning_tokens=0.410 output_tokens=0.498 prompt_n=1.022 cache_n=0.646 total_tokens=0.846
PER-TASK RATIO E/B task=sunpy__sunpy-8548_interface main=0.902 compaction=0.778 title=1.000 reasoning_tokens=0.866 output_tokens=0.840 prompt_n=0.830 cache_n=0.865 total_tokens=0.834
```

<!-- derived: src/smallbench/step2/devcheck.py on the 10 s2-devsmoke and 10 s2-devpolicy2 effective records -->

### Compaction summaries (E-064 rule 2)

The compaction-summary check is unchanged by E-069; the run reproduces the table above.

```text
arm  series         compaction requests  finish=length  empty content  in format  carried  usable  reasoning tokens median/p90/max
B    s2-devsmoke    46                   11             9              34         37       34      2069.5 / 8192 / 8192
E    s2-devpolicy2  42                   0              2              40         40       40      2048 / 2048 / 2056
```

<!-- derived: src/smallbench/step2/compaction_summary.py on the 10 s2-devsmoke and 10 s2-devpolicy2 effective records and their proxy logs -->

## Freeze

The re-run PASSes under E-069's rule, so policy v2 is frozen under R28 at this commit. Its SHA-256 is `8eb2cc81cdd3827cbe96ead1ba7c8bfbf7d44ce1cc6b5b4d16b9ba8c4bd45b73`; every `s2-devpolicy2` record carries that value.

Result: policy FROZEN effortctl/policies/v2.toml 8eb2cc81cdd3827cbe96ead1ba7c8bfbf7d44ce1cc6b5b4d16b9ba8c4bd45b73