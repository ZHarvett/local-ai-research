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

### T-236 — Quant head-to-head, preparation: cleanup, downloads, MTP head check, BigCodeBench-Hard setup (no GPU)
id: T-236
title: Quant head-to-head, preparation: cleanup, downloads, MTP head check, BigCodeBench-Hard setup (no GPU)
phase: P1
depends_on: T-235
lane: 1
resources: light
files_read: configs/bench/step2/model.toml, configs/bench/step2/budget.toml, docs/recon/step2/model.md, docs/recon/step2/quant-study.md, data/bench/probe/step2/quant/pins.json, tools/, src/smallbench/, scripts/
files_write: configs/bench/step2/budget.toml, tools/quant_study/, tests/test_quant_study.py, docs/recon/step2/h2h-prep.md, data/bench/probe/step2/quant/h2h/, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: test -f docs/recon/step2/quant-clean.md && ! pgrep -x llama-server && test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 50
    expect: exit_code 0
steps:
  - S1: Budget and cleanup, under E-047, with no GPU use. Change the quant cap in configs/bench/step2/budget.toml from 24.0 to 30.0 and confirm that `uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl` prints `cap=30.00` for kind quant. Before deleting anything, search src/, scripts/ and tools/ for code that requires the D21 model files to exist (the guard, health checks, prechecks). If any does, delete none of D21's files and escalate with the file:line. Otherwise delete, in the main checkout and one file at a time (no `rm -rf`): the D21 UD-Q4_K_XL first shard (Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf), D21's separate Q8_0 MTP file, data/bench/cache/quant/base-code32.kld and data/bench/cache/quant/base-agent.kld. Keep the D21 second shard (the IQ4_NL n-gram table, which C2 and C6 use) and every Ornith file. Record each deleted path, its size and the free space before and after. Commit. (redo-safe)
  - S2: Downloads. Download C2's file (ISTA IQ3_XXS first shard, its fourth download) and C6's file (UD-IQ3_XXS first shard, its fourth download) into models/qwen4/quant-study/C2/ and C6/ in the main checkout, as T-230 did. Check each SHA-256 against T-230's pins, and pair each with the IQ4_NL table as T-230 did. Pull `bigcodebench/bigcodebench-evaluate:v0.2.4` (8.64 GB compressed) and record its digest and unpacked size. Free space on /mnt/data must stay at 30 GB or more after each download; otherwise stop and escalate. (redo-safe)
  - S3: MTP head check, on the CPU only. Apply D21's head rule to the MTP layer (blk.40) of C2's file and of C6's file exactly as T-206 applied it to the D21 file: the same tool, method and positive control, and HTTP range reads of Qwen's official weights under 1 GB in total. Record for each file one line `HEAD <C2|C6>: <PASS|FAIL|INCONCLUSIVE>` with its evidence. PASS means it derives from Qwen's official head; FAIL means it is proven otherwise. An INCONCLUSIVE result is escalated. A FAIL is recorded, and T-237 then runs that model with MTP off. (redo-safe)
  - S4: BigCodeBench-Hard setup, with no GPU use. (a) The hard subset's 148 instruct tasks from the official BigCodeBench release that matches the v0.2.4 image, pinned by URL or revision and SHA-256 in data/bench/cache/quant/bcb/. Record its licence (escalate if not permissive) and check the count is 148. (b) In the pinned image, with `--network none` and the repo's container limits, run the image's ground-truth check for the hard subset and instruct split (`--check-gt-only`). Every task whose reference solution fails here is excluded for both models, and the list is fixed now, before any model output exists. (c) A harness in tools/quant_study/bcb.py. Each task becomes one chat request: the dataset's instruct prompt exactly, reasoning effort high, D21's sampling, max_tokens 32,768, and a fixed seed of 20261210 plus the task's index, the same for both models. Requests go one at a time to llama-server. The raw reply, reasoning text, finish reason, token counts (prompt, reasoning, content), timings and response code are saved per configuration and task under data/bench/cache/quant/h2h/ (gitignored), with summaries under data/bench/probe/step2/quant/h2h/. Replies are sanitized and evaluated with the image's own sanitize and evaluate entry points (the instruct split's default calibration), with `--network none`. Each task's result is pass or fail, with a failure type: no code, syntax error, runtime error, test failure or timeout. (d) The schedule: the kept tasks in dataset order, in blocks of 10, run in the order C2, C6, C6, C2, C2, C6 and so on, written to data/bench/probe/step2/quant/h2h/schedule.json before any GPU use. (e) Tests in tests/test_quant_study.py on fixtures: request building, the seed rule, result mapping and failure types, the schedule, and resume skipping finished configuration-task pairs. Run the tests, ruff and ruff format --check, and commit. (redo-safe)
  - S5: Write docs/recon/step2/h2h-prep.md, whose first line is "Quant head-to-head, preparation; not evidence", with a sources line. Include: S1's deletions and free space; the model, image and dataset pins and the licence; both HEAD lines with their evidence; the excluded tasks with their ground-truth errors; the number of kept tasks and blocks; and whether each model will run with MTP on or off. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: head -n 1 docs/recon/step2/h2h-prep.md | grep -q 'not evidence' && uv run python tools/check_doc_numbers.py docs/recon/step2/h2h-prep.md && test "$(grep -cE '^HEAD (C2|C6): (PASS|FAIL)$' docs/recon/step2/h2h-prep.md)" -eq 2
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl | grep -qE '^KIND quant hours=[0-9]+\.[0-9]{2} cap=30\.00$' && ! grep -q 'T-236' data/bench/gpu-ledger-step2.jsonl
    expect: exit_code 0
  - cmd: uv run pytest -q tests/test_quant_study.py && uv run ruff check tools/quant_study tests/test_quant_study.py && uv run ruff format --check tools/quant_study tests/test_quant_study.py && test -f data/bench/probe/step2/quant/h2h/schedule.json
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 30 && docker image inspect bigcodebench/bigcodebench-evaluate:v0.2.4 >/dev/null
    expect: exit_code 0
  - expect: manual "No GPU was used; the deletions are exactly those named and the IQ4_NL table and Ornith's files remain; both heads were checked by T-206's method; the excluded tasks were fixed before any model output; the schedule was written before any GPU use; every acceptance item has a test or a recorded check."
evidence: docs/recon/step2/h2h-prep.md, tests/test_quant_study.py
estimate: 150m
decision_rights:
  - may: the harness internals; the order of downloads; one retry of a failed download
  - must_escalate: any GPU use; a head check that is INCONCLUSIVE; code that requires D21's model files; a dataset licence that is not permissive or a count other than 148; more than 15 tasks failing the ground-truth check; free space on /mnt/data below 30 GB; any download not named in S2 or S3

### T-237 — Quant head-to-head, stage 1: C2 against C6 on BigCodeBench-Hard (not evidence)
id: T-237
title: Quant head-to-head, stage 1: C2 against C6 on BigCodeBench-Hard (not evidence)
phase: P1
depends_on: T-236
lane: 1
resources: gpu
files_read: docs/recon/step2/h2h-prep.md, docs/recon/step2/quant-study.md, data/bench/probe/step2/quant/h2h/, data/bench/cache/quant/, tools/quant_study/, scripts/run-detached.sh
files_write: tools/quant_study/, tests/test_quant_study.py, docs/recon/step2/h2h-stage1.md, data/bench/probe/step2/quant/h2h/, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: Quant head-to-head stage 1: about 8 to 9 hours of GPU use run continuously with C2 and C6 alternating in blocks of 10 tasks; not evidence. Light use of the PC and Sunshine is fine; avoid games and big compiles while it runs. Reply go when the PC can run it.
review: none
preconditions:
  - cmd: test -f docs/recon/step2/h2h-prep.md && test -f data/bench/probe/step2/quant/h2h/schedule.json && ! pgrep -x llama-server && docker image inspect bigcodebench/bigcodebench-evaluate:v0.2.4 >/dev/null
    expect: exit_code 0
steps:
  - S1: Scratch server configs in data/bench/cache/scratch/ for C2 and C6 with T-230's settings: the scout build; context 65,536; one slot; all experts on the CPU with the 7,168 MiB expert cache; batch and ubatch 4,096; f16 KV; flash attention; the IQ4_NL table placed as in T-230. MTP runs at depth 1 with the model's own head if its HEAD line in docs/recon/step2/h2h-prep.md is PASS, otherwise MTP is off. Only the model file and, if a head failed, MTP differ. (redo-safe)
  - S2: Generation, following data/bench/probe/step2/quant/h2h/schedule.json, from a detached loop through scripts/run-detached.sh that this session polls. For each block: start that model's server with the pre-flight checks and ledger kind quant, send one warm-up request (discarded), run the block's tasks one at a time with T-236's harness, then stop the server. After each pair of blocks (the same block number done by both models), stop if either model has used 4.5 GPU hours in this card; both models then hold the same finished tasks. If the next block could pass the quant cap, stop and escalate. A task whose request failed with an infrastructure error is run once more with the same seed, and that is recorded. Resume skips finished configuration-task pairs. (redo-safe)
  - S3: Evaluation on the CPU: sanitize and evaluate each configuration's replies in the pinned image with `--network none`, and map the results to tasks with T-236's harness. (redo-safe)
  - S4: Write docs/recon/step2/h2h-stage1.md, whose first line is "Quant head-to-head, stage 1; not evidence", with a sources line. Facts only, with no recommendation and no threshold: the tasks finished by both models, and the excluded tasks; the solved count and share per model, and the paired table (both, only C2, only C6, neither); the difference in solved share with a 95% interval from a paired bootstrap (10,000 resamples, seed 20261210), and the share of tasks where the two differ; solved counts by BigCodeBench library domain; reasoning, content and total tokens per task (median, mean, 90th percentile), replies ending at max_tokens, and replies with no extractable code; time per task (median, mean), total generation time, decode tokens per second (sum of predicted_n over sum of predicted_ms), prefill tokens per second, and solved tasks per GPU hour; failure types per model; MTP on or off and the draft acceptance, peak RSS, major page faults and swap growth, and minimum free VRAM; non-200 responses and empty replies; GPU hours by kind; and a closing paragraph stating, from the measured share of differing tasks, how large a difference a sample of this size can and cannot show. Delete no model file; a possible stage 2 needs them. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: head -n 1 docs/recon/step2/h2h-stage1.md | grep -q 'not evidence' && uv run python tools/check_doc_numbers.py docs/recon/step2/h2h-stage1.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl | grep -qE '^KIND quant hours=(([0-9]|[12][0-9])\.[0-9]{2}|30\.00) cap=30\.00$'
    expect: exit_code 0
  - cmd: uv run pytest -q tests/test_quant_study.py && uv run ruff check tools/quant_study tests/test_quant_study.py && uv run ruff format --check tools/quant_study tests/test_quant_study.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 30 && git diff --quiet HEAD -- configs/bench/step2/model.toml configs/bench/step2/server/qwen4-64k.toml
    expect: exit_code 0
  - expect: manual "Both models ran the same kept tasks with the same seeds, settings and schedule; only the model file and, if a head failed, MTP differed; the stop rule kept the finished tasks paired; replies are stored; no recommendation or threshold is stated; every acceptance item has a test or a recorded check."
evidence: docs/recon/step2/h2h-stage1.md
estimate: 600m
decision_rights:
  - may: the loop's mechanics; one re-run of a task that failed with an infrastructure error
  - must_escalate: the quant cap reached; a server crash that repeats on the same model; an evaluation-environment failure; free space on /mnt/data below 30 GB; any change to configs/bench/step2/model.toml or configs/bench/step2/server/qwen4-64k.toml
### T-238 — Model switch to C2: pin, head record and cleanup (no GPU)
id: T-238
title: Model switch to C2: pin, head record and cleanup (no GPU)
phase: P1
depends_on: T-237
lane: 1
resources: light
files_read: configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml, docs/recon/step2/model.md, docs/recon/step2/head-check.md, docs/recon/step2/h2h-prep.md, docs/recon/step2/h2h-stage1.md, docs/recon/step2/quant-study.md, data/bench/probe/step2/quant/pins.json, CLAUDE.md, src/, scripts/, tools/, tests/
files_write: configs/bench/step2/model.toml, configs/bench/step2/server/qwen4-64k.toml, docs/recon/step2/model.md, docs/recon/step2/head-check.md, CLAUDE.md, src/smallbench/, scripts/, tools/, tests/, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: test -f docs/recon/step2/h2h-stage1.md && grep -qE '^HEAD C2: PASS$' docs/recon/step2/h2h-prep.md && ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Inventory, read-only and with no GPU use. (a) List with file:line every reader of configs/bench/step2/model.toml and every place in src/, scripts/, tools/, tests/ and configs/bench/step2/ that names a Step 2 model file, repo or quant (search at least for model.toml, mtp_head, UD-Q4_K_XL, unsloth/ and the D21 file names), and any code that re-runs the acceptance of a card that is already done. (b) List every .gguf file and every link under models/qwen4/ in the main checkout with its size, and record how C2's main file is paired with the IQ4_NL table (the mechanism T-230 set up and T-237 used). (c) Check C2's main file and the IQ4_NL table with sha256sum against data/bench/probe/step2/quant/pins.json and against the values T-236 checked in docs/recon/step2/h2h-prep.md; a mismatch escalates. Keep these records for S5. (redo-safe)
  - S2: Pin C2, under E-050. Rewrite configs/bench/step2/model.toml: `files` lists C2's main file first and the IQ4_NL table second, each with `repo`, `revision`, `name`, `bytes`, `sha256` and `path` (relative to the main checkout) taken from pins.json and checked in S1; the top-level `repo` and `revision` name the main file's repo and revision; add `quant` ("C2: ISTA-DASLab GSQ-RCO IQ3_XXS main weights with Unsloth's IQ4_NL per-layer embedding table"), `chosen` ("Zack, 11 December 2026, decision E-050") and `pairing` (S1's mechanism in one line); remove the `mtp_head` table; keep `ple_tensors`, the sampling values with their source line and the effort line unchanged. In configs/bench/step2/server/qwen4-64k.toml change only what names the model file, so that it names C2's main file by absolute path under /mnt/data/local-ai-research (rule 4), or leave it for T-214 if it is still unfilled; no other value changes. Adapt every reader S1 found so that it works with per-file repo and revision and without mtp_head, with a test for each change. Run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`, and commit. (redo-safe)
  - S3: Head record, on the CPU only. Confirm that the pinned main file's SHA-256 is the one T-236 S3 checked. Append to docs/recon/step2/head-check.md a section headed "C2 as pinned (decision E-050)" that carries over, with docs/recon/step2/h2h-prep.md as its source, T-236 S3's method reference, positive control and per-tensor numbers for C2, and ends with the two lines `CONTROL c2 <PASS|FAIL> cos=<x.xxxx> relerr=<x.xxxx>` and `HEAD c2-builtin <OFFICIAL|NOT-OFFICIAL|INCONCLUSIVE>` (T-236's PASS is OFFICIAL). If T-236's record lacks the positive control or the per-tensor numbers, run the check again on the pinned file exactly as T-206 S4 did instead (CPU only; HTTP range reads under 1 GB in total, reusing tensors already cached under data/bench/cache/hf/). Anything but OFFICIAL escalates. Commit. (redo-safe)
  - S4: Cleanup, under E-050 and Zack's rule that unchosen model files are removed. In the main checkout, one file at a time and with no `rm -rf`: delete C6's main file under models/qwen4/quant-study/C6/ and every other .gguf file under models/qwen4/ that is neither of the two pinned files nor a link S1 found pairing them; then remove directories left empty with rmdir. Keep Ornith's files and everything outside models/qwen4/. Record each deleted path with its size, and the free space on /mnt/data before and after. (redo-safe)
  - S5: In CLAUDE.md change only lines that name the quant or the model files under test, so that they agree with E-050; list each changed line before and after in the progress-log entry; if no line does, change nothing and say so; if a hard rule's wording would change, escalate instead. Append to docs/recon/step2/model.md a section headed "Switch to C2 (decision E-050, 11 December 2026)" with a sources line: Zack's choice and reason in one sentence (T-237 could not tell the two models apart on BigCodeBench-Hard, and C2 was faster in every run and uses less memory); both pins; the pairing; the head result with a pointer to head-check.md; that the separate Q8_0 head is out; the deleted files with sizes and free space; and E-050 rule 4, quoted, for pin day. Run tools/check_doc_numbers.py on model.md and head-check.md. Commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: R=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)") && python3 -c "import tomllib; m=tomllib.load(open('configs/bench/step2/model.toml','rb')); fs=m['files']; assert len(fs)==2 and 'mtp_head' not in m and m['ple_tensors'] and all(f['repo'] and f['revision'] for f in fs) and m['repo']==fs[0]['repo']; print('\n'.join(f['sha256']+'  '+f['path'] for f in fs))" | (cd "$R" && sha256sum -c --quiet)
    expect: exit_code 0
  - cmd: python3 -c "import tomllib; m=tomllib.load(open('configs/bench/step2/model.toml','rb')); print(m['files'][0]['sha256'])" | xargs -I{} grep -q {} data/bench/probe/step2/quant/pins.json && grep -qE '^CONTROL c2 PASS ' docs/recon/step2/head-check.md && grep -qE '^HEAD c2-builtin OFFICIAL$' docs/recon/step2/head-check.md
    expect: exit_code 0
  - cmd: R=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)") && ! find "$R/models/qwen4/quant-study/C6" -name '*.gguf' 2>/dev/null | grep -q . && uv run python tools/check_doc_numbers.py docs/recon/step2/model.md && uv run python tools/check_doc_numbers.py docs/recon/step2/head-check.md
    expect: exit_code 0
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && ! grep -q 'T-238' data/bench/gpu-ledger-step2.jsonl && test "$(df --output=avail -BG /mnt/data | tail -n 1 | tr -dc 0-9)" -ge 30
    expect: exit_code 0
  - expect: manual "No GPU was used and nothing was downloaded; model.toml pins exactly C2's main file and the IQ4_NL table with the SHA-256 values T-236 checked and T-237 ran; no other .gguf file remains under models/qwen4/ apart from links that pair them; Ornith's files are untouched; the server config differs only in the model path; the head record matches the pinned SHA-256; every reader of model.toml works with the new layout and has a test; CLAUDE.md changed only lines that name the quant."
evidence: docs/recon/step2/model.md, docs/recon/step2/head-check.md, configs/bench/step2/model.toml
estimate: 90m
decision_rights:
  - may: the layout of model.toml beyond the named keys; how each reader is adapted; re-running the head check on the CPU as S3 allows
  - must_escalate: any GPU use; any download; a SHA-256 that differs from T-236's check; a head that is not OFFICIAL; a reader that sits in a frozen file or a Step 0 or Step 1 file; any server value changed other than the model path; a hard rule's wording in CLAUDE.md; free space on /mnt/data below 30 GB
### T-239 — Tests must not write run records into the repo's data/ (no GPU)
id: T-239
title: Tests must not write run records into the repo's data/ (no GPU)
phase: P1
depends_on: T-238
lane: 1
resources: light
files_read: tests/, src/smallbench/, data/bench/runs/stub/, docs/progress-log.md
files_write: tests/, src/smallbench/, docs/progress-log.md
gates: none
review: none
preconditions:
  - cmd: test -z "$(git status --porcelain -- data/bench/runs)" && ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Under E-052, find every test that writes into the repository's own data/ directory, starting with the endpoint tests that wrote data/bench/runs/stub/ records __S__16 to __S__19 during T-238's full test run; record each with file:line and the code path that chooses its output directory. (redo-safe)
  - S2: Make each such test write only under pytest's tmp_path, by passing or monkeypatching the output root in the test; if the code offers no way to do that, add an optional parameter whose default keeps today's behaviour, so where real runs write does not change. Add a session-level check in tests/conftest.py that fails the run if the suite added or changed any file under data/bench/runs/ that git does not ignore (compare before and after the session), with a test that the check catches a write. Run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`, and commit. (redo-safe)
  - S3: Append the progress-log entry: the tests found, the fix, and that E-052 committed the four stray records in the main checkout as E-045 did. (redo-safe)
acceptance:
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check && test -z "$(git status --porcelain -- data/bench/runs)"
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && grep -q 'T-239' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU was used; where real runs write is unchanged; a full test run leaves data/bench/runs/ unchanged; the conftest check would fail a test that writes there; every acceptance item has a test or a recorded check."
evidence: tests/conftest.py
estimate: 45m
decision_rights:
  - may: how each test is redirected; the form of the conftest check
  - must_escalate: any GPU use; a change to where real runs write by default; a test that cannot be redirected without changing a Step 0 or Step 1 file; any deletion under data/

### T-240 — MTP diagnosis on the pinned build, and MTP at depth 1 if the differences are numerical noise
id: T-240
title: MTP diagnosis on the pinned build, and MTP at depth 1 if the differences are numerical noise
phase: P2
depends_on: T-217
lane: 1
resources: gpu
files_read: docs/recon/step2/probe.md, docs/recon/step2/speed-gate.md, docs/recon/step2/mtp-prompts.jsonl, docs/bench/step2/probe-tools.md, configs/bench/step2/server/qwen4-64k.toml, configs/bench/step2/probe-plan.toml, data/bench/probe/step2/, src/smallbench/step2/, scripts/step2-health.py
files_write: src/smallbench/step2/, scripts/step2-health.py, tests/, configs/bench/step2/server/qwen4-64k.toml, docs/recon/step2/mtp-diagnosis.md, docs/recon/step2/probe.md, docs/recon/step2/speed-gate.md, docs/upstream/, data/bench/probe/step2/, data/bench/gpu-ledger-step2.jsonl, docs/progress-log.md
gates: MTP diagnosis: about 1 to 1.5 hours of GPU use for short output checks and (if MTP is adopted) a VRAM headroom scan and a speed-gate re-run. Please keep the PC quiet: no games or big compiles; Sunshine is fine. Reply go when it can run.
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && test -f data/bench/probe/step2/mtp-20261211T111956Z/mtp-check.json && uv run python -m smallbench step2 series status s2-devsmoke | grep -q ' NOT-STARTED '
    expect: exit_code 0
steps:
  - S1: Read-only, before any GPU use. From T-216's three mtp-check.json files (depths 1, 2 and 3) record per differing stream: the prompt, the first divergence index, the MTP-off top-2 log-probability gap there, and whether the MTP-on token was MTP-off's second choice, outside its top 2, or unknown from the file. From the stored responses or server logs record the sampling each MTP-on and MTP-off request actually ran with (generation settings: temperature, top_k, sampler chain, seed) and the draft acceptance rate per depth. Read step2 mtp-check's code and record every difference between the two modes' requests and server configs other than the MTP setting (the expert cache in particular). (redo-safe)
  - S2: If step2 mtp-check cannot compare two arbitrary server configurations, or cannot save per position the top-2 gap and the other run's token rank, extend it so it can, with tests, before any GPU use. Then, with ledger kind probe and the pre-flight checks, run four comparisons with mtp-check's prompts and settings (the 20 prompts in docs/recon/step2/mtp-prompts.jsonl, effort high, temperature 0, top_k 1, 256 tokens), each configuration on its own fresh server, saving each response's generation settings under data/bench/probe/step2/mtp-diag-<UTC>/: R0 MTP depth 1 against MTP off, both at expert cache 8448 and otherwise the final configuration; R1 MTP off against MTP off on the final configuration; R2 MTP depth 1 against MTP depth 1 at expert cache 8448; R3 MTP off at expert cache 10240 against MTP off at expert cache 8448. For each record the identical count and, per differing stream, the first divergence index, the reference run's top-2 gap there and the other run's token rank under the reference run. (redo-safe)
  - S3: Classify by these rules, fixed by E-055 before the data, and record exactly one line `MTP-DIAG verdict=<TOOL|NOISE|BUG|INCONCLUSIVE> r0_identical=<n>/20 r1_identical=<n>/20 r2_identical=<n>/20 r3_identical=<n>/20`. TOOL: an MTP-on request ran with sampling other than temperature 0 and top_k 1; or the two modes' requests or configs differ in anything besides the MTP setting; or R2 differs in more than 2 of 20 streams while R1 differs in at most 2. NOISE: not TOOL; R2 differs in at most 2 of 20 streams; and at every R0 divergence the MTP-off top-2 gap is below 0.5 nats and the MTP-on token is MTP-off's second choice. BUG: not TOOL; and at least one R0 divergence where the MTP-on token is outside MTP-off's top 2 or the gap is 1.0 nats or more. INCONCLUSIVE: anything else. Report R1 and R3 beside the verdict as context. (redo-safe)
  - S4: Apply the verdict. NOISE: MTP at depth 1 with the built-in head is adopted under E-055 rule 3. Re-run the expert-cache headroom scan at a full 64K context with MTP at depth 1 exactly as T-216 S2 did (the largest 256 MiB step that leaves at least 512 MiB free); write configs/bench/step2/server/qwen4-64k.toml with MTP at depth 1 and that cache, each changed value commented with E-055 and its result, no other value changed; record the new configuration's per-turn speeds and major page-fault rate in probe.md as T-216 S3 did, ending with its `majflt rate` line, since the health check reads the last one; re-run the speed gate (R32) on it with ledger kind gate and append it to docs/recon/step2/speed-gate.md in a section headed "Re-run under decision E-055", keeping T-217's result above it; make every reader of the speed gate's median (the health check included) use the newest result, with a test. TOOL: fix the tool so both modes send identical greedy requests, with tests, re-run R0 once and classify again by S3; a second TOOL escalates. BUG: MTP stays off and no config changes; search llama.cpp's issues and pull requests, read-only, for MTP or speculative-decoding output problems with Qwen4 or hybrid models, and record each with its state; write an issue draft docs/upstream/llamacpp-mtp-qwen4-output.md with the evidence (not filed); escalate only if a merged fix exists. INCONCLUSIVE: escalate with the tables. Depths 2 and 3 are not tried. (not redo-safe)
  - S5: Write docs/recon/step2/mtp-diagnosis.md, whose first line is "MTP diagnosis on the pinned build", with a sources line: S1's findings, the four comparison tables, the MTP-DIAG line, what was applied and, if MTP was adopted, the headroom scan and both speed-gate results. Add a short section to probe.md pointing to it and naming the final MTP setting. Run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`; commit and append the progress-log entry. (redo-safe)
acceptance:
  - cmd: grep -qE '^MTP-DIAG verdict=(TOOL|NOISE|BUG|INCONCLUSIVE) ' docs/recon/step2/mtp-diagnosis.md && uv run python tools/check_doc_numbers.py docs/recon/step2/mtp-diagnosis.md && uv run python tools/check_doc_numbers.py docs/recon/step2/probe.md
    expect: exit_code 0
  - cmd: { ! grep -qE '^MTP-DIAG verdict=NOISE ' docs/recon/step2/mtp-diagnosis.md || { grep -q 'E-055' configs/bench/step2/server/qwen4-64k.toml && grep -q 'decision E-055' docs/recon/step2/speed-gate.md; }; } && { grep -qE '^MTP-DIAG verdict=NOISE ' docs/recon/step2/mtp-diagnosis.md || ! grep -q 'E-055' configs/bench/step2/server/qwen4-64k.toml; }
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger kinds --ledger data/bench/gpu-ledger-step2.jsonl | grep -qE '^KIND probe hours=([0-5]\.[0-9]{2}|6\.00) cap=6\.00$'
    expect: exit_code 0
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-devsmoke | grep -q ' NOT-STARTED ' && grep -q 'T-240' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "The verdict follows S3's rules applied to the recorded numbers; every comparison used the same 20 prompts and greedy settings on fresh servers; only the MTP setting and the expert cache changed in the server config and only on a NOISE verdict; depths 2 and 3 were not tried; s2-devsmoke was not started; every acceptance item has a test or a recorded check."
evidence: docs/recon/step2/mtp-diagnosis.md
estimate: 150m
decision_rights:
  - may: extending step2 mtp-check to compare two configurations; how many log-probabilities each request asks for; how generation settings are captured; one re-run of a comparison that failed for an infrastructure reason
  - must_escalate: an INCONCLUSIVE verdict; a second TOOL verdict; a BUG verdict with a merged upstream fix; the probe cap reached; any change to a server value other than MTP and the expert cache; trying depth 2 or 3; any change to the arms, effort or sampling; starting any series
### T-241 — Series tools: the runner must not see its own wrappers, start confirms the runner, health units and free space (no GPU)
id: T-241
title: Series tools: the runner must not see its own wrappers, start confirms the runner, health units and free space (no GPU)
phase: P2
depends_on: T-240
lane: 1
resources: light
files_read: src/smallbench/step2/series.py, src/smallbench/step2/cli_series.py, src/smallbench/step2/sessions.py, scripts/step2-campaign.sh, scripts/step2-health.py, tests/bench/test_step2_series.py, tests/bench/test_step2_health.py, docs/bench/step2/runbook.md, escalations/E-057.md
files_write: src/smallbench/step2/series.py, scripts/step2-campaign.sh, scripts/step2-health.py, tests/bench/test_step2_series.py, tests/bench/test_step2_health.py, tests/bench/test_step2_start_handshake.py, docs/bench/step2/runbook.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-devsmoke | grep -q ' NOT-STARTED '
    expect: exit_code 0
steps:
  - S1: Under E-057 (problem 1, option A), make `_real_process_problems()` in src/smallbench/step2/series.py exclude the runner's whole ancestor chain (walk PPid from os.getpid() to PID 1 through /proc) as well as its own PID, so that the systemd-inhibit and uv run wrappers that launch it are never reported as another session; the other patterns it checks behave as before. Tests that start real processes: an ancestor whose argv contains "smallbench step2 series run" is not reported; a process with that argv that is not an ancestor is reported; the admission-job, llama-server and proxy checks are unchanged. (redo-safe)
  - S2: Under E-057 (problem 1, option D), make `start` in scripts/step2-campaign.sh confirm the runner after launching it: wait until the series' status says RUNNING or the runner process has exited, for at most 15 minutes. Print `STARTED <SERIES>` only on RUNNING. If the runner exited, print `START FAILED <SERIES>: ` followed by the last line of its session log, remove the gpu-busy flag that this start wrote, and exit non-zero. On the time limit, print `START UNCONFIRMED <SERIES> log=<path>` and exit non-zero without stopping the runner. Tests in tests/bench/test_step2_start_handshake.py with fake runners for all three outcomes. Update docs/bench/step2/runbook.md. (redo-safe)
  - S3: Under E-057 (problem 2, option A), in scripts/step2-health.py print the MEMORY line's RAM and swap in MiB (the /proc/meminfo kB values divided by 1024), and fill the SPACE line (and the GPU line if it needs no series) before the early return taken when no series exists, so free space is always shown. Tests in tests/bench/test_step2_health.py for the units and for the no-series SPACE line. (redo-safe)
  - S4: Run `shellcheck scripts/step2-campaign.sh`, `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`; run `bash scripts/step2-campaign.sh health` once and keep its output for the progress log. Commit and append the progress-log entry, naming E-057. No series is started, reset or stopped, and data/bench/cache/gpu-busy is neither deleted nor edited. (redo-safe)
acceptance:
  - cmd: shellcheck scripts/step2-campaign.sh && uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check
    expect: exit_code 0
  - cmd: git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - cmd: bash scripts/step2-campaign.sh health | python3 -c "import re,sys; t=sys.stdin.read(); m=re.search(r'ram_used_mib=([0-9]+)', t); assert m and int(m.group(1)) < 65536; assert 'root_gb=none' not in t and 'data_gb=none' not in t"
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-devsmoke | grep -q ' NOT-STARTED ' && grep -q 'T-241' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU was used and no series was started, reset or stopped; the ancestor exclusion is tested with real processes; start prints STARTED only after the runner reports RUNNING; the health figures are in the units their labels name; no test file that existed at step-1-final changed; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/runbook.md, tests/bench/test_step2_start_handshake.py
estimate: 60m
decision_rights:
  - may: how the ancestor chain is read; the polling interval of the start handshake; small refactors inside the three files needed for testing
  - must_escalate: any GPU use; starting, resetting or stopping a series; any change to a refusal other than the self-detection; any change to a test file that existed at step-1-final; any change to measurement data, criteria or the runner's run logic

### T-242 — The series link sampler records real samples (no GPU)
id: T-242
title: The series link sampler records real samples (no GPU)
phase: P2
depends_on: T-241
lane: 1
resources: light
files_read: src/smallbench/step2/sessions.py, src/smallbench/step2/series.py, src/smallbench/run/unit.py, data/bench/cache/step2-series/s2-devsmoke/, docs/bench/step2/runbook.md, escalations/E-058.md
files_write: src/smallbench/step2/sessions.py, src/smallbench/step2/series.py, tests/bench/test_step2_link_sampler.py, docs/bench/step2/runbook.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-devpolicy | grep -q ' NOT-STARTED '
    expect: exit_code 0
steps:
  - S1: Under E-058, reproduce without GPU work (an nvidia-smi query is not GPU work): call the series sampler's query path exactly as the runner does (`sessions._run(sessions.LINK_QUERY)` as used at series.py:937) and, in the same process, src/smallbench/run/unit.py's `_nvidia_link_query()`; record what each returns and why the first gave an empty payload in s2-devsmoke's link.csv (argv form, PATH, timeout, a swallowed exception or anything else), with file:line. Do not change src/smallbench/run/unit.py. (redo-safe)
  - S2: Fix it: give src/smallbench/step2/sessions.py one function `link_query()` that runs the same argv as `_nvidia_link_query()` (by importing it, or with an identical argv) and returns its output, and make the series sampler use it. A failed or empty query writes its line with an explicit error marker instead of a bare empty payload and logs one `ERROR link query failed: <reason>` line to the session log, so the health check shows it; `read_link_samples()` never counts an error line; R27's finalizer rule is unchanged. Tests in the new file tests/bench/test_step2_link_sampler.py: with a fake nvidia-smi on PATH the series sampler writes samples that `read_link_samples()` parses and counts; a failing or empty fake writes error lines and the log line and counts nothing; the reproduction from S1 fails before the fix and passes after it. Update docs/bench/step2/runbook.md. (redo-safe)
  - S3: Run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`. Run `sessions.link_query()` three times against the real nvidia-smi and record the three outputs in the progress log. Commit and append the progress-log entry, naming E-058. Start no series and touch no series state. (redo-safe)
acceptance:
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check
    expect: exit_code 0
  - cmd: uv run python -c "from smallbench.step2 import sessions; r = sessions.link_query(); assert r.strip() and r.count(',') >= 3, repr(r)"
    expect: exit_code 0
  - cmd: git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py && git diff --quiet 80fb933 -- src/smallbench/run/unit.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-devpolicy | grep -q ' NOT-STARTED ' && grep -q 'T-242' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU work and no series started; S1 names the cause with file:line; the series sampler and the per-run sampler run the same query; a failed query can no longer pass as an empty sample; the three live query outputs are recorded and parse as link samples; every acceptance item has a test or a recorded check."
evidence: tests/bench/test_step2_link_sampler.py, docs/bench/step2/runbook.md
estimate: 45m
decision_rights:
  - may: how link_query() shares the argv with the per-run sampler; the error marker's form; small refactors inside sessions.py and series.py needed for testing
  - must_escalate: any GPU work; starting or resetting a series; a change to R27's link rule or its thresholds; a change to src/smallbench/run/unit.py or any other Step 1 file; a cause that S1 cannot reproduce

### T-243 — Close T-218 under E-058 and E-059: check its decision point and policy v1, with the dev smoke series' ESCALATE status accepted
id: T-243
title: Close T-218 under E-058 and E-059: check its decision point and policy v1, with the dev smoke series' ESCALATE status accepted
phase: P2
depends_on: T-217, T-210, T-211, T-203
lane: 1
resources: light
files_read: docs/bench/step2/decision-point.md, data/bench/analysis/s2-devsmoke-shares.json, data/bench/runs/s2-devsmoke/, data/bench/env/step2-sessions/, effortctl/policies/v1.toml, effortctl/tests/, effortctl/docs/policy.md, configs/bench/step2/arms.toml, escalations/E-058.md, escalations/E-059.md, PLAN.md
files_write: data/bench/analysis/s2-devsmoke-shares.json, docs/bench/step2/decision-point.md, effortctl/policies/v1.toml, effortctl/tests/, effortctl/docs/policy.md, configs/bench/step2/arms.toml, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: git merge-base --is-ancestor dc763f3 HEAD && git merge-base --is-ancestor 75ec5bd HEAD && git merge-base --is-ancestor fb6a912 HEAD && test -f effortctl/policies/v1.toml && test -f docs/bench/step2/decision-point.md && ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Under E-059, check without redoing that T-218's S1 to S3 are complete as T-218's card describes them: the s2-devsmoke records and session files committed (dc763f3); docs/bench/step2/decision-point.md written by S2 with its SHARES line and E-058's link sentence (75ec5bd); policy v1 with its tests, effortctl/docs/policy.md and arm E pointing at it in configs/bench/step2/arms.toml (fb6a912). Re-run `uv run python -m smallbench step2 check-record data/bench/runs/s2-devsmoke` and `uv run python -m smallbench step2 shares s2-devsmoke` and confirm that the SHARES line in decision-point.md matches; correct only a mismatch, inside files_write, and record it. (redo-safe)
  - S2: Append the progress-log entry: T-218 is superseded by T-243 under E-059 because T-218's A1 expects COMPLETE while E-058 keeps the series ESCALATE; T-243's acceptance is T-218's with A1 amended; T-218's S1 to S3 work was checked, not redone. Commit. (redo-safe)
acceptance:
  - cmd: uv run python -m smallbench step2 series status s2-devsmoke | grep -qE '^STEP2 s2-devsmoke ESCALATE blocks=10/10 runs=10 excluded=0 .* reason=escalate-link$' && grep -q 'E-058' docs/bench/step2/decision-point.md
    expect: exit_code 0
  - cmd: grep -qE '^SHARES reasoning=[0-9.]+ output=[0-9.]+ cache_miss_prefill=[0-9.]+ other_prefill=[0-9.]+ compaction=[0-9.]+ non_server=[0-9.]+ verdict=(KEEP|ESCALATE)$' docs/bench/step2/decision-point.md
    expect: exit_code 0
  - cmd: { grep -q 'verdict=KEEP$' docs/bench/step2/decision-point.md || grep -qE '^Resolved by decision E-[0-9]+' docs/bench/step2/decision-point.md; } && uv run python tools/check_doc_numbers.py docs/bench/step2/decision-point.md
    expect: exit_code 0
  - cmd: test -f effortctl/policies/v1.toml && grep -q 'effortctl/policies/v1.toml' configs/bench/step2/arms.toml && uv run --package effortctl pytest -q effortctl/tests && uv run ruff check effortctl && uv run ruff format --check effortctl && uv run python tools/check_doc_numbers.py effortctl/docs/policy.md
    expect: exit_code 0
  - cmd: test -z "$(git status --porcelain -- data/bench/runs data/bench/env docs/bench effortctl configs)"
    expect: exit_code 0
  - expect: manual "The shares follow D32's definitions; policy v1 was designed from dev smoke data only (R28), stays inside D31's family and R29's outcome, and its tests check every class mapping; T-218's S1 to S3 work was checked, not redone; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/decision-point.md, data/bench/analysis/s2-devsmoke-shares.json, effortctl/docs/policy.md
estimate: 30m
decision_rights:
  - may: correcting a mismatch between decision-point.md and the re-run shares; fixes asked for by the post review inside files_write
  - must_escalate: any GPU use; any change to the dev smoke records or session files; an ESCALATE verdict at the decision point; any policy rule outside D31's family; any wish to read a milestone or Tier B task

### T-244 — Policy revision before the policy check: D31's compaction classifier, budget options from dev data, policy v2 (no GPU)
id: T-244
title: Policy revision before the policy check: D31's compaction classifier, budget options from dev data, policy v2 (no GPU)
phase: P2
depends_on: T-243
lane: 1
resources: light
files_read: effortctl/, src/smallbench/step2/, docs/recon/step2/recon.md, docs/bench/step2/decision-point.md, data/bench/runs/s2-devsmoke/, data/bench/transcripts/s2-devsmoke/, data/bench/analysis/s2-devsmoke-shares.json, configs/bench/step2/arms.toml, escalations/E-062.md
files_write: effortctl/, src/smallbench/step2/, tests/bench/test_step2_classifier.py, tests/bench/test_step2_report.py, tests/bench/test_step2_run.py, data/bench/analysis/s2-devsmoke-shares-v2.json, configs/bench/step2/arms.toml, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-devpolicy | grep -q ' NOT-STARTED ' && test -f effortctl/policies/v1.toml
    expect: exit_code 0
steps:
  - S1: Under E-062, write one shared request classifier that implements D31's compaction class as T-215 recorded it: a request is compaction if its purpose field says so or if its last message begins with the compaction prompt T-215 recorded in docs/recon/step2/recon.md ("You are now acting as a compaction engine for this AI coding assistant"), and it is a title request if its first developer message begins with the title prompt T-215 recorded ("Create a concise title for an AI coding-assistant session"). It reads only the request body (D31's inputs). Use it in effortctl's turn classification (compaction checked before the other classes), in the D32 shares tool (compaction and title requests in the compaction share), in step2 devcheck, and in the record and B11 checks wherever a request is called main or compaction. Tests with request bodies copied from the s2-devsmoke proxy logs: the 46 compaction requests and the 10 title requests are classified as such, and no other request is. effortctl/policies/v1.toml stays unchanged. (redo-safe)
  - S2: From the 10 s2-devsmoke run records and proxy logs only (R28), with the corrected classes, write effortctl/docs/policy-options.md with a sources line. Per class: requests, reasoning tokens (sum, median, p75, p90, p95, max), and reasoning and predicted seconds. For each class and each D31 budget (1024, 2048, 4096, 8192, 12288): how many of the class's replies exceed it, and the reasoning tokens and seconds above it (each reply's excess tokens divided by that reply's own decode rate), as an upper bound of the direct saving, also as a share of pooled agent time (12,267.0 s). Also policy v1's budgets applied to the corrected classes, the same way. Re-run the D32 shares with the corrected classifier into data/bench/analysis/s2-devsmoke-shares-v2.json and quote its SHARES line. Leave docs/bench/step2/decision-point.md unchanged. Commit. (redo-safe)
  - S3: Escalate (judgement: "policy budget choice") with effortctl/docs/policy-options.md attached, and stop until the decision. (redo-safe)
  - S4: After the decision, write effortctl/policies/v2.toml with exactly the budgets the decision sets, level high for every class (R29) and the same header fields as v1; tests that it loads and maps each class as documented; rewrite effortctl/docs/policy.md for v2, keeping v1's design as a section; and point arm E at v2 in configs/bench/step2/arms.toml. Run the full non-GPU suite, the effortctl tests, ruff and ruff format --check; commit; append the progress-log entry naming E-062 and the budget decision. (redo-safe)
acceptance:
  - cmd: uv run pytest -q -m "not gpu" && uv run --package effortctl pytest -q effortctl/tests && uv run ruff check && uv run ruff format --check
    expect: exit_code 0
  - cmd: test -f effortctl/policies/v2.toml && grep -q 'effortctl/policies/v2.toml' configs/bench/step2/arms.toml && git diff --quiet fb6a912 -- effortctl/policies/v1.toml && git diff --quiet 75ec5bd -- docs/bench/step2/decision-point.md && uv run python tools/check_doc_numbers.py effortctl/docs/policy.md && uv run python tools/check_doc_numbers.py effortctl/docs/policy-options.md
    expect: exit_code 0
  - cmd: git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-devpolicy | grep -q ' NOT-STARTED ' && grep -q 'T-244' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU was used; the classifier follows D31 and T-215's recorded prompts and reads only the request body; every tool that calls a request main or compaction uses it; the options table and v2 come from the 10 dev smoke records only (R28); v2's budgets are exactly the decision's, inside D31's set, with level high everywhere; v1.toml and decision-point.md are unchanged; every acceptance item has a test or a recorded check."
evidence: effortctl/docs/policy-options.md, effortctl/docs/policy.md, effortctl/policies/v2.toml
estimate: 90m
decision_rights:
  - may: the classifier's code structure; the layout of the options document; how each tool is switched to the shared classifier
  - must_escalate: the budget choice (always, at S3); any GPU use; reading a milestone or Tier B task or a Step 1 milestone transcript; any change to effortctl/policies/v1.toml or docs/bench/step2/decision-point.md; a level other than high; a budget outside D31's set; a test file that existed at step-1-final

### T-245 — Series runner: no watchdog kill during model load, and R17's re-run after an infrastructure error (no GPU)
id: T-245
title: Series runner: no watchdog kill during model load, and R17's re-run after an infrastructure error (no GPU)
phase: P2
depends_on: T-244
lane: 1
resources: light
files_read: src/smallbench/step2/watchdog.py, src/smallbench/step2/series.py, src/smallbench/step2/run.py, src/smallbench/step2/sessions.py, scripts/launch-server-step2.sh, data/bench/runs/s2-devpolicy/, data/bench/cache/step2-series/s2-devpolicy/, data/logs/step2-s2-devpolicy__python-wheel-build__fromager-1106__E__0__a1/, docs/bench/step2/runbook.md, escalations/E-066.md
files_write: src/smallbench/step2/watchdog.py, src/smallbench/step2/series.py, tests/bench/test_step2_watchdog.py, tests/bench/test_step2_series.py, docs/bench/step2/runbook.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-devpolicy | grep -qE '^STEP2 s2-devpolicy STOPPED blocks=5/10 runs=6 .* reason=infra-errors$'
    expect: exit_code 0
steps:
  - S1: Under E-066, reproduce both defects in tests before changing any code, with no GPU use. (a) The watchdog, polled with phase "starting", a live server pid, fresh progress and no proxy started yet, classifies the run as proxy-died and stops the server (watchdog.py:65-69, 167-176, 217-231). (b) Drive the series loop with fakes through the recorded sequence (five complete blocks, then one attempt that returns InfraError("server-health") from a watchdog stop) and find which branch raised the session's stop and why attempt a2 never started, with file:line, including any path by which the watchdog's abort ends the session. Record both findings. (redo-safe)
  - S2: Fix both. The watchdog classifies proxy-died only when the proxy had been started for the attempt (its pid or proxy.jsonl recorded) and its process is gone; while the server is starting or loading, the attempt is bounded only by launch-server's health timeout and the existing no-progress threshold W. The series gives an attempt that ends in an infrastructure error the single R17 re-run as the plan states, and stops a session with infra-errors only by R17's rules (a unit excluded after its two attempts, or three consecutive infrastructure attempts). Every session stop writes one line to the session log naming its branch and reason. Tests: both reproductions from S1 now pass; a real proxy death during the agent phase still triggers; a slow model load (health after 30 s) is not killed; two infrastructure attempts on one unit exclude it; three consecutive infrastructure attempts still stop the session. Update docs/bench/step2/runbook.md. (redo-safe)
  - S3: Run `uv run pytest -q -m "not gpu"`, `uv run ruff check`, `uv run ruff format --check` and `shellcheck scripts/step2-campaign.sh`; commit; append the progress-log entry naming E-066 and both causes. Start, reset or stop no series, and leave all records, logs and series state as they are. (redo-safe)
acceptance:
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check && shellcheck scripts/step2-campaign.sh
    expect: exit_code 0
  - cmd: git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-devpolicy | grep -qE '^STEP2 s2-devpolicy STOPPED blocks=5/10 runs=6 .* reason=infra-errors$' && grep -q 'T-245' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU was used and no series was started, reset or stopped; S1 names, with file:line, the branch that stopped the session without R17's re-run; both defects were reproduced by tests before the fix; the watchdog still catches a real proxy death; R17's rules are applied as the plan states; every session stop is logged with its branch; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/runbook.md, tests/bench/test_step2_watchdog.py
estimate: 75m
decision_rights:
  - may: how the proxy's start is recorded for the watchdog; the wording of the stop log line; small refactors inside watchdog.py and series.py needed for testing
  - must_escalate: any GPU use; starting, resetting or stopping a series; editing or deleting any record, log or series state; a change to R17's rules or to the W or O thresholds; a cause in S1 that cannot be reproduced by a test; any change to a Step 1 file

### T-246 — Policy check revised under E-069: checker scope and the binding rule, re-run on the recorded series, then freeze v2 (no GPU)
id: T-246
title: Policy check revised under E-069: checker scope and the binding rule, re-run on the recorded series, then freeze v2 (no GPU)
phase: P2
depends_on: T-243, T-244, T-245
lane: 1
resources: light
files_read: src/smallbench/step2/devcheck.py, src/smallbench/step2/compaction_summary.py, docs/bench/step2/policy-check.md, data/bench/runs/s2-devsmoke/, data/bench/runs/s2-devpolicy2/, effortctl/policies/v2.toml, configs/bench/step2/arms.toml, escalations/E-069.md
files_write: src/smallbench/step2/devcheck.py, tests/bench/test_step2_devcheck_scope.py, docs/bench/step2/policy-check.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: git merge-base --is-ancestor ee66425 HEAD && git merge-base --is-ancestor ea2ff13 HEAD && uv run python -m smallbench step2 series status s2-devpolicy2 | grep -qE '^STEP2 s2-devpolicy2 COMPLETE blocks=10/10 runs=10 ' && ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Under E-069, change `step2 devcheck` in two ways only. (a) policy_mismatches counts only main and compaction requests (the scope of D23 and B11): a /health or other non-chat request, and a title request whose level dsh set, are not counted, and the number of requests left out, by kind, is printed on its own line after the DEVCHECK line. (b) A limited class is judged only if it has at least 10 main replies in each arm and at least 10 of arm B's main replies in it exceed the class's budget; any other limited class is reported in the per-class table as descriptive, with its counts. The DEVCHECK line's format, every other condition and threshold, and every other output stay as T-219 S2 defines them. Tests in tests/bench/test_step2_devcheck_scope.py: a /health request and a dsh-set title level are not mismatches; a main or compaction request at the wrong level or budget still is; a class whose budget binds fewer than 10 baseline replies is descriptive; a binding class that is not reduced still fails the check. (redo-safe)
  - S2: Re-run `uv run python -m smallbench step2 devcheck s2-devsmoke s2-devpolicy2` on the committed records (no GPU). In docs/bench/step2/policy-check.md keep T-219's first result as a record, with its line quoted inline after the words "Verdict under T-219's rule:" so that it no longer starts a line, and keep its tables unchanged. Add a section headed "Re-run under decision E-069" that states the two rule changes and that they were made after the FAIL was seen, then records the new DEVCHECK line verbatim on its own line, the per-class table with judged and descriptive classes marked, E-063 rule 3's per-task table and E-064's compaction-summary table. On FAIL, escalate with the document and stop. (redo-safe)
  - S3: On PASS, freeze policy v2 as T-219 S3 says: record its SHA-256 and end the document with `Result: policy FROZEN effortctl/policies/v2.toml <sha256>`. Run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`; commit; append the progress-log entry naming E-069. (redo-safe)
acceptance:
  - cmd: test "$(grep -c '^DEVCHECK ' docs/bench/step2/policy-check.md)" -eq 1 && grep -qE '^DEVCHECK config_errors=0 policy_mismatches=0 classes_reduced=([1-9][0-9]*)/\1 classes_insufficient=[0-9]+ limit_replies_B=[0-9]+ limit_replies_E=[0-9]+ solved_B=[0-9]+ solved_E=[0-9]+ time_ratio=[0-9]+\.[0-9]{3} verdict=PASS$' docs/bench/step2/policy-check.md && grep -q 'policy_mismatches=20 classes_reduced=2/4' docs/bench/step2/policy-check.md && grep -q 'Re-run under decision E-069' docs/bench/step2/policy-check.md
    expect: exit_code 0
  - cmd: F=$(grep -E '^Result: policy FROZEN ' docs/bench/step2/policy-check.md | awk '{print $4}') && S=$(grep -E '^Result: policy FROZEN ' docs/bench/step2/policy-check.md | awk '{print $5}') && echo "$S  $F" | sha256sum -c --quiet && grep -q "$F" configs/bench/step2/arms.toml
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py docs/bench/step2/policy-check.md && test -z "$(git status --porcelain -- data/bench/runs data/bench/env effortctl configs)"
    expect: exit_code 0
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - expect: manual "No GPU was used and no run record changed; the checker changed only in E-069's two ways, each with tests; T-219's FAIL stays on record in the document; the re-run used the committed s2-devsmoke and s2-devpolicy2 records; v2 was frozen only after a PASS; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/policy-check.md
estimate: 60m
decision_rights:
  - may: the layout of the policy-check document; how the left-out requests are counted and printed
  - must_escalate: a FAIL under the revised rule; any GPU use; any change to the policy, the run records or any other devcheck condition or threshold

### T-247 — R24 segments: continue a series after a decision-approved code change (no GPU)
id: T-247
title: R24 segments: continue a series after a decision-approved code change (no GPU)
phase: P2
depends_on: T-246
lane: 1
resources: light
files_read: src/smallbench/step2/series.py, src/smallbench/step2/cli_series.py, src/smallbench/step2/sessions.py, src/smallbench/step2/record.py, src/smallbench/step2/report.py, scripts/step2-campaign.sh, docs/bench/step2/runbook.md, docs/decisions.md, PLAN.md, escalations/E-068.md
files_write: src/smallbench/step2/series.py, src/smallbench/step2/cli_series.py, src/smallbench/step2/sessions.py, src/smallbench/step2/record.py, src/smallbench/step2/report.py, tests/bench/test_step2_r24_segments.py, docs/bench/step2/runbook.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-measured | grep -q ' NOT-STARTED '
    expect: exit_code 0
steps:
  - S1: Under E-070, add `step2 series authorize-change SERIES --decision E-NNN`. It refuses unless all of these hold: the series has had a first session; the decision id appears as a recorded decision in docs/decisions.md; the tree is clean; and none of the frozen-path changes since the series' current baseline commit touches effortctl/policies/, configs/bench/step2/arms.toml, configs/bench/step2/server/, configs/bench/step2/model.toml or configs/bench/step2/series.toml (what defines the arms, model, server and blocks; such a change needs a new campaign, not a segment). On success it appends a segment to the series state (index, from-commit, to-commit at HEAD, the decision id, the changed frozen paths, UTC) and prints one line `R24-SEGMENT <series> <index> <from>..<to> <decision> <paths>`. R24's checks at start and before every block then compare with the newest segment's to-commit. Every run record written afterwards carries its segment index; records without one belong to segment 0, and step2 check-record accepts both. (redo-safe)
  - S2: `step2 series status` prints the number of segments when there is more than one, and the Step 2 report lists every segment with its decision, commits, changed paths, and runs and blocks per arm. No other report figure changes. (redo-safe)
  - S3: Tests in tests/bench/test_step2_r24_segments.py, on a temporary git repository with fakes: authorize-change refuses each case S1 names (no first session, unrecorded decision, dirty tree, and a change under each protected path); it succeeds on a runner-only change; R24 then accepts the start; a later unauthorized change is refused again; run records carry their segment and pass check-record; status and the report list the segments. Add a runbook section: the command is used only under an approved decision, by the session the decision names, never to change what is measured. (redo-safe)
  - S4: Run `uv run pytest -q -m "not gpu"`, `uv run ruff check`, `uv run ruff format --check` and `shellcheck scripts/step2-campaign.sh`; commit; append the progress-log entry naming E-070. Start, reset or authorize no series. (redo-safe)
acceptance:
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check && shellcheck scripts/step2-campaign.sh
    expect: exit_code 0
  - cmd: uv run python -m smallbench step2 series authorize-change --help >/dev/null && test -z "$(git status --porcelain -- data/bench/runs data/bench/env)"
    expect: exit_code 0
  - cmd: git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-measured | grep -q ' NOT-STARTED ' && grep -q 'T-247' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU was used and no series was started, reset or authorized; authorize-change refuses every case S1 names, each with a test; a protected path (policy, arms, model, server, series) can never be authorized; R24 still refuses any unauthorized change; segments appear in records, status and the report; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/runbook.md, tests/bench/test_step2_r24_segments.py
estimate: 90m
decision_rights:
  - may: where the segment list is stored in the series state; the exact report layout for segments
  - must_escalate: any GPU use; starting, resetting or authorizing a series; any change to R24's frozen paths or to what R24 checks other than the segment baseline; any change to a Step 1 file

### T-248 — The missing Tier B commands: `tierb sets` and `tierb verify` (no GPU)
id: T-248
title: The missing Tier B commands: tierb sets and tierb verify (no GPU)
phase: P2
depends_on: T-247
lane: 1
resources: light
files_read: src/smallbench/commands/tierb.py, src/smallbench/tierb/, src/smallbench/commands/, src/smallbench/admit/, src/smallbench/step2/criteria.py, data/bench/sets/milestone.json, data/bench/admission/records.jsonl, data/bench/cache/tierb-job/, docs/bench/step2/tierb-method.md, PLAN.md, escalations/E-071.md
files_write: src/smallbench/commands/tierb.py, src/smallbench/tierb/sets.py, tests/bench/test_tierb_sets.py, docs/bench/step2/tierb-method.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! test -e data/bench/sets/tierb.json && ! pgrep -x llama-server
    expect: exit_code 0
steps:
  - S1: Under E-071, implement `uv run python -m smallbench tierb sets` and `uv run python -m smallbench tierb verify` as T-220 S3 and its acceptance item 1 describe them, following Step 1's `sets verify` and `admit verify` (read, never changed) for the hash method, the newest-record-wins rule and the output style. `tierb sets` reads data/bench/admission/tierb-records.jsonl (the newest record per task wins) and writes data/bench/sets/tierb.json: a `tasks` list of objects with id, repository, image_id, licence and source_task for the admitted tasks in the seed-20261208 admission order, a `records_file` key naming data/bench/admission/tierb-records.jsonl, and a `sha256` over the list; it refuses to write when no task is admitted. `tierb verify` exits 0 only if the file has those keys and shapes; its sha256 matches the list; records_file names that file; every listed task's newest record is an admission with every R31 check recorded as passing; its image_id matches the record and has an entry in data/bench/images/index.json; data/bench/tierb/<id>/ holds every file T-220 S3 lists (statement, bug patch, reference fix, FAIL_TO_PASS, PASS_TO_PASS, source task, licence, generation date); no task whose newest record is an admission is missing from the list; and no id repeats. Otherwise it prints each problem and exits non-zero. The reader of data/bench/sets/tierb.json in src/smallbench/step2/criteria.py must accept what `tierb sets` writes. (redo-safe)
  - S2: Tests in tests/bench/test_tierb_sets.py on fixtures only, never the real Tier B data: sets followed by verify passes; each of these fails verify: a wrong sha256, a missing key, a listed task whose newest record is a rejection, a missing per-task file, an image missing from the index, a repeated id, and an admitted task missing from the list; criteria.py reads a file that sets wrote. Document both commands in docs/bench/step2/tierb-method.md. (redo-safe)
  - S3: Run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`; commit; append the progress-log entry naming E-071. Do not run `tierb sets` on the real data; T-220 does that. (redo-safe)
acceptance:
  - cmd: uv run python -m smallbench tierb sets --help >/dev/null && uv run python -m smallbench tierb verify --help >/dev/null && ! test -e data/bench/sets/tierb.json
    expect: exit_code 0
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && grep -q 'T-248' docs/progress-log.md && test -z "$(git status --porcelain -- data/bench)"
    expect: exit_code 0
  - expect: manual "No GPU was used and no real Tier B data was written; both commands do what T-220 S3 and its acceptance item 1 describe; verify fails on every case S2 lists, each with a test; Step 1's sets and admit code was read, not changed; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/tierb-method.md, tests/bench/test_tierb_sets.py
estimate: 60m
decision_rights:
  - may: the module layout under src/smallbench/tierb/; the exact wording of verify's problem lines
  - must_escalate: any GPU use; running tierb sets on the real data; a change to any Step 1 file; a check that T-220 S3 names but the records cannot support

### T-249 — Per-task Tier B hubs, checked end to end through the real evaluation path (no GPU)
id: T-249
title: Per-task Tier B hubs, checked end to end through the real evaluation path (no GPU)
phase: P2
depends_on: T-248
lane: 1
resources: light
files_read: src/smallbench/step2/loader.py, src/smallbench/run/eval.py, src/smallbench/tierb/, src/smallbench/commands/tierb.py, src/smallbench/images/, data/bench/cache/hub/, data/bench/cache/tierb-job/, data/bench/tierb/, data/bench/admission/tierb-records.jsonl, docs/bench/step2/tierb-method.md, escalations/E-072.md, escalations/E-073.md
files_write: src/smallbench/tierb/hub.py, src/smallbench/tierb/sets.py, src/smallbench/commands/tierb.py, tests/bench/test_tierb_hub.py, tests/bench/test_tierb_sets.py, docs/bench/step2/tierb-method.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && test -f data/bench/tierb/psd-tools__psd-tools-593-001/statement.md && test -f data/bench/admission/tierb-records.jsonl
    expect: exit_code 0
steps:
  - S1: Under E-073, add `uv run python -m smallbench tierb hub <id>`, which builds the task's own hub at data/bench/cache/tierb-hubs/<id>/ deterministically from committed data and the source task's local hub. tests/config.json takes problem_statement from data/bench/tierb/<id>/statement.md and FAIL_TO_PASS and PASS_TO_PASS from that directory's JSON files; tests/test.sh runs exactly the test command the generation job validated for the candidate (src/smallbench/tierb/job.py:409-415: its test paths, environment and prefix), with no checkout of any commit and no source test patch; tests/parser.py, task.toml and environment/ are copied unchanged from the source hub, as environment only. It prints the hub's SHA-256 over its files in sorted path order. No change to src/smallbench/step2/loader.py, src/smallbench/run/eval.py or any Step 1 file. (redo-safe)
  - S2: Add `tierb hub <id> --check`, which runs the unit's evaluation exactly as src/smallbench/run/eval.py does for a run, through the Step 2 loader, in fresh containers from the Tier B image (CPU only, no server): first with no patch, where every FAIL_TO_PASS test must fail and every PASS_TO_PASS test pass; then with data/bench/tierb/<id>/fix.patch applied, where every test in both lists must pass. It prints `TIERB-HUB <id> bug_fail=<a>/<n> bug_pass=<b>/<m> fix_pass=<c>/<k> verdict=<OK|FAIL>` and exits non-zero on FAIL. Extend `tierb verify` so that every listed task's newest record has hub_dir pointing at data/bench/cache/tierb-hubs/<id>/ and a hub_sha256 that matches the files there. (redo-safe)
  - S3: Tests in tests/bench/test_tierb_hub.py and tests/bench/test_tierb_sets.py on fixtures: the generated config carries the Tier B statement and lists, not the source's; test.sh contains no git checkout and no source test patch; the copied files equal the source hub's; the hash is stable; verify fails on a missing hub, a hash mismatch or a hub_dir that points at a source hub. Then, as a live check that writes nothing under data/bench outside the gitignored cache, run `tierb hub psd-tools__psd-tools-593-001` and `tierb hub psd-tools__psd-tools-593-001 --check`, and record both outputs in the progress log. Document the hub and the check in docs/bench/step2/tierb-method.md. (redo-safe)
  - S4: Run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`; commit; append the progress-log entry naming E-073. Write no admission record and no set file. (redo-safe)
acceptance:
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check && git diff --quiet step-1-final -- src/smallbench/run/eval.py
    expect: exit_code 0
  - cmd: uv run python -m smallbench tierb hub psd-tools__psd-tools-593-001 --check | grep -qE '^TIERB-HUB psd-tools__psd-tools-593-001 bug_fail=([0-9]+)/\1 bug_pass=([0-9]+)/\2 fix_pass=([0-9]+)/\3 verdict=OK$'
    expect: exit_code 0
  - cmd: git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && grep -q 'T-249' docs/progress-log.md && test -z "$(git status --porcelain -- data/bench)"
    expect: exit_code 0
  - expect: manual "No GPU was used; the generated hub carries the Tier B task's own statement and test lists and a runner that needs no source commit or test patch; only environment files come from the source hub; the check runs the real evaluation path and passes on the first admitted task; loader.py and eval.py are unchanged; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/tierb-method.md, tests/bench/test_tierb_hub.py
estimate: 90m
decision_rights:
  - may: the hub generator's module layout; how the check passes a patch to the evaluation path
  - must_escalate: any GPU use; a check that fails on the first admitted task; any change to src/smallbench/step2/loader.py, src/smallbench/run/eval.py or a Step 1 file; writing an admission record or a set file

### T-250 — Identity collector reads the driver's CUDA version (no GPU)
id: T-250
title: Identity collector reads the driver's CUDA version (no GPU)
phase: P2
depends_on: T-249
lane: 1
resources: light
files_read: src/smallbench/step2/series.py, src/smallpc/envsnap.py, docs/recon/T-202.md, escalations/E-075.md
files_write: src/smallbench/step2/series.py, tests/bench/test_step2_identity.py, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-measured | grep -q ' NOT-STARTED '
    expect: exit_code 0
steps:
  - S1: Under E-075, make `collect_identity` in src/smallbench/step2/series.py read the driver's CUDA version on this machine: accept the banner form "CUDA UMD Version: 13.5" as well as "CUDA Version: 13.5", or read `<cuda_version>` from `nvidia-smi -q -x` as src/smallpc/envsnap.py does (that file may be imported, never changed). Check every other value collect_identity takes from nvidia-smi against this machine's output in the same way and fix any that would come out empty. No other change to what R23 records or compares. Tests in tests/bench/test_step2_identity.py with this machine's banner as quoted in E-075, the older "CUDA Version:" banner, and, if used, an XML sample. (redo-safe)
  - S2: On this machine, run `collect_identity(<repo root>, full=True)` once and record in the progress log every SCALAR_IDENTITY value it returns; none may be null, and driver_cuda_version must be "13.5" as docs/recon/T-202.md records. Do not write or edit data/bench/env/step2-baseline.json. (redo-safe)
  - S3: Run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`; commit; append the progress-log entry naming E-075. (redo-safe)
acceptance:
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check && git diff --quiet step-1-final -- src/smallpc
    expect: exit_code 0
  - cmd: R=$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)") && uv run python -c "import sys; from pathlib import Path; from smallbench.step2 import series; d = series.collect_identity(Path(sys.argv[1]), full=True); nulls = [k for k in series.SCALAR_IDENTITY if d.get(k) is None]; assert not nulls, nulls; assert str(d.get('driver_cuda_version')) == '13.5', d.get('driver_cuda_version')" "$R"
    expect: exit_code 0
  - cmd: git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && grep -q 'T-250' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU was used; the collector reads the driver's CUDA version from this machine's real nvidia-smi output, with tests for both banner forms; every R23 scalar comes out non-null here; nothing else R23 records or compares changed; the baseline file was not written; every acceptance item has a test or a recorded check."
evidence: tests/bench/test_step2_identity.py
estimate: 40m
decision_rights:
  - may: banner parsing or the XML route; the test layout
  - must_escalate: any GPU use; a change to which values R23 records or compares; writing data/bench/env/step2-baseline.json; a change to src/smallpc/ or any other Step 0 or Step 1 file

### T-251 — Declare effortctl as a dependency of the root project, so a clean sync keeps it (no GPU)
id: T-251
title: Declare effortctl as a dependency of the root project, so a clean sync keeps it (no GPU)
phase: P2
depends_on: T-250
lane: 1
resources: light
files_read: pyproject.toml, uv.lock, effortctl/pyproject.toml, docs/recon/bench-commands.env, .github/workflows/ci.yml, src/smallbench/step2/, escalations/E-076.md
files_write: pyproject.toml, uv.lock, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-measured | grep -q ' NOT-STARTED '
    expect: exit_code 0
steps:
  - S1: Under E-076, add effortctl to the root project's dependencies in pyproject.toml, sourced from the workspace (`[tool.uv.sources] effortctl = { workspace = true }`), and run `uv lock`. Change nothing else in pyproject.toml; record the uv.lock diff in the progress log and check that it touches only what that dependency requires. Leave docs/recon/bench-commands.env and .github/workflows/ci.yml unchanged. (redo-safe)
  - S2: Prove it on a clean environment: with UV_PROJECT_ENVIRONMENT set to a scratch directory under /dev/shm/local-ai-research-ci-env, run `uv sync --frozen` and then import effortctl.policy and effortctl.turns from that environment; record the output and remove the scratch directory. Then, in the repository's own environment, run the exact command of T-220's acceptance item 3 (BENCH_CI_CMD with no git identity) and record its result; it must pass. (redo-safe)
  - S3: Commit; append the progress-log entry naming E-076. Start no series and write no baseline. (redo-safe)
acceptance:
  - cmd: env -u EMAIL -u GIT_AUTHOR_NAME -u GIT_AUTHOR_EMAIL -u GIT_COMMITTER_NAME -u GIT_COMMITTER_EMAIL GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_NOSYSTEM=1 bash -c 'source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"'
    expect: exit_code 0
  - cmd: git diff --quiet 550f12c -- docs/recon/bench-commands.env .github/workflows/ci.yml && test "$(sha256sum docs/recon/bench-commands.env | cut -d' ' -f1)" = 5aca36c1d164a943601c55302fc6114d92d070a0f28c2c19a94fb3afa1b336bb
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-measured | grep -q ' NOT-STARTED ' && grep -q 'T-251' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU was used; effortctl is a declared workspace dependency of the root project and nothing else in pyproject.toml changed; the lock diff touches only that dependency; a clean uv sync --frozen leaves effortctl importable; BENCH_CI_CMD and the CI workflow are unchanged and the command passes; every acceptance item has a recorded check."
evidence: docs/progress-log.md
estimate: 30m
decision_rights:
  - may: the exact form of the dependency entry uv accepts
  - must_escalate: any GPU use; any change to docs/recon/bench-commands.env, the CI workflow or a package version other than what the new dependency requires; a red CI run after the change

### T-252 — A client disconnect at the cap is not an infrastructure error: proxy, classification and unit settlement (no GPU)
id: T-252
title: A client disconnect at the cap is not an infrastructure error: proxy, classification and unit settlement (no GPU)
phase: P4
depends_on: T-251
lane: 1
resources: light
files_read: effortctl/src/effortctl/proxy.py, effortctl/tests/, src/smallbench/step2/record.py, src/smallbench/step2/series.py, src/smallbench/step2/report.py, src/smallbench/step2/cli_series.py, data/bench/runs/s2-milestone/, data/bench/cache/runs/s2-milestone/, data/bench/cache/step2-series/s2-measured/, docs/bench/step2/runbook.md, escalations/E-078.md
files_write: effortctl/src/effortctl/proxy.py, effortctl/tests/test_proxy_disconnect.py, src/smallbench/step2/record.py, src/smallbench/step2/series.py, src/smallbench/step2/report.py, src/smallbench/step2/cli_series.py, tests/bench/test_step2_client_disconnect.py, docs/bench/step2/runbook.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-measured | grep -qE '^STEP2 s2-measured STOPPED blocks=0/8 runs=5 excluded=2 .* reason=infra-errors$'
    expect: exit_code 0
steps:
  - S1: Under E-078, change effortctl's proxy so that a failed write to the client (the client closed, as when the cap kills dsh) is never recorded as an upstream failure: stop streaming, keep the upstream status already received, and log the request with `client_disconnected: true`. A failure of the connection to llama-server or an upstream 5xx keeps the 502 it has now. Tests in effortctl/tests/test_proxy_disconnect.py: a client that closes mid-stream gives upstream status 200 and the marker; an upstream failure still gives 502. (redo-safe)
  - S2: Classification: src/smallbench/step2/record.py classes a request with `client_disconnected` as `client-closed`, never `infrastructure`; for proxy logs written before this fix, a request whose upstream_status is 502 and whose response_body begins "upstream error: Cannot write to closing transport" is classed the same way. Confirm from proxy.py at commit f74cd4b that this text is written only when the downstream write fails, and quote the lines. `is_infra_attempt` ignores client-closed requests. Tests in tests/bench/test_step2_client_disconnect.py with the five recorded pilot attempts' final proxy-log lines as fixtures: B/0 a1 and a2 and E/1 a1 and a2 are not infrastructure attempts (unresolved at the time cap); E/0 a1 is unchanged; a genuine upstream 502 is still an infrastructure attempt. (redo-safe)
  - S3: Unit settlement: at every session start the runner derives settled and excluded units from the records under the current classification instead of trusting a stored exclusion list, and writes one session-log line for each unit whose status changes, naming E-078. For each unit the run that counts is its first attempt that is not an infrastructure error; later attempts of a settled unit stay in the records, are not counted, and the report lists them as not counted. A real infrastructure error still gets R17's single re-run and exclusion after two. Add a read-only `step2 series derive SERIES` that prints `DERIVED settled=<n> excluded=<n> not_counted=<n> next=<task>/<arm>/<index>`. Tests on fixtures of the recorded pilot state: B/0, E/0 and E/1 are settled by their first attempts, the two second attempts are not counted, nothing is excluded, and the next unit is B/1. Update docs/bench/step2/runbook.md. (redo-safe)
  - S4: Run `uv run pytest -q -m "not gpu"`, `uv run --package effortctl pytest -q effortctl/tests`, `uv run ruff check` and `uv run ruff format --check`; run `step2 series derive s2-measured` on the real records and record its line; commit; append the progress-log entry naming E-078. Start no series and do not run authorize-change. (redo-safe)
acceptance:
  - cmd: uv run pytest -q -m "not gpu" && uv run --package effortctl pytest -q effortctl/tests && uv run ruff check && uv run ruff format --check
    expect: exit_code 0
  - cmd: uv run python -m smallbench step2 series derive s2-measured | grep -qE '^DERIVED settled=3 excluded=0 not_counted=2 next=nesquena__hermes-webui-1818/B/1$'
    expect: exit_code 0
  - cmd: git diff --quiet f74cd4b -- effortctl/policies configs/bench/step2/arms.toml configs/bench/step2/server configs/bench/step2/model.toml configs/bench/step2/series.toml && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && test -z "$(git status --porcelain -- data/bench/runs data/bench/env)" && grep -q 'T-252' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU was used, no series was started and authorize-change was not run; a client disconnect is never recorded as an upstream failure; the old-log rule matches only the text the proxy writes on a failed downstream write; real upstream failures are still infrastructure errors with R17's re-run; units are settled by their first non-infrastructure attempt and later attempts are listed as not counted; no protected path changed; no record was edited; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/runbook.md, tests/bench/test_step2_client_disconnect.py
estimate: 120m
decision_rights:
  - may: the exact marker and status class names; how settlement is derived from records; the report layout for not-counted attempts
  - must_escalate: any GPU use; starting, resetting or authorizing a series; editing any record, log or series state by hand; a change under effortctl/policies or to arms.toml, the server config, model.toml or series.toml; an old-log text that the proxy could also write for an upstream failure

### T-253 — R23 identity follows an authorized segment, for code hashes only (no GPU)
id: T-253
title: R23 identity follows an authorized segment, for code hashes only (no GPU)
phase: P4
depends_on: T-252
lane: 1
resources: light
files_read: src/smallbench/step2/series.py, src/smallbench/step2/cli_series.py, data/bench/env/step2-baseline.json, data/bench/cache/step2-series/s2-measured/, docs/bench/step2/runbook.md, docs/decisions.md, escalations/E-079.md
files_write: src/smallbench/step2/series.py, src/smallbench/step2/cli_series.py, src/smallbench/step2/report.py, tests/bench/test_step2_identity_segments.py, docs/bench/step2/runbook.md, docs/progress-log.md
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-measured | grep -q ' STOPPED '
    expect: exit_code 0
steps:
  - S1: Under E-079, add `step2 series rebaseline-identity SERIES --decision E-NNN [--dry-run]`. It records, as a new append-only entry in the series state, the current values of only those R23 fields that hash a frozen path changed by a recorded segment of the series: effortctl_sha256 (effortctl/src), bench_commands_sha256 (docs/recon/bench-commands.env) and configs_step2_sha256 (configs/bench/step2, outside T-247's protected files). It refuses when the decision is not recorded in docs/decisions.md, when the tree is dirty, when the series has no segment, or when any other R23 field differs from data/bench/env/step2-baseline.json (kernel, driver and CUDA versions, nvcc, Docker, the llama.cpp build, the model files and every other value can never be rebaselined). It prints `IDENTITY-REBASELINE <series> <decision> fields=<list>`; --dry-run prints the same line and writes nothing. (redo-safe)
  - S2: R23's comparison at start and before every block takes each field's expected value from the newest identity entry that holds it, and otherwise from data/bench/env/step2-baseline.json, which is never written. `step2 series status` and the Step 2 report list the identity entries with their decision, fields and values. Tests in tests/bench/test_step2_identity_segments.py: the command refuses each case S1 names (including a changed system field and a changed model hash); after a segment that changed effortctl/src it records effortctl_sha256 and the start check passes; a later effortctl change without a new entry is refused again; a system-field change is refused before and after an entry. Update the runbook: after `authorize-change`, run `rebaseline-identity` under the same or a later decision, then start. (redo-safe)
  - S3: Run `uv run pytest -q -m "not gpu"`, `uv run ruff check` and `uv run ruff format --check`; commit; append the progress-log entry naming E-079. Do not run authorize-change, rebaseline-identity without --dry-run, or start any series. (redo-safe)
acceptance:
  - cmd: uv run pytest -q -m "not gpu" && uv run ruff check && uv run ruff format --check
    expect: exit_code 0
  - cmd: uv run python -m smallbench step2 series rebaseline-identity s2-measured --decision E-079 --dry-run | grep -qE '^IDENTITY-REBASELINE s2-measured E-079 fields=effortctl_sha256$' && git diff --quiet 550f12c -- data/bench/env/step2-baseline.json
    expect: exit_code 0
  - cmd: git diff --quiet f74cd4b -- effortctl/policies configs/bench/step2/arms.toml configs/bench/step2/server configs/bench/step2/model.toml configs/bench/step2/series.toml && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - cmd: ! pgrep -x llama-server && test -z "$(git status --porcelain -- data/bench/runs data/bench/env)" && grep -q 'T-253' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU was used, no series was started and nothing was rebaselined for real; only code-hash fields tied to a recorded segment can ever be rebaselined, each by a recorded decision; system, build and model fields can never be; the baseline file is untouched; entries appear in status and the report; every acceptance item has a test or a recorded check."
evidence: docs/bench/step2/runbook.md, tests/bench/test_step2_identity_segments.py
estimate: 75m
decision_rights:
  - may: where identity entries are stored in the series state; the report layout for them
  - must_escalate: any GPU use; running authorize-change or a real rebaseline; starting a series; letting any field other than the three code hashes be rebaselined; any write to data/bench/env/step2-baseline.json

### T-254 — Measured campaign, report and criteria under E-080's 105-hour counted cap (replaces T-223, E-082)
id: T-254
title: Measured campaign, report and criteria under E-080's 105-hour counted cap (replaces T-223, E-082)
phase: P4
depends_on: T-221
lane: 1
resources: light
files_read: docs/bench/step2/runbook.md, docs/bench/step2/statistics.md, docs/bench/step2/pilot-decision.md, data/bench/runs/s2-milestone/, data/bench/runs/s2-tierb/, data/bench/gpu-ledger-step2.jsonl, configs/bench/step2/, configs/model.toml, escalations/E-080.md, escalations/E-082.md
files_write: data/bench/runs/s2-milestone/, data/bench/runs/s2-tierb/, data/bench/runs/s2-measured/, data/bench/env/step2-sessions/, data/bench/analysis/s2-milestone.json, data/bench/analysis/s2-tierb.json, reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, docs/recon/step2/ornith-archive.txt, docs/bench/step2/measured-conditions.md, docs/decisions.md, docs/progress-log.md
gates: Measured campaign. First move Ornith to the HDD (about 5 minutes) with `cd /mnt/data/local-ai-research && bash scripts/step2-archive-ornith.sh`. Then start the remaining Tier A tasks and the Tier B tasks with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh start s2-measured` (docs/bench/step2/pilot-decision.md gives the time estimate; the counted hard cap is 105 GPU hours under E-080). Check it with `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh status s2-measured`. To pause after the current block use `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh stop s2-measured`; to pause after the current run use `cd /mnt/data/local-ai-research && bash scripts/step2-campaign.sh stop-soon s2-measured`; to resume use the start command again. Light use and Sunshine are fine; don't update the system. When the status line no longer says RUNNING and you haven't paused it reply go and paste that line and the archive script's last line.
review: post
preconditions:
  - cmd: test -f data/bench/runs/s2-measured/scope.json && test -f scripts/step2-archive-ornith.sh && grep -q 'E-080' data/bench/runs/s2-measured/scope.json && grep -qE '^hard_cap_hours = 105\.0( |$)' configs/bench/step2/budget.toml
    expect: exit_code 0
steps:
  - S1: Commit any uncommitted data under data/bench/runs/s2-milestone/, data/bench/runs/s2-tierb/, data/bench/runs/s2-measured/ and data/bench/env/step2-sessions/, and docs/recon/step2/ornith-archive.txt, first. Then run `uv run python -m smallbench step2 series status s2-measured`. If it says RUNNING, or STOPPED with reason stop-request, interrupted or interim, the go came too early: re-open the gate (rule 7), adding that the start command resumes the series, and end the session. If it says ESCALATE, or STOPPED with any other reason, escalate with the status line, the log excerpt and its R12, R23, R24 or R27 evidence, and stop. If it says BUDGET, escalate with the counted total, the blocks done and remaining, the projection, and two options: (a) stop at the blocks done and analyse them, carried out after the DECISION by running exactly `uv run python -m smallbench step2 series set-scope s2-measured --reduce-to-done --decision E-NNN` with its id, and then this step again; (b) continue within the 105-hour counted hard cap of E-080, which Zack does by starting the series again; then stop. Otherwise run `step2 series verify s2-measured`. Record whether docs/recon/step2/ornith-archive.txt ends with ARCHIVE OK; if not, note it in the conditions log (Ornith stays on the SSD; nothing else changes). (redo-safe)
  - S2: Run `step2 report render s2-milestone` and `step2 report render s2-tierb`, and leave both reports exactly as rendered. Write docs/bench/step2/measured-conditions.md with a sources line: each session's dates, hours, commit, kernel, driver, executor model, blocks done, infrastructure errors and re-runs, watchdog events, link summary, CPU use outside the runs, Sunshine, minimum free VRAM and major page faults, the counted and uncounted ledger totals by kind, the Ornith archive's result, and anything unusual. Include one sentence, with sources the number checker accepts (configs/bench/step2/budget.toml and docs/bench/step2/pilot-decision.md), stating that the counted budget was raised from 80 to 105 GPU hours after the pilot under decision E-080 because Qwen4's runs are longer than Step 1's (the pilot projected 99.87 counted hours at the 45-minute cap). (redo-safe)
  - S3: Run `step2 criteria check` for B8 to B14 on s2-measured and append their seven output lines, verbatim, to docs/decisions.md under a heading `## Step 2 criteria, measured series`. Directly below them add one line starting `- Note:` that says B14 is judged against the counted hard cap in configs/bench/step2/budget.toml (105.0 GPU hours, raised from 80.0 after the pilot under decision E-080). If B8, B9, B10, B11 or B14 fails, escalate with the report tables; do not re-run anything. A failed B12 is reported, not escalated. (redo-safe)
  - S4: Commit the records, snapshots, analysis, reports and conditions log, and append the progress-log entry naming E-082. (redo-safe)
acceptance:
  - cmd: uv run python -m smallbench step2 series verify s2-measured
    expect: exit_code 0
  - cmd: for b in B8 B9 B10 B11 B12 B13 B14; do grep -qE "^$b (PASS|FAIL)" docs/decisions.md || exit 1; done
    expect: exit_code 0
  - cmd: uv run python tools/check_doc_numbers.py reports/step2/s2-milestone.md && uv run python tools/check_doc_numbers.py reports/step2/s2-tierb.md && uv run python tools/check_doc_numbers.py docs/bench/step2/measured-conditions.md
    expect: exit_code 0
  - cmd: uv run python -m smallbench ledger total --ledger data/bench/gpu-ledger-step2.jsonl --counted | python3 -c "import sys; assert float(sys.stdin.read().split()[1]) <= 105.0"
    expect: exit_code 0
  - cmd: grep -q 'E-080' docs/bench/step2/measured-conditions.md && grep -q '105' docs/bench/step2/measured-conditions.md && grep -qE '^- Note:.*E-080' docs/decisions.md
    expect: exit_code 0
  - expect: manual "Every number in the two reports traces to the analysis files; only the time ratio (primary) and Δ (guard) are called results; the censoring check and its flag are shown; the decided cap is applied to every run including the pilot's; the D24 labels stand beside every table; excluded units are listed with reasons; nothing was re-run beyond R17; the conditions log and the B14 note state the E-080 budget raise and B14 was judged against 105."
evidence: reports/step2/s2-milestone.md, reports/step2/s2-tierb.md, docs/bench/step2/measured-conditions.md, data/bench/analysis/s2-milestone.json
estimate: 90m
decision_rights:
  - may: report layout beyond what T-211 fixed; the layout of the conditions log
  - must_escalate: an ESCALATE or BUDGET status; a failed B8, B9, B10, B11 or B14; any wish to re-run, exclude or relabel a unit beyond R17; any change to the cap, the scope or the sets

### T-255 — Container output with invalid UTF-8 no longer kills a session; the orphaned astropy E/1 attempt moved aside (no GPU)
id: T-255
title: Container output with invalid UTF-8 no longer kills a session; the orphaned astropy E/1 attempt moved aside (no GPU)
phase: P4
depends_on: T-221
lane: 1
resources: light
files_read: src/smallbench/admit/checks.py, src/smallbench/run/, src/smallbench/step2/, src/smallbench/tierb/, tests/bench/, data/bench/cache/runs/s2-milestone/, data/logs/, data/bench/gpu-ledger-step2.jsonl, data/bench/cache/step2-series/s2-measured/, docs/bench/step2/runbook.md, escalations/E-083.md
files_write: src/smallbench/admit/checks.py, src/smallbench/run/harbor.py, src/smallbench/run/eval.py, src/smallbench/step2/run.py, src/smallbench/step2/series.py, src/smallbench/step2/cli_series.py, tests/bench/test_step2_decode.py, tests/bench/test_step2_unexpected_error.py, docs/recon/step2/E-083-decode-audit.md, docs/recon/step2/E-083-orphan.md, docs/bench/step2/runbook.md, docs/progress-log.md, data/bench/cache/runs/s2-milestone/, data/logs/, data/bench/cache/superseded/
gates: none
review: post
preconditions:
  - cmd: ! pgrep -x llama-server && uv run python -m smallbench step2 series status s2-measured | grep -qE '^STEP2 s2-measured ESCALATE blocks=39/69 runs=161 excluded=0 .* reason=escalate-config' && test -z "$(git status --porcelain -- data/bench/runs data/bench/env data/bench/gpu-ledger-step2.jsonl)"
    expect: exit_code 0
steps:
  - S1: Under E-083, make every read of container or subprocess output on the series run path decode as UTF-8 with errors="replace" instead of strict decoding. That covers at least ContainerRunner.exec (src/smallbench/admit/checks.py:71-75) and HarborTrial._docker, run_dsh and _read_out (src/smallbench/run/harbor.py:36, 254-262, 291-292). First audit every subprocess call with text=True or universal_newlines and every .decode( in src/smallbench/admit, src/smallbench/run, src/smallbench/step2 and src/smallbench/tierb, and list each in docs/recon/step2/E-083-decode-audit.md with file:line and whether the series run path reaches it. Fix every one the run path reaches; list the others without changing them. Tests in tests/bench/test_step2_decode.py: (a) output containing byte 0xe0, and a truncated multi-byte sequence, no longer raises, and the return code and any JSON report read from the same output are unchanged; (b) for valid UTF-8 output (ASCII and multi-byte text), the decoded text is identical to strict decoding. (redo-safe)
  - S2: An exception that escapes a unit attempt and that the runner does not already handle now ends the session with status ESCALATE and reason unexpected-error. The session log and the session summary name the exception type and message, the session log also gets the traceback, and the attempt directory is left in place. No run record is written and how attempts are classified does not change (R17 unchanged). Test in tests/bench/test_step2_unexpected_error.py with an injected evaluation function that raises ValueError: the status line ends reason=unexpected-error, the message is logged and no record is written. Add one sentence about the new reason to docs/bench/step2/runbook.md. (redo-safe)
  - S3: Move aside, never delete, every per-attempt path of the orphaned attempt astropy__astropy-19438__E__1__a1: at least data/bench/cache/runs/s2-milestone/astropy__astropy-19438__E__1__a1/ and data/logs/step2-s2-milestone__astropy__astropy-19438__E__1__a1/, plus any transcript or scratch directory named for this attempt. Move each into data/bench/cache/superseded/E-083/, keeping its path relative to the repo, and skip paths already moved. Write docs/recon/step2/E-083-orphan.md: each moved path with its size, the sha256 of proxy.jsonl and of the session log file, the ledger lines 854 and 855 with their ids, and the last lines of the two session logs named in E-083. Then run `uv run python -m smallbench step2 series derive s2-measured` and record its line. No record, ledger line or series state is edited. (redo-safe)
  - S4: Run `uv run pytest -q -m "not gpu"`, `uv run --package effortctl pytest -q effortctl/tests`, `uv run ruff check` and `uv run ruff format --check`, commit, and append the progress-log entry naming E-083. Start no series and do not run authorize-change. (redo-safe)
acceptance:
  - cmd: uv run pytest -q -m "not gpu" && uv run --package effortctl pytest -q effortctl/tests && uv run ruff check && uv run ruff format --check
    expect: exit_code 0
  - cmd: uv run python -m smallbench step2 series derive s2-measured | grep -qE '^DERIVED settled=[0-9]+ excluded=0 not_counted=[0-9]+ next=astropy__astropy-19438/E/1$'
    expect: exit_code 0
  - cmd: git diff --quiet 4b9685e -- effortctl configs/bench/step2 docs/recon/bench-commands.env && git diff --quiet step-1-final -- $(git ls-tree -r --name-only step-1-final tests/bench | grep -vE '^tests/bench/test_(admit|endpoint)\.py$') && git diff --quiet 1723d15 -- tests/bench/test_admit.py tests/bench/test_endpoint.py
    expect: exit_code 0
  - cmd: test ! -e data/bench/cache/runs/s2-milestone/astropy__astropy-19438__E__1__a1 && test ! -e data/logs/step2-s2-milestone__astropy__astropy-19438__E__1__a1 && test -d data/bench/cache/superseded/E-083 && test -s docs/recon/step2/E-083-orphan.md && test -s docs/recon/step2/E-083-decode-audit.md && ! pgrep -x llama-server && test -z "$(git status --porcelain -- data/bench/runs data/bench/env data/bench/gpu-ledger-step2.jsonl)" && grep -q 'T-255' docs/progress-log.md
    expect: exit_code 0
  - expect: manual "No GPU was used; no series was started and authorize-change was not run; decoding is tolerant only on reads of container or subprocess output and is proved identical for valid UTF-8; every run-path read found by the audit is fixed and the others are listed; an unexpected exception ends the session with ESCALATE unexpected-error and leaves its attempt directory; attempt classification is unchanged; only the orphaned attempt's own paths were moved and none was deleted; no record, ledger line or series state was edited; every acceptance item has a test or a recorded check."
evidence: docs/recon/step2/E-083-orphan.md, docs/recon/step2/E-083-decode-audit.md, tests/bench/test_step2_decode.py
estimate: 90m
decision_rights:
  - may: the exact form of the tolerant decode; the layout of the audit and orphan documents; the wording of the runbook sentence
  - must_escalate: any GPU use; starting, resetting or authorizing a series; moving, editing or deleting any path other than the orphaned attempt's own paths in S3; editing any record, ledger line or series state; a run-path read in a file outside files_write; any change under effortctl/, configs/bench/step2/ or docs/recon/bench-commands.env; any change to how attempts are classified
