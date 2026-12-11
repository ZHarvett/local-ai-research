# MTP diagnosis on the pinned build
<!-- sources: data/bench/probe/step2/mtp-s1-analysis.json, data/bench/probe/step2/mtp-20261211T111956Z/mtp-check.json, data/bench/probe/step2/mtp-20261211T112432Z/mtp-check.json, data/bench/probe/step2/mtp-20261211T112900Z/mtp-check.json, data/bench/probe/step2/mtp-diag-20261211T141149Z/R0.json, data/bench/probe/step2/mtp-diag-20261211T141149Z/R1.json, data/bench/probe/step2/mtp-diag-20261211T141149Z/R2.json, data/bench/probe/step2/mtp-diag-20261211T141149Z/R3.json, data/bench/probe/step2/mtp-diag-20261211T141149Z/MTP-DIAG.txt, docs/recon/step2/mtp-prompts.jsonl, configs/bench/step2/server/qwen4-64k.toml, data/bench/probe/step2/mtp-depth-1.toml, data/bench/probe/step2/mtp-off-config.toml, data/env/step2/build-info-b13085.json, src/smallbench/step2/probe/mtp.py, src/smallbench/step2/probe/base.py, docs/bench/step2/probe-tools.md, data/bench/gpu-ledger-step2.jsonl -->
T-240 answered why R33's output check failed on the pinned b13085 for MTP depth 1, by the classification rules E-055 fixed before the data. The verdict is BUG: MTP at depth 1 changes the greedy token stream, and the two widest first divergences do not fit numerical noise. MTP therefore stays off in the measured configuration; no server value changed, and depths 2 and 3 were not tried. The final MTP setting is off.

## S1: what T-216's three checks recorded

T-216 ran the 20 fixed prompts greedily against MTP depth 1, 2 and 3, each depth on its own MTP-on and MTP-off server (`data/bench/probe/step2/mtp-<stamp>/mtp-check.json`; server logs under `data/logs/`). The analysis below is in `data/bench/probe/step2/mtp-s1-analysis.json`.

The stored responses carry no request body, and llama-server printed no sampler settings, so the sampling below is what the code path sent (`_generation` and `generation_body` in `mtp.py`, `base.chat_body`, `base.d21_sampling`, `configs/bench/step2/model.toml`), not a captured request.

```text
temperature=0 top_k=1 top_p=0.95 min_p=0.0 presence_penalty=0.0 repetition_penalty=1.0
seed: not set in the request; llama-server default applies (greedy at top_k=1 and temperature 0)
max_tokens=256 reasoning_effort=high stream=false cache_prompt=false logprobs=true top_logprobs=2
```

The two modes sent identical request bodies. Their server configs differed only in `spec_type` (`draft-mtp` against `none`) and `spec_draft_n_max` (the depth against absent); both used `moe_cache_mib = 8448`, both cleared `LLAMA_ARG_SPEC_DRAFT_MODEL`, and each mode ran on its own fresh server. The expert cache was therefore not a difference between the modes.

The prompt column below is the position in `mtp-prompts.jsonl`; `statement-paraphrase` n is position n and `code-continuation` n is position 10 + n.

### Depth 1

```text
depth 1: identical 1/20, differing 19
prompt kind                 n  first_div gap_nats  rank           off_token        on_token
1   statement-paraphrase   1        40 0.009304  rank2          ' respond'      ' be'
2   statement-paraphrase   2        30 0.121853  rank2          ' of'           '.'
3   statement-paraphrase   3         8 0.084019  rank2          ' /'            ' for'
4   statement-paraphrase   4        38 0.045612  rank2          ' a'            ' description'
5   statement-paraphrase   5         8 0.072573  rank2          ':'             ' regarding'
6   statement-paraphrase   6         2 0.078562  rank2          ' is'           ' wants'
7   statement-paraphrase   7         2 0.036531  rank2          ' asks'         ' wants'
8   statement-paraphrase   8         2 0.000700  rank2          ' is'           ' wants'
9   statement-paraphrase   9        40 0.007488  rank2          'I'             'This'
10  statement-paraphrase  10        15 0.090738  rank2          ' an'           ' on'
11  code-continuation      1       164 0.135780  rank2          'So'            'Output'
12  code-continuation      2        26 0.186020  rank2          '.'             ' code'
13  code-continuation      3 identical
14  code-continuation      4       227 0.072643  outside-top2   'Actually'      'So'
15  code-continuation      5        89 0.136814  rank2          'Hmm'           'Let'
16  code-continuation      6        18 0.168209  rank2          ' smallest'     ' Compute'
17  code-continuation      7        21 0.107332  rank2          ' /'            '?'
18  code-continuation      8         8 0.104048  rank2          ' Let'          ' The'
19  code-continuation      9        12 0.199207  rank2          ' `'            "'"
20  code-continuation     10       164 1.748535  rank2          '       '       '   '
```

### Depth 2

```text
depth 2: identical 1/20, differing 19
prompt kind                 n  first_div gap_nats  rank           off_token        on_token
1   statement-paraphrase   1        29 0.084524  rank2          ' —'            '.'
2   statement-paraphrase   2        62 0.193375  rank2          ' tool'         ' ('
3   statement-paraphrase   3         8 0.084019  rank2          ' /'            ' for'
4   statement-paraphrase   4        66 0.149681  rank2          ' JSON'         ' schema'
5   statement-paraphrase   5        40 0.025417  rank2          ' the'          ' fields'
6   statement-paraphrase   6        10 0.070175  rank2          ' removal'      ' implementation'
7   statement-paraphrase   7        65 0.123968  rank2          ' known'        ' hypothetical'
8   statement-paraphrase   8         6 0.155371  rank2          ':'             ' in'
9   statement-paraphrase   9        40 0.007488  rank2          'I'             'This'
10  statement-paraphrase  10        15 0.090738  rank2          ' an'           ' on'
11  code-continuation      1       164 0.135780  rank2          'So'            'Output'
12  code-continuation      2       228 0.057665  outside-top2   ' lib'          ' reduce'
13  code-continuation      3 identical
14  code-continuation      4         1 0.027199  rank2          ' user'         ' code'
15  code-continuation      5        97 0.013355  rank2          ' reasonable'   ' plausible'
16  code-continuation      6        24 0.014660  rank2          ' minimum'      ' min'
17  code-continuation      7        21 0.107332  outside-top2   ' /'            ' helper'
18  code-continuation      8         8 0.104048  rank2          ' Let'          ' The'
19  code-continuation      9        18 0.138487  rank2          '/util'         '/m'
20  code-continuation     10       190 0.651670  rank2          '#'             ' '
```

### Depth 3

```text
depth 3: identical 0/20, differing 20
prompt kind                 n  first_div gap_nats  rank           off_token        on_token
1   statement-paraphrase   1       121 0.007179  rank2          ' could'        ' plausible'
2   statement-paraphrase   2        39 0.005028  rank2          ' what'         ' this'
3   statement-paraphrase   3         8 0.084019  rank2          ' /'            ' for'
4   statement-paraphrase   4         9 0.057430  rank2          ' schema'       ' `$'
5   statement-paraphrase   5         8 0.072573  outside-top2   ':'             ' /'
6   statement-paraphrase   6         2 0.078562  rank2          ' is'           ' wants'
7   statement-paraphrase   7        91 0.087337  rank2          'from'          'info'
8   statement-paraphrase   8       102 0.010895  rank2          ' find'         ' _'
9   statement-paraphrase   9        40 0.007488  rank2          'I'             'This'
10  statement-paraphrase  10        67 0.186668  rank2          ' should'       ' need'
11  code-continuation      1       164 0.135780  rank2          'So'            'Output'
12  code-continuation      2       228 0.057665  outside-top2   ' lib'          ' ensure'
13  code-continuation      3        33 0.090164  rank2          ' source'       ' code'
14  code-continuation      4         1 0.027199  rank2          ' user'         ' code'
15  code-continuation      5        78 1.007690  outside-top2   ' in'           ' !='
16  code-continuation      6        24 0.014660  rank2          ' minimum'      ' min'
17  code-continuation      7        53 0.537407  rank2          ':'             '):'
18  code-continuation      8         8 0.104048  rank2          ' Let'          ' The'
19  code-continuation      9        18 0.138487  rank2          '/util'         '/m'
20  code-continuation     10       189 0.621494  rank2          ' GH'           ' error'
```

Draft acceptance per depth, from the MTP-on server logs:

```text
depth requests accepted generated aggregate mean     min       max      mean_len
1           20     2235      2741 0.8154    0.8210   0.69333   0.97674  1.8205
2           20     2984      4018 0.7427    0.7529   0.59227   0.94886  2.5045
3           20     3218      5122 0.6283    0.6529   0.43636   0.95513  2.9500
```

## S2: the four comparisons on fresh servers

`step2 mtp-compare` ran each configuration on its own fresh server and saved every stream's tokens, per-position top-2 gap and other-run token rank under `data/bench/probe/step2/mtp-diag-20261211T141149Z/`. The four runs:

```text
R0 MTP depth 1 against MTP off, both at expert cache 8448 and otherwise the final configuration: identical 1/20
R1 MTP off against MTP off on the final configuration: identical 20/20
R2 MTP depth 1 against MTP depth 1 at expert cache 8448: identical 20/20
R3 MTP off at expert cache 10240 against MTP off at expert cache 8448: identical 20/20
```

R0 reproduced T-216's depth-1 check exactly: the same 19 differing streams with the same first-divergence indices, gaps and ranks. R1 and R2 show each mode is deterministic across fresh servers at this quantization; R3 shows that the expert cache alone changes no output.

R0's first divergences (reference is MTP off):

```text
prompt kind                 n  first_div gap_nats  rank           off_token        on_token
1   statement-paraphrase   1        40 0.009304  rank2          ' respond'      ' be'
2   statement-paraphrase   2        30 0.121853  rank2          ' of'           '.'
3   statement-paraphrase   3         8 0.084019  rank2          ' /'            ' for'
4   statement-paraphrase   4        38 0.045612  rank2          ' a'            ' description'
5   statement-paraphrase   5         8 0.072573  rank2          ':'             ' regarding'
6   statement-paraphrase   6         2 0.078562  rank2          ' is'           ' wants'
7   statement-paraphrase   7         2 0.036531  rank2          ' asks'         ' wants'
8   statement-paraphrase   8         2 0.000700  rank2          ' is'           ' wants'
9   statement-paraphrase   9        40 0.007488  rank2          'I'             'This'
10  statement-paraphrase  10        15 0.090738  rank2          ' an'           ' on'
11  code-continuation      1       164 0.135780  rank2          'So'            'Output'
12  code-continuation      2        26 0.186020  rank2          '.'             ' code'
13  code-continuation      3 identical
14  code-continuation      4       227 0.072643  outside-top2   'Actually'      'So'
15  code-continuation      5        89 0.136814  rank2          'Hmm'           'Let'
16  code-continuation      6        18 0.168209  rank2          ' smallest'     ' Compute'
17  code-continuation      7        21 0.107332  rank2          ' /'            '?'
18  code-continuation      8         8 0.104048  rank2          ' Let'          ' The'
19  code-continuation      9        12 0.199207  rank2          ' `'            "'"
20  code-continuation     10       164 1.748535  rank2          '       '       '   '
```

## S3: classification

The rules were fixed by E-055 before these data. Applied to the recorded numbers:

```text
TOOL   no: both modes sent temperature 0 and top_k 1; the requests and configs above differ only in the MTP setting; R2 differs in 0 of 20 streams while R1 differs in 0.
NOISE  no: prompt 20 (code-continuation 10) first diverges at index 164 with an MTP-off top-2 gap of 1.748535 nats, and prompt 14 (code-continuation 4) first diverges at index 227 with the MTP-on token outside the MTP-off top 2 (gap 0.072643 nats there).
BUG    yes: not TOOL, and R0 has at least one divergence with the MTP-on token outside the top 2 and at least one with a gap of 1.0 nats or more.
INCONCLUSIVE no.
```

The one-line verdict, also in `MTP-DIAG.txt`:

```text
MTP-DIAG verdict=BUG r0_identical=1/20 r1_identical=20/20 r2_identical=20/20 r3_identical=20/20
```

R1 and R3 beside the verdict as context: MTP off is bit-identical across two fresh servers on the final configuration (R1), and the expert cache alone changes nothing (R3). The difference is therefore attributable to MTP, not to run-to-run nondeterminism or to the expert cache.

## S4: what was applied

The BUG path: MTP stays off and no server value changed; `configs/bench/step2/server/qwen4-64k.toml` still has `spec_type = "none"`. Depths 2 and 3 were not tried, so there is no headroom scan and no speed-gate re-run (both belong to the NOISE path only).

The read-only upstream search found the following reports. Each was checked on 2026-12-11 with `gh search issues` and `gh search prs` in ggml-org/llama.cpp for MTP, Qwen4 speculative decoding, speculative-decoding output, pending hidden state and draft-mtp, plus a merged-PR search for draft-mtp.

```text
report  state                 relevance
34210   open issue            draft-mtp output depends on whether the server already served a request (pending_h not reset); same model repository, IQ3_XXS, b13077
34213   open PR, not merged   resets the MTP pending hidden row for a new sequence; the candidate fix for 34210, so no merged fix exists
23335   closed, completed     draft-mtp changed deterministic output on a Qwen3.6 MTP model; closed as expected because different batch sizes use different kernels; the reporter found Q8_0 agreed and Q4_K_M diverged
34117   open issue            embedded MTP drafter silently discarded on builds before b13077; informational, b13085 is after it
33673   open issue            CUDA illegal memory access with draft-mtp depth at least 2 on Qwen4-35B-A3B; depth 1 is unaffected and depths 2 and 3 were not tried
34216   open PR               moe-cache skips MTP/NextN layers; relevant to an expert cache with MTP, not an output fix
```

The issue draft is `docs/upstream/llamacpp-mtp-qwen4-output.md`; it is not filed. No escalation was made because no merged fix exists.

## GPU time

```text
KIND probe hours=1.54 cap=6.00
```

The four comparisons used eight fresh servers; the probe ledger total after them is above.
