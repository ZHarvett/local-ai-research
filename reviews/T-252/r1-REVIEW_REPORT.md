# Review T-252 (cycle 1)

## Model

Running as: deepseek-v4.1-flash-1017. The same model executed the task; this review
re-derived every claim it could from the code, the aiohttp runtime, the committed records
and the evidence, and did not read the executor's chat reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-252` myself (run 2, `2026-12-13T22:04:14Z` →
`22:10:40Z`, commit `4f9d3e2`, **0 failures**). All mechanical items passed.

| item | verdict | note |
|---|---|---|
| A1 | PASS | Exit 0 in 384.9 s; output 2287 bytes, `sha256 fc0e40a1…` (run 1: 2287 bytes, `6709709e…`). The hash differs only because timings differ; the byte length is identical, so the claimed counts (`1828 passed, 2 deselected`; effortctl `47 passed, 1 deselected`; ruff clean) are consistent. `wf.sh accept` stores only the hash, not the text (see "What I did not verify"). |
| A2 | PASS | Exit 0. I ran it directly: `DERIVED settled=3 excluded=0 not_counted=2 next=nesquena__hermes-webui-1818/B/1`. `series status s2-measured` and `scripts/step2-campaign.sh status s2-measured` both print `excluded=0`. |
| A3 | PASS | Exit 0. I ran the three `git diff --quiet` clauses directly: policies/configs unchanged since `f74cd4b`; every `step-1-final` test file except `test_admit.py`/`test_endpoint.py` unchanged; those two unchanged since `1723d15`. No `data/` file changed in `9951354..HEAD`. |
| A4 | PASS | `pgrep -x llama-server` empty; `git status --porcelain -- data/bench/runs data/bench/env` empty; `docs/progress-log.md` names T-252. The series status file is untouched since 20:27:50Z, before the task started (21:55:54Z). |
| A5 | JUDGEMENT → PASS | Re-derived from the diff and records. The proxy keeps the received upstream status and sets `client_disconnected` on a downstream write failure while leaving the upstream-connection 502 path intact. `record.build_requests` maps the marker, and the exact old 502 text, to `client-closed`; `is_infra_attempt` only counts `infrastructure`. `effective_attempt` is now the first non-infra attempt; `derive_settlement`/`_derive_session_excluded`/`step2 series derive` implement the settlement rule, and `report.build_tasks` lists non-effective attempts. No record was edited (`git diff --quiet 9951354..HEAD -- data/` is silent). |

Cross-checks beyond the mechanical items:

- The four old-log fixtures that matter are verbatim: the final line of each of
  `B/0/a1`, `B/0/a2`, `E/1/a1`, `E/1/a2` is a 502 with
  `upstream error: Cannot write to closing transport`, and its `request_id` matches the
  record's infrastructure request id exactly (`de4a1680…`, `8684e0c7…`, `2ea68e44…`,
  `17ea86e1…`). `E/0/a1`'s transcript has zero occurrences of that text.
- `_derive_session_excluded` on the real state prints exactly the two expected lines:
  `SESSION-SETTLE … unit=…/B/0 from=excluded to=settled decision=E-078` and the same for
  `…/E/1`, and returns `[]` (so the next session start rewrites `status.json`'s stored list
  to empty).
- aiohttp 3.14.5: `ClientConnectionResetError` is an `OSError`/`ClientError`; the client
  request-body path rewords a write failure to `ClientOSError("Can not write request body…")`,
  and `write_eof` for a bytes body does not touch the transport. This corroborates the
  executor's S2 provenance argument for the four recorded POST requests.
- The effortctl test starts the proxy with `AppRunner(handler_cancellation=False)`, which is
  what `web.run_app` (used by `scripts/effortctl serve`) does, so the mid-stream abort is a
  write error rather than a handler cancellation.
- No `data/` file, protected config or policy changed; the only non-source files in the
  range are kit state and the required docs.

## Findings

| # | severity | finding | evidence | action |
|---|---|---|---|---|
| 1 | MINOR | The `E0_A1` fixture is not the final proxy-log line it is labelled as. Its `request_id` `c599c1a792e448038b809fdba58376b1` appears 0 times in the E/0 transcript (final line: `4c5aa15607e9419eb2269ae97826b601`, `main`, 200) and twice in `data/bench/gpu-ledger-step2.jsonl`; it is the ledger id from E-078 §4. The assertion it feeds (`E/0 a1` is not an infra attempt) still holds, so no outcome changes. | `tests/bench/test_step2_client_disconnect.py:23,28`; `data/bench/transcripts/s2-milestone/nesquena__hermes-webui-1818__E__0__a1.proxy.jsonl.zst`; `data/bench/gpu-ledger-step2.jsonl` | FIX-CODE: use `4c5aa156…` (or the real last line) as the fixture id, or fix the comment to say only four fixtures are verbatim log lines. |
| 2 | MINOR | The comment and progress-log S2 claim that aiohttp writes the exact text "from the server-side stream writer only" is overbroad. For a **bodyless** request the old proxy calls `ClientRequest.send()` → `writer.set_eof()` → `StreamWriter._write`, which raises the same `ClientConnectionResetError("Cannot write to closing transport")` with no body-path reword. Each pilot attempt has exactly one bodyless `GET /health` (`kind: None`), so an upstream-transport-closing failure there would log the same ambiguous 502 text. It cannot change settlement: `is_infra_attempt` only counts `main`/`compaction` requests, and every such request carries a body and goes through the reworded path. | `src/smallbench/step2/series.py:270-272`; `docs/progress-log.md` T-252 S2 bullet; aiohttp 3.14.5 `client_reqrep.py send()`/`http_writer.py _write`; `data/bench/transcripts/…/B__0__a1.proxy.jsonl.zst` (`{'GET': 1, 'POST': 151}`, one bodyless) | FIX-DOC: narrow the claim to "for requests with a body — which every main/compaction request is". No code change needed for settlement. |
| 3 | NOTE | "Not-counted attempts" lists every attempt except the effective one (`attempt is not eff`; `derive_settlement` counts `len(attempts) - 1`). If a unit's first attempt were a genuine infrastructure error and a later attempt effective, the earlier infra attempt would be listed both here and under "Infrastructure-error attempts". No unit in the pilot has that shape, so no current output is affected. | `src/smallbench/step2/report.py:63-72,652`; `src/smallbench/step2/series.py:388` | None now. If such a unit appears, exclude pre-effective infra attempts from this table (FIX-CODE) or amend the section's wording. |
| 4 | NOTE | The new "Not-counted attempts" report section has no unit test; it is exercised only by inspection (and the series is `STOPPED`, so `analyze_campaign` refuses to render a real report). Low risk: the render uses `.get` defaults and the derive count is covered by A2. | `src/smallbench/step2/report.py:652-671` | None required. Add a small render test if this output becomes load-bearing (FIX-CODE). |

No BLOCKER or MAJOR findings. The substantive acceptance claims hold: a downstream
disconnect is no longer an infrastructure error, real upstream failures keep R17's path,
and the recorded pilot settles B/0, E/0 and E/1 by their first non-infrastructure attempts
with `B/1` next.

## Task verdict

accepted

## What I did not verify

- The executor's chat reasoning (not available, by design).
- The literal per-test summary lines of my A1 re-run. `wf.sh accept` records only the
  output hash and byte count; run 2 exited 0 with 2287 bytes, the same size as run 1, but I
  did not capture the `1828 passed` / `47 passed` text. I separately verified A2–A4 by
  running their commands.
- That no GPU was used during the original executor session. I confirmed no `llama-server`
  is running, the series status is untouched since before the task, and no `data/` file
  changed; I did not audit the GPU ledger for the 21:55–22:02Z window.
- The proxy against a real (not test-stub) aiohttp client disconnect under production load;
  I relied on `effortctl/tests/test_proxy_disconnect.py`, which the A1 suite ran.
- The rendered "Not-counted attempts" report section on the pilot data: the series is
  `STOPPED` and `analyze_campaign` requires `COMPLETE`, so I checked the code path only.
- That the four recorded 502s are the only client-disconnect events in the pilot; I checked
  all five attempt transcripts and the five record files.
- My acceptance re-run appended run 2 to `.workflow/acceptance/T-252.json`, and `review-open`
  will touch kit state; these are left as the kit writes them, not committed by me.