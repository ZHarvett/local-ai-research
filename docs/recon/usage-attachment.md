# Step 1 per-request usage attachment — the bug T-204 documents

Date: 2026-12-08. Read-only over Step 1's committed records; no GPU and no container.

<!-- sources: src/smallbench/agents/dsh.py, src/smallbench/run/unit.py, src/smallpc/requests.py, data/bench/runs/milestone/agronholm__anyio-1134__S__0__a1.json, data/bench/analysis/step1-usage-rematched.jsonl, docs/recon/step1-agent-time-analysis.md -->

## Where the attachment happens

Step 1 attaches dsh's per-step usage to llama-server requests in two places:

- `src/smallpc/requests.py:98-106` classifies the requests: for dsh it takes the
  `main_steps` largest prompts as main and the rest as auxiliary. The sort key is
  `r["prompt_total"] or 0`, and `prompt_total` is null in every Step 1 milestone request
  (`src/smallpc/requests.py:64-71` builds it from the server log's `prompt_total`). All keys
  are then 0, the stable sort keeps arrival order, and "the largest prompts" degenerates to
  "the first `main_steps` requests".
- `src/smallbench/agents/dsh.py:176-191` (`attach_usage`, called at
  `src/smallbench/run/unit.py:605-608`) sorts the requests classified main by `order` and zip-
  pairs the k-th main request with the k-th `step_end` usage.

Any title or compaction request that arrives early is therefore classified main (it is among
the first `main_steps` requests), and every later main request is attached to the previous
step's usage. Auxiliary requests always get `usage: null`.

## Definition used (A55)

The Step 1 agent-time analysis (`docs/recon/step1-agent-time-analysis.md`, Method) uses the
172 effective records: one per (task, arm, index), the newest non-infrastructure-error attempt.
Over those records, a run counts when the usage attached to any request, of any kind, disagrees
with that request's `(prompt_n, predicted_n)`; the comparison is
`(inputTokens, outputTokens)` of the attached usage against those two server fields.

## Result

The recomputed count is **166 of 172 effective runs**, with **12,623 of 13,786 attached
usages** disagreeing. This reproduces the analysis's figure, so no escalation is raised.

## One example

`data/bench/runs/milestone/agronholm__anyio-1134__S__0__a1.json`, request `task` 0, `kind`
`main`: the server reports `prompt_n` 543 and `predicted_n` 82, while the attached usage is
`inputTokens` 6797 and `outputTokens` 148. That pair is the `(prompt_n, predicted_n)` of
request `task` 2, so the attachment is shifted by one request.

## Re-match (`step1extra rematch`)

The command `src/smallbench/usage_match.py` (group `src/smallbench/commands/step1extra.py`)
pairs every request with the step usage whose `(inputTokens, outputTokens)` equals its
`(prompt_n, predicted_n)`, ignoring Step 1's stored attachment. It reads the 172 records that
carry a transcript; the 32 infrastructure-error attempts have none and are skipped. Across the
14,384 requests it writes 13,710 matched, 598 unmatched and 76 ambiguous pairs (more than one
usage with the same counts) to `data/bench/analysis/step1-usage-rematched.jsonl`. The command
checks each record's parsed step count against `usage_totals.steps` (all 172 agree) and the
tests cover a non-zero cache read, a duplicate key, a missing usage and a compaction request
between main steps.

## Reproduction of the bug count

```bash
python3 - <<'PY'
import json, glob, collections
recs = [json.load(open(f)) for f in glob.glob('data/bench/runs/milestone/*__*__*__a*.json')]
units = collections.defaultdict(list)
for r in recs:
    units[(r['task'], r['arm'], r['index'])].append(r)
eff = [[a for a in v if a['outcome'] != 'infrastructure-error'][-1] for v in units.values()]
bad_runs = bad_usages = attached = 0
for r in eff:
    bad = False
    for q in r['requests']:
        u = q.get('usage')
        if u is None:
            continue
        attached += 1
        if (u.get('inputTokens'), u.get('outputTokens')) != (q['prompt_n'], q['predicted_n']):
            bad_usages += 1
            bad = True
    bad_runs += bad
print('effective runs', len(eff))
print('runs with a disagreeing attachment', bad_runs)
print('disagreeing attached usages', bad_usages, 'of', attached)
PY
# effective runs 172
# runs with a disagreeing attachment 166
# disagreeing attached usages 12623 of 13786
```