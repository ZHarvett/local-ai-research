# PLAN-ADDED — cards appended by sessions

### T-229 — Tier B: baseline-failing tests, R31 sub-check reasons and a 160-candidate limit
id: T-229
title: Tier B: baseline-failing tests, R31 sub-check reasons and a 160-candidate limit
phase: P1
depends_on: T-208
lane: 3
lane_reason: It changes only Tier B modules, their tests and two Tier B documents, then resumes the detached job from a fresh copy of its code; the job needs no GPU, holds no kit lock and sleeps whenever GPU work runs.
resources: light
files_read: src/smallbench/tierb/, src/smallbench/commands/tierb.py, src/smallbench/images/, data/bench/cache/tierb-job/, docs/bench/step2/tierb-method.md, docs/recon/step2/tierb-job.txt, scripts/run-detached.sh
files_write: src/smallbench/tierb/, tests/bench/test_tierb.py, docs/bench/step2/tierb-method.md, docs/recon/step2/tierb-job.txt
gates: none
review: post
preconditions:
  - cmd: uv run python -m smallbench tierb status | grep -qE '^TIERB COMPLETE processed=60 validated=10 rejected=50 '
    expect: exit_code 0
steps:
  - S1: Change src/smallbench/tierb/job.py under E-043. (a) A test counts towards a candidate's failing tests only if it passed in the baseline run that prepare records (job.py:419-424) and fails after the mutation (job.py:541); tests that already fail at baseline are left out of FAIL_TO_PASS and PASS_TO_PASS and listed in the candidate's record as `baseline_failing`. (b) A candidate rejected by R31 records the sub-check that failed, as the reason `r31-failed-<letter>` (for example r31-failed-h). (c) CANDIDATE_LIMIT becomes 160 (job.py:42). The target of 20 validated, the 10-validated minimum, PER_REPO_ATTEMPTS, the seed-20261208 order, the 10-minute limits, the check for GPU work and every R31 check stay as they are, and a processed candidate is never processed again. Then check the 10 validated candidates: their FAIL_TO_PASS and PASS_TO_PASS lists must come out identical under rule (a), from their stored results if the records hold the baseline statuses, otherwise by running each one's baseline test command once more under the job's limits; if any list differs, stop and escalate with the lists. (redo-safe)
  - S2: Tests in tests/bench/test_tierb.py with fake docker: a test failing at baseline is left out of both lists and listed as baseline_failing; a candidate whose only failing tests already failed at baseline is rejected as no-failing-tests; an R31 rejection carries its letter; the limit of 160; a resumed job that has processed 60 candidates continues with the 61st in the seed order and never processes an earlier one again; COMPLETE with reason target at 20 validated. Update docs/bench/step2/tierb-method.md (the baseline rule, the reason format and the limit, each marked "changed under E-043"). Run the new tests, Step 1's tests in tests/bench, the test-file check of rule 2, ruff and ruff format --check, and commit. (redo-safe)
  - S3: Export the commit S2 made as T-208 S5 did (`git archive` into /mnt/data/local-ai-research/data/bench/cache/tierb-job/code/, replacing the copy there) and resume the job from that copy, detached through scripts/run-detached.sh, with the command T-208 S5 used. Append to docs/recon/step2/tierb-job.txt the line `resumed under E-043`, then the line `commit <the 40-character commit id>`, the job id, its log path and the start time. Wait 10 minutes, then check `uv run python -m smallbench tierb status` and the job log once: pass if heartbeat.txt is at most 3 minutes old and the status is COMPLETE, or RUNNING with processed above 60, or RUNNING with processed 60 while the log shows the job asleep for GPU work. Commit docs/recon/step2/tierb-job.txt. Write no progress-log entry (rule 6). Do not wait for the job to finish: T-220 records its final status. (not redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/bench/test_tierb.py tests/bench -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: uv run python -m smallbench tierb status | grep -cE '^TIERB (RUNNING|COMPLETE) processed=[0-9]+ validated=[0-9]+ rejected=[0-9]+ reason=[A-Za-z0-9_-]+$'
    expect: stdout_regex ^1$
  - cmd: uv run ruff check src/smallbench tests/bench && uv run ruff format --check src/smallbench tests/bench && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench)
    expect: exit_code 0
  - cmd: grep -q '^resumed under E-043$' docs/recon/step2/tierb-job.txt && test "$(grep -cE '^commit [0-9a-f]{40}$' docs/recon/step2/tierb-job.txt)" -eq 2 && test -z "$(git status --porcelain -- data)"
    expect: exit_code 0
  - expect: manual "The baseline rule, the reason format and the limit are the only behaviour changes; the 10 earlier validated candidates' lists are unchanged; no processed candidate is processed again; the job runs from a fresh fixed copy of the new commit; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/tierb-method.md, docs/recon/step2/tierb-job.txt, tests/bench/test_tierb.py
estimate: 90m
decision_rights:
  - may: the internals of the baseline rule and of the reason field
  - must_escalate: an earlier validated candidate whose lists change; any need to process a processed candidate again; a heartbeat older than 3 minutes at S3's check; any change beyond (a) to (c)

### T-230 — Quant study, layer 1: speed, memory, closeness to UD-Q4_K_XL and CRUXEval-O (not evidence)
id: T-230
title: Quant study, layer 1: speed, memory, closeness to UD-Q4_K_XL and CRUXEval-O (not evidence)
phase: P1
depends_on: T-228, T-213
lane: 1
resources: gpu
files_read: docs/recon/T-202.md, docs/recon/step2/first-light.md, docs/recon/step2/scouting.md, docs/recon/step2/model.md, configs/bench/step2/model.toml, configs/bench/step2/budget.toml, data/bench/runs/s2-scout/, data/bench/transcripts/s2-scout/, data/bench/cache/scratch/, scripts/run-detached.sh
files_write: configs/bench/step2/budget.toml, tools/quant_study/, tests/test_quant_study.py, docs/recon/step2/quant-study.md, data/bench/probe/step2/quant/, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: Quant study, layer 1 (about 5 to 7 hours of GPU use spread over about a day, with about 105 GB of downloads in between; nothing here is evidence). Light use of the PC and Sunshine are fine; avoid games and big compiles while GPU work runs. Reply go when the PC can be used this way.
review: none
preconditions:
  - cmd: test -f docs/recon/step2/first-light.md && ! pgrep -x llama-server && test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 50
    expect: exit_code 0
steps:
  - S1: Budget and pins, under E-043. Add `quant = 24.0` to the uncounted caps in configs/bench/step2/budget.toml and confirm that `uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl` prints `KIND quant hours=0.00 cap=24.00`. With the Hugging Face API only (no download), read the current revision and each file's size and SHA-256 (LFS oid) for: ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF, the first shard of IQ3_XXS, of IQ3_S and of Q2_K_XL, and ngram/'s Q8_0 file; unsloth/Qwen4-35B-A3B-GGUF, the first shard of UD-IQ3_XXS and of UD-Q3_K_XL, and the engram shard of each. Record them in docs/recon/step2/quant-study.md with the time of reading, whether each UD engram shard's SHA-256 equals the IQ4_NL engram shard of the D21 files on disk, and what ISTA's model card says about its MTP layer and the 7 December 2026 update. Commit. (redo-safe)
  - S2: Tools in tools/quant_study/, using the standard library and packages the repo already locks (no new dependency), with tests in tests/test_quant_study.py. (a) Corpus: from the proxy logs of T-213's two s2-scout runs, the last main request of each run, rendered by the running baseline server's /apply-template and cut by /tokenize to its first 16,384 tokens (if a rendered request is shorter, its run's replies are appended in order until 16,384); the two pieces together are the corpus, saved to data/bench/cache/quant/corpus.txt (gitignored: transcripts are never published) with its SHA-256 and length recorded. (b) KLD: the scout build's llama-perplexity, context 4,096. The baseline writes --kl-divergence-base to data/bench/cache/quant/base.kld; each other configuration runs --kl-divergence against it. Parse the mean KLD, the 99.0% KLD, the top-token agreement ("Same top p") and the perplexity ratio from the tool's summary. Before writing base.kld, estimate its size (vocabulary × scored tokens × 2 bytes); if free space on /mnt/data would fall below 30 GB, shorten the corpus by whole 4,096-token chunks and record that. (c) CRUXEval-O: the 800 output-prediction items of CRUXEval, from the authors' repository or dataset page if its licence is permissive, pinned by URL and SHA-256 in data/bench/cache/quant/, with the repository's direct output-prediction prompt (recorded by file and line). Each item is one chat request with reasoning effort off, temperature 0 and max_tokens 512. The answer is extracted as that prompt specifies and is correct if ast.literal_eval of it equals ast.literal_eval of the expected output; anything that does not parse is wrong. If the server rejects effort off with temperature 0, every configuration uses the model card's non-thinking sampling instead, and that is recorded. Per-item results (item id and correct or not, no item text) go to data/bench/probe/step2/quant/<config>-crux.jsonl. (d) The report table of S4. Tests on fixtures: answer extraction and scoring, including answers that do not parse; the KLD summary parser on a captured llama-perplexity output; the same inputs give a corpus with the same SHA-256; the size check. Run the tests, ruff and ruff format --check, and commit. (redo-safe)
  - S3: Measure these configurations in this order, each GPU use with the pre-flight checks and ledger kind quant: C1, the D21 baseline UD-Q4_K_XL with its own IQ4_NL engram; C2, GSQ-RCO IQ3_XXS with that IQ4_NL engram; C3, GSQ-RCO IQ3_XXS with ISTA's ngram/ Q8_0 file; C4, GSQ-RCO IQ3_S with the IQ4_NL engram; C5, GSQ-RCO Q2_K_XL with the IQ4_NL engram; C6, UD-IQ3_XXS with the IQ4_NL engram; C7, UD-Q3_K_XL with the IQ4_NL engram. A trunk is paired with its engram file as its model card says (a symlink named as the build's second shard, or --ple). If a trunk will not load with the IQ4_NL engram on disk, use that quant's own engram shard or Unsloth's standalone engram/IQ4_NL file (one download), and record it. Every configuration uses the scout build and the server settings of first light's scratch config (context 65,536, one slot, all experts on the CPU with the expert cache, batch and ubatch 4,096, f16 KV, the same engram placement), MTP at depth 1 with the configuration's own built-in head, and the D21 sampling. Only the model files, the engram file and the expert cache differ. Expert cache: start at 12,288 MiB and lower in 1,024 MiB steps until the server starts and at least 512 MiB of VRAM stays free after the warm-up; record each attempt; a configuration that does not start at 4,096 MiB is recorded as "does not fit" and skipped. For each configuration: download its files (S1's pins, SHA-256 checked, each file at most twice; free space on /mnt/data never below 30 GB after a download); then (i) speed: one warm-up and 5 requests of first light's 32K prompt at reasoning effort high, max_tokens 1,024, `cache_prompt: false`, recording the decode median (timings.predicted_per_second), the prefill median and the MTP draft acceptance, then 3 more requests with MTP off and their decode median; (ii) memory: peak VRAM and minimum free VRAM at 2 Hz, the server's RSS after the speed requests, its major page faults and swap growth over them, and its load time; (iii) KLD against C1 (C1 builds the corpus and writes base.kld first); (iv) CRUXEval-O. Stop the server. Delete the configuration's downloaded files; C1's files and the IQ4_NL engram stay, and the Q8_0 ngram file is deleted after C3. Raw results go under data/bench/probe/step2/quant/. (redo-safe)
  - S4: Write docs/recon/step2/quant-study.md, whose first line is "Quant study on the scout build; not evidence", with a sources line. Include: the pins; the corpus SHA-256 and length; the CRUXEval file, licence and prompt. Then one table with a row per configuration: its files and size on disk; expert cache; decode median with MTP on and off; prefill median; draft acceptance; minimum free VRAM; RSS; page faults; swap growth; load time; mean KLD, 99.0% KLD, top-token agreement and perplexity ratio against C1; CRUXEval-O accuracy, and against C1 the number of items only it got right and only C1 got right; and minutes per 100,000 generated tokens at its decode median (derived). Then a section "Published figures": Unsloth's Qwen4 GGUF table rows for UD-Q4_K_XL, UD-IQ3_XXS and UD-Q3_K_XL, and ISTA-DASLab's model-card table, each with its URL and the date read, in the form tools/check_doc_numbers.py accepts for figures read from a web page (as docs/recon/step2/model.md does), and labelled "published by the quantizer; not comparable across publishers". Then a section "Notes for the choice", facts only and no recommendation: each configuration's decode median as a ratio to C1's, and anything unusual. Then GPU hours by kind. Commit and append the progress-log entry. Do not choose finalists. (redo-safe)
acceptance:
  - cmd: head -n 1 docs/recon/step2/quant-study.md | grep -q 'not evidence' && uv run python tools/check_doc_numbers.py docs/recon/step2/quant-study.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl | grep -qE '^KIND quant hours=(([0-9]|1[0-9]|2[0-3])\.[0-9]{2}|24\.00) cap=24\.00$'
    expect: exit_code 0
  - cmd: uv run pytest -q tests/test_quant_study.py && uv run ruff check tools/quant_study tests/test_quant_study.py && uv run ruff format --check tools/quant_study tests/test_quant_study.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 30 && git diff --quiet HEAD -- configs/bench/step2/model.toml configs/bench/step2/server/qwen4-64k.toml
    expect: exit_code 0
  - expect: manual "Every configuration ran on the same build with the same settings except its model files, engram file and expert cache; the expert-cache rule was applied identically; the corpus and the CRUXEval items and prompt are identical for all; published figures are labelled by source; no recommendation is made; every non-baseline model file was deleted; D21's files and configs are unchanged; every acceptance item has a test or a recorded check."
evidence: docs/recon/step2/quant-study.md, tests/test_quant_study.py
estimate: 540m
decision_rights:
  - may: the order of downloads and overlapping a download with measurements; the corpus length under S2's size rule; the KLD runs' placement flags, the same for every configuration; the standalone or own engram file under S3; recording a configuration as "does not fit"
  - must_escalate: the quant cap reached; any download not named in E-043's rule 4; free space on /mnt/data below 30 GB; a CRUXEval licence that is not permissive; a crash that repeats on the same configuration; any change to D21's model files or to configs/bench/step2/model.toml or configs/bench/step2/server/qwen4-64k.toml

### T-231 — Quant study, layer 2: the dev tasks on the baseline and Zack's finalists (not evidence)
id: T-231
title: Quant study, layer 2: the dev tasks on the baseline and Zack's finalists (not evidence)
phase: P1
depends_on: T-230
lane: 1
resources: gpu
files_read: docs/recon/step2/quant-study.md, docs/recon/step2/scouting.md, data/bench/sets/dev.json, src/smallbench/step2/loader.py, data/bench/cache/scratch/, scripts/run-detached.sh
files_write: data/bench/sets/quant1.json, data/bench/sets/quant2.json, data/bench/sets/quant3.json, data/bench/runs/s2-quant1/, data/bench/runs/s2-quant2/, data/bench/runs/s2-quant3/, data/bench/transcripts/s2-quant1/, data/bench/transcripts/s2-quant2/, data/bench/transcripts/s2-quant3/, data/bench/probe/step2/quant/, docs/recon/step2/quant-study.md, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: Quant study, layer 2 (about 4 to 5 hours of GPU use per model, run continuously; not evidence). Read the table in docs/recon/step2/quant-study.md, or bring it to the planning chat, then reply go followed by up to two configuration names from it, for example: go — C2 C6. Reply go — none to skip layer 2. Light use of the PC and Sunshine are fine; avoid games and big compiles.
review: none
preconditions:
  - cmd: test -f docs/recon/step2/quant-study.md && ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Read the configuration names in Zack's go (at most two, each a row of the study's table that is not "does not fit"). With "none", add the section `## Layer 2` saying "Skipped (Zack)" to docs/recon/step2/quant-study.md, commit, and end with no GPU use. Otherwise create data/bench/sets/quant1.json for C1 and quant2.json (and quant3.json) for the chosen configurations in the order Zack named them. Each is a copy of data/bench/sets/dev.json made and checked by E-041's rules 1 and 2, with s2-quant1 to s2-quant3 in place of s2-scout, s2-recon and s2-probe. Commit as `T-231: set manifests for the quant study campaigns`. Download the chosen configurations' files again (their second permitted download), check their SHA-256 against T-230's pins, and keep free space on /mnt/data at 30 GB or more. (redo-safe)
  - S2: For C1, then each chosen configuration, make a scratch server config and arms file in data/bench/cache/scratch/ from T-213's scouting copies (recreated the same way if gone), changing only the model files, the engram file and T-230's expert cache for that configuration (arm B: pass-through proxy, effort high). Run the 10 dev tasks once each in data/bench/sets/dev.json's order with `step2 run-unit --campaign s2-quant<N> --kind quant --cap-minutes 30 --arms <that arms file>`, from a detached loop through scripts/run-detached.sh polled by this session, each GPU use with the pre-flight checks. A run that ends with an infrastructure error is run once more, and that is recorded. If the next run could pass the quant cap, stop and escalate. (redo-safe)
  - S3: Add the section `## Layer 2` to docs/recon/step2/quant-study.md, with a sources line. For each configuration: resolved runs out of 10; per task, resolved or not, agent time and generated tokens, side by side with C1; total and median agent time; median generated tokens per run; decode tokens per second over all its main requests (the sum of predicted_n over the sum of predicted_ms); runs ended by the cap; replies that reached the response limit; tool-call parse errors, template errors and non-200 responses; compaction events. State that 10 tasks run once each can show only large differences. Make no recommendation. Delete the chosen configurations' files. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: grep -q '^## Layer 2' docs/recon/step2/quant-study.md && uv run python tools/check_doc_numbers.py docs/recon/step2/quant-study.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl | grep -qE '^KIND quant hours=(([0-9]|1[0-9]|2[0-3])\.[0-9]{2}|24\.00) cap=24\.00$' && ! pgrep -x llama-server
    expect: exit_code 0
  - cmd: test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 30 && git diff --quiet step-1-final -- data/bench/sets/dev.json data/bench/sets/milestone.json data/bench/sets/reserved.json && git diff --quiet HEAD -- configs/bench/step2/model.toml configs/bench/step2/server/qwen4-64k.toml
    expect: exit_code 0
  - expect: manual "Every configuration ran the same 10 tasks once each, in the same order, with the same arm, cap and build; only the model files, engram file and expert cache differed; the set manifests are dev.json copies checked by E-041's rule 2; no recommendation is made; the chosen configurations' files were deleted afterwards."
evidence: docs/recon/step2/quant-study.md
estimate: 900m
decision_rights:
  - may: the loop's mechanics; one re-run of a run that ended with an infrastructure error
  - must_escalate: the quant cap reached; a configuration error (R27) in a run; free space on /mnt/data below 30 GB; any change to D21's model files or to configs/bench/step2/model.toml or configs/bench/step2/server/qwen4-64k.toml

### T-232 — Quant study controls: does our setup compute the models correctly? (not evidence)
id: T-232
title: Quant study controls: does our setup compute the models correctly? (not evidence)
phase: P1
depends_on: T-231
lane: 1
resources: gpu
files_read: docs/recon/step2/quant-study.md, data/bench/cache/quant/, data/bench/probe/step2/quant/, tools/quant_study/, configs/bench/step2/model.toml, third_party/llama.cpp-scout-b13085/
files_write: tools/quant_study/, tests/test_quant_study.py, docs/recon/step2/quant-controls.md, data/bench/probe/step2/quant/, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: Quant study controls (about 2 hours of GPU use with about 34 GB of downloads; not evidence). Light use of the PC and Sunshine are fine; avoid games and big compiles. Reply go when the PC can be used this way.
review: none
preconditions:
  - cmd: test -f data/bench/cache/quant/base.kld && test -f data/bench/cache/quant/corpus.txt && ! pgrep -x llama-server && test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 50
    expect: exit_code 0
steps:
  - S1: Read-only preparation, under E-044. (a) From the GGUF metadata, diff ISTA's embedded chat template against UD-Q4_K_XL's and record the differing lines in docs/recon/step2/quant-controls.md, with which template the T-230 and T-231 servers used for each configuration (embedded or a template file). (b) Search llama.cpp's issues and pull requests, open and closed, for reports of wrong or degraded output with Qwen4 together with any of --cpu-moe or -cmoe, --n-cpu-moe, --moe-cache-mib, --lazy-mode, per-layer embeddings or large ubatches; record each link, its state and its date. (c) Build data/bench/cache/quant/code.txt: the scout tree's C and C++ source files in sorted path order as plain text with no chat markers, cut to 16,384 tokens with the scout build's llama-tokenize; record its SHA-256. Commit. (redo-safe)
  - S2: Controls with the scout build's llama-perplexity, -c 4096 and --chunks 4 on every run, each GPU use with the pre-flight checks and ledger kind quant. The study path means T-230's flags exactly: -ngl 99 -cmoe --moe-cache-mib <that configuration's cache> -ot per_layer_token_embd.weight=CPU --lazy-mode on -fa on -ctk f16 -ctv f16 -b 4096 -ub 4096. Run, in this order: (1) positive control: C1 on the study path with --kl-divergence against data/bench/cache/quant/base.kld; (2) C1 on corpus.txt, perplexity only: the study path, then with one change each: (a) -b 512 -ub 512, (b) --moe-cache-mib 0, (c) --lazy-mode off, (d) -fa off, (e) CPU only (-ngl 0, with no -cmoe and no expert cache, -b 512 -ub 512); (3) C1 on code.txt, on the study path and CPU only; (4) C5 (GSQ Q2_K_XL first shard, its second download, SHA-256 checked against T-230's pin, with the IQ4_NL engram on disk as in T-230) on corpus.txt and code.txt: the study path, fully on the GPU (-ngl 99 with no -cmoe and no expert cache, -b 512 -ub 512; recorded as "does not fit" if it will not start), and CPU only; then delete C5's file; (5) C7 (UD-Q3_K_XL first shard, its second download, checked the same way) on corpus.txt and code.txt: the study path and CPU only; then delete C7's file. Keep free space on /mnt/data at 30 GB or more. For every run record: model, path, text, chunks, PPL with its ± value, run time and the log's warning and error lines; for (1) also the mean KLD, the top-token agreement and the PPL ratio. Raw logs go under data/bench/probe/step2/quant/controls/. (redo-safe)
  - S3: Write docs/recon/step2/quant-controls.md, whose first line is "Quant study controls; not evidence", with a sources line. Include S1's findings, then one table with a row per run. Then a section "What the controls show", facts only and no recommendation: (i) whether the positive control passed (mean KLD below 0.001 and a PPL ratio from 0.995 to 1.005); (ii) for each model and text, every path's PPL as a percentage difference from its CPU-only PPL; (iii) on the CPU-only path, the PPL order of C1, C7 and C5 on corpus.txt and on code.txt. End with exactly one line: `Result: path CONSISTENT` if every path's PPL is within 2% of the same model's CPU-only PPL on the same text, otherwise `Result: path DIFFERS ` followed by the model:path pairs that are not. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: head -n 1 docs/recon/step2/quant-controls.md | grep -q 'not evidence' && uv run python tools/check_doc_numbers.py docs/recon/step2/quant-controls.md && grep -qE '^Result: path (CONSISTENT|DIFFERS .+)$' docs/recon/step2/quant-controls.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl | grep -qE '^KIND quant hours=(([0-9]|1[0-9]|2[0-3])\.[0-9]{2}|24\.00) cap=24\.00$'
    expect: exit_code 0
  - cmd: uv run pytest -q tests/test_quant_study.py && uv run ruff check tools/quant_study tests/test_quant_study.py && uv run ruff format --check tools/quant_study tests/test_quant_study.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 30 && git diff --quiet HEAD -- configs/bench/step2/model.toml configs/bench/step2/server/qwen4-64k.toml
    expect: exit_code 0
  - expect: manual "Every control used the same build, text and chunks for a given comparison and changed only the named setting; the positive control was run; C5's and C7's files were deleted afterwards; no recommendation is made; D21's files and configs are unchanged; every acceptance item has a test or a recorded check."
evidence: docs/recon/step2/quant-controls.md
estimate: 180m
decision_rights:
  - may: the order of runs within a step; recording a run as "does not fit" or "did not start" with its log; shortening code.txt if the source tree has fewer tokens
  - must_escalate: the quant cap reached; any download not named in S2; free space on /mnt/data below 30 GB; any change to D21's model files or to configs/bench/step2/model.toml or configs/bench/step2/server/qwen4-64k.toml

### T-233 — Step 2 run logs: the campaign in the directory name, and the stray stub record
id: T-233
title: Step 2 run logs: the campaign in the directory name, and the stray stub record
phase: P1
depends_on: T-231
lane: 2
lane_reason: It changes only the code that names a Step 2 run's log directory, a new test file and one protocol document, and handles one stray record; it needs no GPU and touches no file another lane writes.
resources: light
files_read: src/smallbench/step2/, scripts/, docs/bench/step2/run-protocol.md, data/bench/runs/stub/, tests/bench/test_endpoint.py
files_write: src/smallbench/step2/, scripts/, tests/test_step2_runlog.py, docs/bench/step2/run-protocol.md, data/bench/runs/stub/
gates: none
review: post
preconditions:
  - cmd: test -f data/bench/runs/stub/pandas-dev__pandas-64104__S__15__a1.json
    expect: exit_code 0
steps:
  - S1: Under E-044, find where a Step 2 run's log directory name is built (data/logs/step2-<task>__<arm>__<index>__a<attempt>) and put the campaign in it, as data/logs/step2-<campaign>__<task>__<arm>__<index>__a<attempt>, everywhere that name is built or read (the launcher, the runner, the health check, the watchdog and any report code). Existing directories are not renamed or moved, and code that reads an earlier run's logs falls back to the old name when the new one does not exist. A launch still fails when its directory already exists. (redo-safe)
  - S2: New tests in tests/test_step2_runlog.py: two campaigns with the same task, arm, index and attempt get different directories; an old-name directory is still found; an existing directory still makes the launch fail. Update docs/bench/step2/run-protocol.md. Run the new tests, the Step 2 tests, Step 1's tests in tests/bench, ruff and ruff format --check, and commit. (redo-safe)
  - S3: The stray record data/bench/runs/stub/pandas-dev__pandas-64104__S__15__a1.json, written by the docker-marked Step 1 test tests/bench/test_endpoint.py::test_dsh_on_the_spike_task_against_the_stub: if `git ls-files data/bench/runs/stub/` lists earlier records, commit this one alone with the message `stub record from a docker-marked test run (tests/bench/test_endpoint.py)`; otherwise move it to data/bench/cache/stray/ (gitignored) and say so in the commit message of S2 or a separate commit. Do not change tests/bench/test_endpoint.py. Append the progress-log entry. (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/test_step2_runlog.py && uv run pytest -q tests/bench -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench tests && uv run ruff format --check src/smallbench tests && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench)
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- data/bench/runs)" && grep -q 'T-233' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "Only the log directory's name changed, with a fallback for old names; no existing directory was moved; the stray record was committed as earlier stub records were, or moved to the cache; no Step 1 test file changed; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/run-protocol.md, tests/test_step2_runlog.py
estimate: 60m
decision_rights:
  - may: where the fallback lives; the commit layout
  - must_escalate: any change to how runs are recorded beyond the log directory's name; a Step 1 test file that would need changing

### T-234 — Step 2 run logs: the campaign in the directory name (replaces T-233)
id: T-234
title: Step 2 run logs: the campaign in the directory name (replaces T-233)
phase: P1
depends_on: T-231
lane: 2
lane_reason: It changes only the code that names a Step 2 run's log directory, a new test file and one protocol document; it needs no GPU and touches no file another lane writes.
resources: light
files_read: src/smallbench/step2/, scripts/, docs/bench/step2/run-protocol.md
files_write: src/smallbench/step2/, scripts/, tests/test_step2_runlog.py, docs/bench/step2/run-protocol.md
gates: none
review: post
preconditions:
  - cmd: test -d src/smallbench/step2 && ! git ls-files --error-unmatch tests/test_step2_runlog.py >/dev/null 2>&1
    expect: exit_code 0
steps:
  - S1: Under E-044 and E-045, find where a Step 2 run's log directory name is built (data/logs/step2-<task>__<arm>__<index>__a<attempt>) and put the campaign in it, as data/logs/step2-<campaign>__<task>__<arm>__<index>__a<attempt>, everywhere that name is built or read (the launcher, the runner, the health check, the watchdog and any report code). Existing directories are not renamed or moved, and code that reads an earlier run's logs falls back to the old name when the new one does not exist. A launch still fails when its directory already exists. (redo-safe)
  - S2: New tests in tests/test_step2_runlog.py: two campaigns with the same task, arm, index and attempt get different directories; an old-name directory is still found; an existing directory still makes the launch fail. Update docs/bench/step2/run-protocol.md. Run the new tests, the Step 2 tests, Step 1's tests in tests/bench, ruff and ruff format --check, and commit. (redo-safe)
  - S3: Append the progress-log entry, noting that T-234 replaces T-233 under E-045 and that the stray stub record was committed in the main checkout under E-045's rule 1. (redo-safe)
acceptance:
  - cmd: uv run pytest -q tests/test_step2_runlog.py && uv run pytest -q tests/bench -m "not gpu and not docker"
    expect: exit_code 0
  - cmd: uv run ruff check src/smallbench tests && uv run ruff format --check src/smallbench tests && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench)
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- data/bench/runs)" && grep -q 'T-234' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "Only the log directory's name changed, with a fallback for old names; no existing directory was moved; no Step 1 test file changed; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/run-protocol.md, tests/test_step2_runlog.py
estimate: 60m
decision_rights:
  - may: where the fallback lives; the commit layout
  - must_escalate: any change to how runs are recorded beyond the log directory's name; a Step 1 test file that would need changing

### T-235 — Quant study: clean closeness of C2 and C6 to UD-Q4_K_XL (not evidence)
id: T-235
title: Quant study: clean closeness of C2 and C6 to UD-Q4_K_XL (not evidence)
phase: P1
depends_on: T-232
lane: 1
resources: gpu
files_read: docs/recon/step2/quant-study.md, docs/recon/step2/quant-controls.md, data/bench/cache/quant/, data/bench/probe/step2/quant/, tools/quant_study/
files_write: tools/quant_study/, tests/test_quant_study.py, docs/recon/step2/quant-clean.md, data/bench/probe/step2/quant/, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: Clean closeness measurement for C2 and C6 (under an hour of GPU use, with about 33 GB of downloads; not evidence). Light use of the PC and Sunshine are fine; avoid games and big compiles. Reply go when the PC can be used this way.
review: none
preconditions:
  - cmd: test -f data/bench/cache/quant/code.txt && test -f data/bench/cache/quant/corpus.txt && ! pgrep -x llama-server && test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 50
    expect: exit_code 0
steps:
  - S1: Texts, under E-046. (a) code32.txt: the same scout source files in the same order as T-232's code.txt, cut to 32,768 tokens with the scout build's libllama tokenizer. (b) agent.txt: corpus.txt with every literal special-token marker removed (every substring matching the regular expression `<\|[A-Za-z0-9_]+\|>`) and nothing else changed, then cut the same way to 32,768 tokens, or to all of it if shorter (recorded). Save both in data/bench/cache/quant/, and record their SHA-256 and token counts in docs/recon/step2/quant-clean.md. Delete data/bench/cache/quant/base.kld (T-230's base file, no longer used). Commit. (redo-safe)
  - S2: Runs with the scout build's llama-perplexity on T-230's study path (T-232 found it agrees with the CPU-only path), -c 4096 and --chunks 8 on every run, each GPU use with the pre-flight checks and ledger kind quant. (1) C1 on each text with --save-all-logits to data/bench/cache/quant/base-code32.kld and base-agent.kld, recording its PPL from the run's final estimate. (2) C2 (ISTA IQ3_XXS first shard, its third download, SHA-256 checked against T-230's pin, with the IQ4_NL engram on disk as in T-230): --kl-divergence against each base file; then delete the file. (3) C6 (UD-IQ3_XXS first shard, its third download, checked the same way, with the IQ4_NL engram on disk): the same; then delete the file. Download one model at a time and keep free space on /mnt/data at 30 GB or more; if the two base files would break that, use --chunks 4 for every run of both texts and record it. Record for every run: PPL(Q) with its ± value, mean KLD, 99.0% KLD, top-token agreement and the log's warning and error lines. Raw logs go under data/bench/probe/step2/quant/clean/. (redo-safe)
  - S3: Write docs/recon/step2/quant-clean.md, whose first line is "Quant study, clean closeness to UD-Q4_K_XL; not evidence", with a sources line. Include S1's texts, then one table per text with a row for C1, C2 and C6: PPL with its ± value; PPL ratio to C1, computed as the run's PPL(Q) divided by C1's own PPL from its --save-all-logits run (not the KLD mode's recomputed base PPL, which ran about 0.6% low in T-230 and T-232); mean KLD; 99.0% KLD; and top-token agreement. Beside them, T-230's decode medians with MTP on, and T-231's decode tokens per second, for C1, C2 and C6 as ratios to C1. Then Unsloth's published KLD and top-1 figures for UD-Q4_K_XL and UD-IQ3_XXS, with the URL and the date read, in the form tools/check_doc_numbers.py accepts for figures read from a web page, labelled "published by the quantizer". Facts only, no recommendation. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: head -n 1 docs/recon/step2/quant-clean.md | grep -q 'not evidence' && uv run python tools/check_doc_numbers.py docs/recon/step2/quant-clean.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl | grep -qE '^KIND quant hours=(([0-9]|1[0-9]|2[0-3])\.[0-9]{2}|24\.00) cap=24\.00$'
    expect: exit_code 0
  - cmd: uv run pytest -q tests/test_quant_study.py && uv run ruff check tools/quant_study tests/test_quant_study.py && uv run ruff format --check tools/quant_study tests/test_quant_study.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 30 && git diff --quiet HEAD -- configs/bench/step2/model.toml configs/bench/step2/server/qwen4-64k.toml
    expect: exit_code 0
  - expect: manual "Both texts are free of literal special-token markers; every run used the same build, path, context and chunks; PPL ratios use C1's own PPL; the C2 and C6 files were deleted afterwards; no recommendation is made; D21's files and configs are unchanged; every acceptance item has a test or a recorded check."
evidence: docs/recon/step2/quant-clean.md
estimate: 120m
decision_rights:
  - may: the order of runs; --chunks 4 under S2's space rule; recording a run that does not start, with its log
  - must_escalate: the quant cap reached; any download not named in S2; free space on /mnt/data below 30 GB; any change to D21's model files or to configs/bench/step2/model.toml or configs/bench/step2/server/qwen4-64k.toml
