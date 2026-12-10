# Quant head-to-head, preparation; not evidence

T-236, 10 December 2026. Preparation for the C2 against C6 head-to-head on
BigCodeBench-Hard under E-047: the approved cleanup, the fourth downloads, the MTP head
check, the dataset pin and the harness. No GPU was used in this card.

<!-- sources: data/bench/probe/step2/quant/h2h/prep.json, data/bench/probe/step2/quant/h2h/schedule.json, data/bench/probe/step2/quant/h2h/head-c2.txt, data/bench/probe/step2/quant/h2h/head-c6.txt, docs/recon/step2/head-check.md -->

## 1. Budget and cleanup

The uncounted `quant` cap in `configs/bench/step2/budget.toml` changed from 24.0 to 30.0
(E-047). `uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl`
prints for it:

```text
KIND quant hours=11.22 cap=30.00
```

No GPU use was recorded, and the ledger has no T-236 line.

The search of `src/`, `scripts/` and `tools/` found no guard, health check or precheck that
refuses or fails when D21's model files are absent. The only names are the finished T-230 and
T-235 study tools (`tools/quant_study/run.py:50`, `controls.py`, `clean.py`), the T-216 probe
path for the separate head (`src/smallbench/step2/probe/base.py:398`, used only when that
probe is run), and the R23 identity collector, which records a missing model file as nulls
(`src/smallbench/step2/series.py:497`). The approved deletions went ahead, one file at a
time:

```text
deleted (bytes)                                     free on /mnt/data after (bytes)
Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf  24719106144   101758857216
MTP/mtp-Qwen4-35B-A3B-Q8_0.gguf                2006805984   103758671872
data/bench/cache/quant/base-code32.kld         8133238740   104086876160
data/bench/cache/quant/base-agent.kld          8133238740   106219802624
```

Free space before the deletions was 77,097,857,024 bytes. The readings after each deletion
were taken after `sync`; btrfs accounting settled between readings, and the final value
above is the one from before the downloads below began. The files kept are D21's second
shard, `Qwen4-35B-A3B-UD-Q4_K_XL-00002-of-00002.gguf` (the IQ4_NL table, 11,520,258,240
bytes), and Ornith's `models/Ornith-1.5-35B-Q4_K_M.gguf` (21,713,463,040 bytes), untouched.

## 2. Models, image and dataset

C2 and C6 are the fourth downloads approved by E-047. Each was downloaded once into the main
checkout with T-230's download function, checked against T-230's pin, and paired with the
D21 IQ4_NL table as its second shard by a symlink, as T-230 did:

```text
C2  ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF revision 5ad37d0645bfce69cab202c1077fad1243e25bed
    Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf  15537914144 bytes
    sha256 6c9edd5ee7913f23bb57160408b0f9c7acf9d92354b84dcaba7bdbc0a0e5b033
C6  unsloth/Qwen4-35B-A3B-GGUF revision 3260a77d6f04ad2a5b227b1915b6a1d148140fad
    UD-IQ3_XXS/Qwen4-35B-A3B-UD-IQ3_XXS-00001-of-00002.gguf  17214963808 bytes
    sha256 baf836c679dd4613b4a91948a70e9aa7ca7ce4f5195083f9e46b60b6c0cd9f30
```

Free space after C2 was 84,036,022,272 bytes and after C6 53,295,718,400 bytes, both above
the 30 GB floor.

The evaluation image is pinned by tag and digest:

```text
bigcodebench/bigcodebench-evaluate:v0.2.4
sha256:a3cd34ec3840a49d6b7afb240f4bdd47c350bc5991043fd0a91773830f7cd405
unpacked size 24754480645 bytes
```

The dataset is the official BigCodeBench-Hard release that the v0.2.4 package loads
(`BIGCODEBENCH_VERSION = "v0.1.4"` in `bigcodebench/data/bigcodebench.py`):

```text
bigcode/bigcodebench-hard  split v0.1.4  revision 298d2cc7b96612e15e47313c3603ee124cee0c1f
v0.1.4-00000-of-00001.parquet  551905 bytes  148 rows
sha256 73a4270b43feb81abefad7bb1b592937c768ea45c3263bedc1cabd30a9a6ce79
licence Apache-2.0
```

The licence is the project's Apache-2.0 `LICENSE` on GitHub; the Hugging Face dataset card
states no separate licence. The row count is 148, the number the project's BigCodeBench-Hard
announcement gives, so no count escalation is needed.

## 3. MTP head check

The check applied T-206's tool, method and match criterion (`docs/recon/step2/head-check.md`)
to the MTP layer (blk.40) of each file: the same 27 non-expert tensors, the same per-type
thresholds, the same positive control (`blk.3.attn_output.weight` of the file under test
against the official layer 3 output projection), and the cached official tensors of T-206's
range reads. No new range bytes were fetched; the cache holds 123,577,656 bytes, under the
1 GB limit. The control lines and the verdicts:

```text
C2  CONTROL PASS cos=0.9989 relerr=0.0462 type=Q5_K
    all 27 compared tensors PASS
C6  CONTROL PASS cos=1.0000 relerr=0.0074 type=Q8_0
    all 27 compared tensors PASS
```

The per-tensor lines are in `head-c2.txt` and `head-c6.txt` beside this document.

```text
HEAD C2: PASS
HEAD C6: PASS
```

Both MTP heads derive from Qwen's official weights, so T-237 runs both models with MTP on at
depth 1 with the model's own built-in head.

## 4. Ground truth and excluded tasks

The image's ground-truth check ran with `--network none` and the repo's container limits, on
the hard subset and instruct split (`--check_gt_only`). Its pass rate was 0.966 over the 148
tasks. The five tasks whose reference solution fails in this offline environment are excluded
for both models, fixed before any model output exists:

```text
BigCodeBench/101   test_basic_functionality: remote CSV via pandas read_csv;
                   URLError [Errno -3] Temporary failure in name resolution
BigCodeBench/177   test_case_sensitive_handling: nltk punkt resource missing;
                   LookupError Resource punkt not found (download blocked offline)
BigCodeBench/590   test_dynamic_comparison: urllib fetch of en.wikibooks.org;
                   URLError [Errno -3] Temporary failure in name resolution
BigCodeBench/655   complete_prompt runs nltk.download('stopwords'); stopwords corpus
                   missing offline (LookupError)
BigCodeBench/1012  test_successful_download_and_extraction: requests fetch of
                   drive.google.com; NameResolutionError, failed to resolve
```

Fourteen of the excluded tasks would be needed to reach the escalation limit of 15; five is
below it. The kept tasks number 143, in 15 blocks of 10 except the last, which holds 3. The
schedule file is `data/bench/probe/step2/quant/h2h/schedule.json`, written before any GPU
use:

```text
143 kept tasks, 15 blocks, 30 runs (each block run by both models)
even blocks C2 then C6, odd blocks C6 then C2: C2, C6, C6, C2, C2, C6, ...
seed = 20261210 + the kept task's index, the same for both models
```

## 5. Harness

`tools/quant_study/bcb.py` builds one chat request per task from `instruct_prompt` exactly,
with reasoning effort high, D21's thinking-mode sampling, `max_tokens` 32768 and the task's
seed; it saves the raw reply, reasoning text, finish reason, token counts, timings and
response code per configuration and task under `data/bench/cache/quant/h2h/`, and skips
finished configuration-task pairs on a rerun. Its evaluation path runs the image's own
`sanitize` (with the instruct split's calibration) and `evaluate` entry points with
`--network none`, and maps each task to pass or one of the five failure types. The tests in
`tests/test_quant_study.py` cover request building, the seed rule, the schedule, the result
mapping and resume.