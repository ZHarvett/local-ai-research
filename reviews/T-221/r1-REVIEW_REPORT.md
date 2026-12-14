# Review T-221 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017. The same model executed the task, so every claim below was
re-derived from the card, the committed evidence, the acceptance record and my own re-run — not
from the executor's chat reasoning. No prior `reviews/T-221/` directory exists, so this is cycle 1.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-221` myself: run 2 in `.workflow/acceptance/T-221.json`,
**failures: 0**. A1/A2/A3/A4 exit 0; A5 is judgement. I also re-derived the analysis from the run
records and re-read every evidence file end to end.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Re-ran: `STEP2 s2-measured STOPPED blocks=8/69 runs=34 excluded=0 counted_hours=14.30 uncounted_hours=24.91 reason=interim identity=1:E-079:…;2:E-080:… segments=4`, exit 0. `segments=4` is the display convention `len(segments)+1` (`series.py:568`); `status.json` holds the three recorded segments. |
| A2 | PASS | Re-ran: `docs/decisions.md:2775` is exactly `- Step 2 scope: cap 45 minutes, Tier B 1 runs per arm (E-080)`; `scope.json` holds `cap_minutes 45.0`, `tierb_runs_per_arm 1`, `rule null`, `decision "E-080"`. The scope matches E-080 and the rule-selected values (cap 45, Tier B 1). |
| A3 | PASS | Re-ran both `tools/check_doc_numbers.py` invocations, exit 0, 172 bytes. The tool only proves each decimal appears in a named source, so I also re-derived the numbers (below). |
| A4 | PASS | Re-ran: empty for `data/bench/runs data/bench/env docs/bench`. The only dirty paths now are `.workflow/acceptance/T-221.json` (written by my own acceptance re-run) and this report. |
| A5 | PASS (with F-1/F-2) | Re-derived independently: 32 valid runs, 8/8 completed blocks, 0 excluded units; per-cap table, block hours, margin 1.7338 h, threshold 78.266 h, verdict PAUSE `projected-above-threshold`, Tier B 1 — all reproduced exactly by calling `pilot.analyze(...)` on the committed records with `hard_cap=80.0` (`s2-pilot.json` byte-for-byte equal in every field checked). Scope matches the decision. R24: `git diff --name-only f74cd4b..HEAD -- src effortctl scripts configs pyproject.toml uv.lock docs/recon/bench-commands.env` lists only the three recorded segment paths (`f74cd4b..39f9d24` E-078, `39f9d24..bc8d1fc` E-079, `bc8d1fc..4b9685e` E-080); no unsegmented frozen change after the first session. No per-arm figure in either document. The condition log's session table, link totals, CPU ranges and Sunshine facts all re-derived from the raw files: sessions 2/3/29 attempts, infra 2/2/0, GPU 1.51/1.96/10.84 h (total 14.3003 h), counted link samples 1,679 of 1,698, all `4, 8`, CPU mean 0.03%–6.19% (median 0.19%), p95 max 3.49%, quiet 0.07%/0.06%/0.15%, `sunshine {running:true, udp:false, on_gpu:false}` in all three snapshots. |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `docs/bench/step2/pilot-decision.md:26` vs `configs/bench/step2/budget.toml:5`, `docs/decisions.md:2754` | The generated sentence says "the pause threshold is 78.27 counted hours". That is `80.0 − 1.73`, the correct threshold at the time of the pause, but E-080 then raised the counted hard cap to 105 and states "R25's pause threshold follows from it as defined", i.e. 103.27 now. Add one clarifying clause ("at the time of the pause, under the 80.0-hour cap declared before data; E-080 later raised the cap, so the threshold under E-080 is 103.27"). Do not re-run `pilot-analyze` to regenerate: it would rewrite the historical PAUSE verdict with today's 105-hour cap and erase the pause evidence. |
| F-2 | NOTE | FIX-DOC (optional) | `escalations/E-080.md:100` vs `docs/decisions.md:2754` | The archived E-080 brief's Option A puts the step's worst case at "113.5 → about 138.5 hours" (80 or 105 plus only the 33.5 uncounted hours that exclude `quant`'s 30-hour cap), while the recorded E-080 decision says 168.5 (105 + all 63.5 uncounted caps). The decision is authoritative and the brief is superseded; leave the archive as written, but if the worst case is ever cited, use 168.5 as the decision states. |

No BLOCKER or MAJOR. Both findings are wording/aggregate accuracy in artifacts; neither changes a
measurement, the scope, the budget or the identity record.

## Task verdict

accepted

## What I did not verify

- The executor's chat reasoning (not available, and not asked for). Every conclusion above is from
  the committed files, the card and my own re-run.
- The proxy logs line by line. I relied on `series.load_records`' client-closed reclassification,
  which my full `pilot.analyze` re-run exercises, and on `s2-pilot.json`'s `excluded_units: 0`; I
  did not inspect each `client_disconnected` log entry for the four hermes attempts.
- The watchdog's internal event log. I relied on the three session summaries' reason lines
  (`infra-errors`, `infra-errors`, `interim`) for "no watchdog trigger fired" and did not read the
  session logs for a fired-watchdog line.
- The claim that the remaining 20 link samples (1,699 session counter vs 1,679 in the records) were
  "sampled between runs"; I verified the arithmetic but not the sampler's exact insertion points.
- The ledger's start/end reservation mechanics. I summed the `op=end` `seconds` per session window
  and got the documented 1.51/1.96/10.84/14.30 h; I did not audit `op=start` reservations.
- The planning chat's side of E-080/E-081. I verified the recorded decision files, their timestamps
  relative to the escalating commits, and that the escalation briefs are self-contained; I cannot
  verify the chat actually replied.
- The correctness of E-080's 168.5-hour worst-case definition; I only confirmed the arithmetic
  (105 + 63.5) and noted the discrepancy with the brief (F-2).
- GPU work: none was needed. The task is `light`; I ran no measurements and did not run
  `pilot-analyze` (it writes the analyzed files); I called `pilot.analyze(...)` with the committed
  inputs instead.
- Anything in T-223/T-224 and later (the measured campaign consumes this scope); their use of the
  stale threshold sentence is out of this review's scope.