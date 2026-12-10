# Quant head-to-head, stage 1; not evidence

T-237, 10 December 2026. C2 against C6 on BigCodeBench-Hard, run from data/bench/probe/step2/quant/h2h/schedule.json on the b13085 scout build with T-230's settings and MTP on at depth 1. Not evidence (D22): the build is not the pin, and no figure here enters a Step 2 result.

<!-- sources: data/bench/probe/step2/quant/h2h/stage1.json, data/bench/probe/step2/quant/h2h/results-C2.json, data/bench/probe/step2/quant/h2h/results-C6.json, data/bench/probe/step2/quant/h2h/schedule.json, data/bench/probe/step2/quant/h2h/prep.json, data/bench/gpu-ledger-step2.jsonl -->

Evaluation used the pinned image's `--selective_evaluate` over the 143 kept tasks under decision E-048.

The evaluate call carries no `--pass_k`, so the image's own default applies, under decision E-049.

## Tasks

The schedule kept 143 tasks; both models finished 143. The five ground-truth exclusions fixed before any model output were BigCodeBench/101, BigCodeBench/1012, BigCodeBench/177, BigCodeBench/590, BigCodeBench/655.

```text
not finished by both: none
```

## Solved

```text
model  solved  tasks  share
C2         39    143  0.2727
C6         43    143  0.3007
```

## Paired table

```text
both  only C2  only C6  neither  differing  tasks  differing share
  28       11       15       89         26    143  0.1818
```

The difference in solved share, C2 minus C6, is -0.0280 with a 95% interval from -0.0979 to 0.0420 (paired bootstrap over tasks, 10000 resamples, seed 20261210). <!-- derived: stage1.json -->

## Solved counts by library

The dataset's `libs` field is a list; the table groups by its first entry. The dataset has no separate domain field.

```text
library  tasks  C2 solved  C6 solved
base64                       2          1          1
chardet                      1          1          1
codecs                       2          1          1
collections                  4          1          3
csv                          6          1          2
datetime                     2          2          0
difflib                      1          0          0
email                        1          0          0
flask_login                  1          0          0
flask_mail                   1          1          1
glob                         6          1          1
hashlib                      1          0          0
http                         2          0          0
json                         1          0          0
keras                        1          1          0
librosa                      1          0          0
math                         3          1          1
matplotlib                   1          1          1
nltk                         1          0          0
numpy                       14          1          4
os                           1          0          0
pandas                      53         16         18
pathlib                      1          0          0
psutil                       1          0          0
pytz                         2          1          1
queue                        1          0          1
random                       1          0          0
re                           4          3          1
regex                        1          0          0
shapely                      1          0          0
shutil                       5          1          0
sklearn                      2          1          1
sqlite3                      1          0          0
statistics                   2          0          1
subprocess                   6          1          0
tarfile                      1          0          0
tensorflow                   1          1          1
threading                    1          0          0
unicodedata                  1          0          0
urllib                       2          2          2
zipfile                      3          0          1
```

## Tokens per task

Counted by the server's /tokenize on each reply's reasoning text and content, over replies with HTTP 200.

```text
model  kind     median       mean        p90         n
C2     reasoning_tokens     959.0   1864.636     3976.4    143
C2     content_tokens    1022.0   1065.434     1452.8    143
C2     total_tokens      2000.0    2930.07     5507.2    143
C6     reasoning_tokens     874.0   1676.804     3866.4    143
C6     content_tokens     951.0   1044.727     1539.8    143
C6     total_tokens      1832.0   2721.531     4999.6    143
```

```text
model  replies  at max_tokens  no extractable code  non-200  empty replies
C2         143              0                    0        0              0
C6         143              0                    0        0              0
```

## Time and rates

Time per task is the request's elapsed time as saved by the harness; the rates sum the server's `timings` over the HTTP 200 replies.

```text
model  time s median  time s mean  total generation s  decode tok/s  prefill tok/s  GPU h  solved/GPU h
C2             18.63      27.125           3878.915       110.045       415.151  1.11773  34.8921
C6             19.13      28.374           4057.492        98.055       328.765  1.16896  36.78473
```

## Failure types

```text
model  failure         count
C2     test failure      104
C6     test failure      100
```

## MTP and server

```text
servers  MTP setting       draft acceptance median  peak RSS kB  major faults  max swap kB  min free VRAM MiB
     30  on, depth 1                         0.8184     20533908       2187816      2837208               1440
```

Infrastructure failures retried once with the same seed: none.

## GPU hours by kind

```text
KIND  hours
quant   13.50
scouting   0.61
```

## What this sample can show

The two models differed on 26 of 143 tasks (0.1818). With that measured share of differing tasks the paired-difference standard error is 0.0356, so a 95% paired comparison of this size has a half-width of about 0.0697: differences smaller than that cannot be told apart from noise, while larger differences can. The interval does not correct for the cap or for any stopping decision. <!-- derived: stage1.json -->
