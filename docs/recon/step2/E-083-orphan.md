# E-083 orphaned attempt moved aside — T-255 S3

Date: 2026-12-18. The orphaned attempt `astropy__astropy-19438__E__1__a1` was moved, never
deleted, into `data/bench/cache/superseded/E-083/`, keeping each path relative to the repo.
No record, ledger line or series state was edited. A search of the repo, `/tmp` and
`/dev/shm` found no transcript or scratch directory named for this attempt besides the two
paths below.

## Moved paths

| source path | moved path | size (bytes) |
|---|---|---:|
| `data/bench/cache/runs/s2-milestone/astropy__astropy-19438__E__1__a1` | `data/bench/cache/superseded/E-083/data/bench/cache/runs/s2-milestone/astropy__astropy-19438__E__1__a1` | 97,456,778 |
| `data/logs/step2-s2-milestone__astropy__astropy-19438__E__1__a1` | `data/bench/cache/superseded/E-083/data/logs/step2-s2-milestone__astropy__astropy-19438__E__1__a1` | 248,873 |

Sizes are `du -sb` apparent byte totals of the moved directories.

## Attempt log hashes

- `proxy.jsonl` (in the moved run directory):
  `3676033859258ba4fbb87a8e5af17f41155fa7995acf31ff81ba879a20ff3d84`
- dsh session log file
  `session-logs/--testbed--/session-9a673d12-2c45-42c5-aa38-a6dba541ff23/session.v4.jsonl.zstd`
  (in the moved run directory):
  `284730b4bf41ef3a939d70fd0a634f1f9d3257f4ce5dc8fae689e311c6c311bc`

For completeness, the moved server log `server.log` has sha256
`bafd14e6146b7f8030b849b1572d27cbf913a9b27ca2d173a3ab75db6b51b7d5`, and the two runner
session logs named in E-083 have sha256
`b19560ece22ec9df2b623c84b248199ab069819d66c341008e5d144a7628dd59`
(`/tmp/local-ai-research-step2-dV6kEM/session.log`) and
`97632ed1f037aa4644490cd5332dfc2946839900a839ddadefd4416d78672f80`
(`/tmp/local-ai-research-step2-I8GXBd/session.log`).

## Ledger lines 854 and 855

Line 854 (id `501a39de234a4dd5a6bbe2d30421cfb2`):

```json
{"time": "2026-12-16T22:32:55+00:00", "kind": "milestone", "id": "501a39de234a4dd5a6bbe2d30421cfb2", "what": "run s2-milestone/astropy__astropy-19438__E__1__a1", "campaign": "s2-milestone", "reserve_minutes": 50.0, "executor_model": "deepseek-v4.1-flash-1017", "op": "start"}
```

Line 855 (id `501a39de234a4dd5a6bbe2d30421cfb2`):

```json
{"time": "2026-12-16T23:18:12+00:00", "kind": "milestone", "id": "501a39de234a4dd5a6bbe2d30421cfb2", "seconds": 2717.0, "executor_model": "deepseek-v4.1-flash-1017", "op": "end"}
```

## Last lines of the two session logs named in E-083

`/tmp/local-ai-research-step2-dV6kEM/session.log`:

```text
RECORD astropy__astropy-19438__E__0__a1 outcome=resolved limit=None
RECORD astropy__astropy-19438__B__0__a1 outcome=unresolved limit=None
RECORD astropy__astropy-19438__B__1__a1 outcome=unresolved limit=None
SESSION-STOP series=s2-measured status=STOPPED reason=none branch=none unit=- attempt=-
run: 'utf-8' codec can't decode byte 0xe0 in position 8997: invalid continuation byte
```

`/tmp/local-ai-research-step2-I8GXBd/session.log`:

```text
REFUSE leftover run directory: /mnt/data/local-ai-research/data/bench/cache/runs/s2-milestone/astropy__astropy-19438__E__1__a1
SESSION-STOP series=s2-measured status=ESCALATE reason=escalate-config branch=escalate-config unit=- attempt=-
```

## Series derive

`uv run python -m smallbench step2 series derive s2-measured`:

```text
DERIVED settled=159 excluded=0 not_counted=2 next=astropy__astropy-19438/E/1
```