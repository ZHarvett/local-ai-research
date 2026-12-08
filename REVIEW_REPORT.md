# Review T-207 (cycle 1)

## Model

deepseek-v4.1-flash-1017 — the same model configured for executor and reviewer
(`.workflow/config.toml: model_note`); reviewed adversarially from the committed tree at HEAD
`1c3715a` (work commit `afde00f`), re-deriving every acceptance item and reading the evidence
files and code, without the executor's reasoning.

## Acceptance verdicts

Re-ran `bash scripts/wf.sh accept T-207` myself (run 2, failures: 0). The evidence-file hashes
matched the record (`effortctl/docs/design.md` `93d1db264c7a`, `effortctl/docs/dependencies.md`
`686b40587319`). The A1/A2 output hashes differ from run 1 only because pytest prints its
duration; A3/A4 are byte-identical. One row per item:

| item | verdict | note |
|---|---|---|
| A1 | PASS | `source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"` → exit 0 in 314.6 s. Independently collected `1439/1444` root tests (`5 deselected`), matching the progress-log's 1439. The output hash changed only because of pytest timing text. |
| A2 | PASS | `uv run --package effortctl pytest -q effortctl/tests` → `39 passed, 1 deselected in 0.72s`, matching the claimed 39 fast tests; the one deselected is the slow timeout test. |
| A3 | PASS | `uv run ruff check effortctl && uv run ruff format --check effortctl` → `All checks passed!` / `17 files already formatted`. |
| A4 | PASS | `effortctl serve --help` lists `--reattach-reasoning`, `--strip-sampling`, `--enforce-effort`/`--effort-field`; `git ls-files -s` shows mode `100755` for `effortctl/scripts/rename.sh`; `effortctl/docs/dependencies.md` is non-empty. |
| A5 | PASS | Re-derived: byte-identical request/response forwarding (streaming and non-streaming) is covered by `test_forwarding.py`; `ClientTimeout(total=None, connect=10.0, sock_connect=10.0, sock_read=None)` plus the slow test (I re-ran it: `1 passed in 360.09s`) cover the timeout; `test_logging.py` proves no headers/Authorization in the log; `test_policy.py`/`test_flags.py` prove policy and flag changes are limited to the allowed fields; `test_rename.py` runs the script on a copy and the copy's tests pass; names are defined in `pyproject.toml` + the package directory; dependencies were re-checked against `uv.lock` (upload times) and PyPI (aiohttp 3.14.5 is the newest release and requires Python `>=3.10`; all eight closure packages are permissively licensed). Caveats are findings F-1/F-2; the health endpoint is deliberately not logged (documented at `effortctl/docs/design.md:194` and tested), which I read as "per forwarded request". |

## Findings

| id | severity | action | evidence | required action |
|---|---|---|---|---|
| F-1 | MINOR | FIX-DOC | `effortctl/docs/design.md:185-189`; `tools/check_doc_numbers.py` | `uv run python tools/check_doc_numbers.py effortctl/docs/design.md` exits 1: `360.15`, `0.059` and `0.100` are not in the named sources, and only the line carrying the `<!-- derived: -->` marker is exempt. Move those numbers onto derived-marked lines or cite a measurement file. `effortctl/docs/dependencies.md` also fails the same checker on the `2.0` inside `Apache-2.0` and on `3.10`; if the convention applies there, add a derived marker or source. |
| F-2 | MINOR | FIX-CODE | `effortctl/src/effortctl/cli.py:21,45-46`; `effortctl/docs/design.md:44`; card S2 | The card's `serve` signature shows `--policy FILE` unbracketed; the CLI requires it only in policy mode. In passthrough without a policy, the D31 turn class is computed with the default compaction purpose and no error patterns, so the logged class can differ from the intended classifier. Either require `--policy` in both modes (one line) or record the deviation as a decision. |
| F-3 | NOTE | FIX-DOC | `docs/progress-log.md:1301-1311`; `docs/plans/step-0-baseline.md:817-819` | §12.5 asks for date, WP, status, commit, key results and open issues; the T-207 entry has no commit hash and no explicit open-issues line. Add the work commit `afde00f` (or the acceptance commit) and the open issues (T-215 fills the level/switching placeholders). The same omission exists on earlier entries, so this is consistency, not a T-207 regression. |
| F-4 | NOTE | FIX-CODE | `effortctl/src/effortctl/proxy.py:349,382-385` | If the upstream drops after the SSE response has been prepared, the `except` builds a new `web.Response` even though headers were already sent; aiohttp cannot send a second response, and the 502 log would contradict the partial stream. Not exercised by the acceptance tests and outside the card's items. Guard on `result.prepared` (close the stream instead) if this path matters. |

No BLOCKER or MAJOR findings. The evidence content supports the acceptance claims: the
byte-identical forwarding, log schema, policy constraint, flag constraints and rename-on-a-copy
claims are each backed by tests I re-ran; the dependency dates and licences match
`uv.lock`/PyPI; the evidence hashes still match after re-running acceptance; and the
six-minute-silence claim is independently reproduced.

## Task verdict

accepted

## What I did not verify

- Did not read or ask for the executor's chat reasoning (unavailable by design).
- Did not independently re-measure the added-latency figures in `effortctl/docs/design.md:187-189`
  (`0.059`, `0.153`, `0.093`, `0.100` ms): the repo has no harness or raw sample for that
  measurement, so I took the numbers on trust. The `360.15 s` slow-test claim *was*
  independently re-run (`1 passed in 360.09s`).
- Did not exercise the mid-stream upstream-disconnect path (F-4), the 64 MiB body boundary,
  non-JSON bodies, HEAD/PUT/DELETE, or a real llama-server; only the stub upstream and code
  reading were used.
- Did not run the inert `effortctl/.github/workflows/ci.yml` (it only becomes active at the
  tool-repo split).
- A1's printed test counts are not stored by the acceptance tool (hash and byte count only).
  I independently collected `1439/1444` root tests and A1 exited 0, but I did not read the
  command's exact output text.
- Did not query PyPI for the seven non-aiohttp packages; I checked their licence fields in the
  installed metadata and their upload times in `uv.lock`, which match `dependencies.md`.
- Did not decide whether the card's "one JSON line per request" was meant to include
  `GET /effortctl/health`; it is deliberately excluded and documented, and the test enforces it.