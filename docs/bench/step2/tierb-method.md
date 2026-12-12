# Tier B generation method (T-208)

Date: 2026-12-08. Executor: see docs/recon/executor-model.txt (D27).

<!-- sources: src/smallbench/tierb/job.py, src/smallbench/tierb/checks.py, src/smallbench/tierb/mutate.py, src/smallbench/tierb/scan_blocks.py, src/smallbench/tierb/sets.py, src/smallbench/tierb/hub.py, src/smallbench/commands/tierb.py, src/smallbench/images/tierb.py, tests/bench/test_tierb_hub.py, tests/bench/test_tierb_sets.py, docs/recon/step2/swe-smith.md -->

D25 builds Tier B tasks SWE-smith-style. S1 found SWE-smith unusable as an isolated
tool: its generators need a registered profile and a network clone of its own mirror,
and 51 of our 52 candidate repositories have no profile at all (docs/recon/step2/swe-smith.md).
The job therefore uses a small standard-library AST mutator of its own, in
`src/smallbench/tierb/mutate.py`, with D25's kinds.

## Inputs and order

- Candidate repositories are those of `data/bench/sets/dev.json` and
  `data/bench/sets/milestone.json` whose licence is in D17's permissive list
  (MIT, BSD-2-Clause, BSD-3-Clause, Apache-2.0, ISC, Unlicense, 0BSD, Zlib,
  PSF-2.0). One task per repository is the source task: the first one in dev then
  milestone order. The reserved pool is never read.
- Repositories are shuffled with the public seed 20261208. The newest admission
  record per task supplies the base commit (the append-only file's newest line wins).
- The admitted image runs as given: the job loads it through the image manager,
  verifies `git rev-parse HEAD` is the admitted base commit, and copies the
  checkout out of the container to generate mutations. It does not download an
  image and does not use a task outside the two sets.
- The task's own test command is read from its pinned Harbor task files
  (`tests/test.sh`, `tests/config.json` under data/bench/cache/hub/): the last
  pytest line's test files, its conda environment name (if it names one) and its
  `uv run` / `python -m` prefix. Tests run with
  `timeout 600 <prefix> pytest <the same files> -q --tb=short -rA -p no:cacheprovider
  --continue-on-collection-errors`; the short summary gives exact node ids.

## The mutation search

For each repository the job lists the passing tests with the task's own test
command. Mutation targets are, in order: the source files the task's own reference
patch touched (they are certainly exercised by its tests), then the source modules
the test files import (a static coverage proxy; the images have no coverage
package). If neither resolves, the first files of the checkout are used.

One fault is injected per candidate, inside one function, by D25's kinds:

| kind | change |
|---|---|
| operator_swap | the first binary, comparison or boolean operator swapped (+ with -, < with <=, == with !=, and with or, is with is not, in with not in) |
| off_by_one | the first integer constant incremented by one |
| removed_condition | the first `if` test replaced by `True` |
| swapped_arguments | the first call with two or more positional arguments has them swapped |
| wrong_default | the first literal default of the function changed (int +1, bool flipped, string suffixed) |
| removed_statement | the first assignment or expression statement of the function removed |

The mutated function is unparsed and spliced back by line range, so the rest of the
file keeps its formatting and comments. The candidate keeps the full original and
mutated file, a unified bug patch, and its reference fix (the reverse patch).

## Validation

A candidate is kept only if all of these hold in the admitted image:

- at least 1 and at most 50 tests that passed in the baseline run fail, with the
  same per-test status map in 3 reruns (changed under E-043: a test that already
  fails at baseline never counts as broken by the mutation);
- applying the reference fix (the original file restored) makes every failing test
  pass, with the same status map in 3 reruns.

FAIL_TO_PASS is the set of baseline-passing tests the bug breaks and the fix
restores; PASS_TO_PASS is the baseline-passing tests that pass in both states.
Tests that already fail at baseline are in neither list and are recorded as
`baseline_failing` (changed under E-043).
The failing tests' names and assertion lines are kept for the problem-statement
writer, with traceback frames in the changed file removed. No code of the fix is
kept in that text.

## The image

For a kept candidate the job builds a new image from the admitted image
(`build_tierb` in `src/smallbench/images/tierb.py`): the mutated file is copied into
the checkout, then the repository's history is replaced with one orphan root commit
holding the bugged tree, every other ref (branches, tags, remote-tracking refs,
stash) is deleted, `ORIG_HEAD` is removed, the reflog is expired,
`git gc --prune=now` runs, and every `__pycache__` directory is removed. The commit
is labelled `smallbench=tierb` and its index entry is written to the job directory's
own index, never to data/bench/images/index.json. The image is saved once to the
archive with its SHA-256, then removed from the SSD (the index keeps its record).

Tier B repositories have no history: a single root commit, and the original base
commit object is gone. Unlike Tier A, the working tree is not backed by the
repository's own history.

## R31 checks on the built image

Every kept candidate is checked in fresh containers from the built image:

- (a) 3 no-change runs: every FAIL_TO_PASS test fails (FAILED or ERROR) in each;
- (b) 3 reference-fix runs: every FAIL_TO_PASS and PASS_TO_PASS test passes in each;
- (c) the per-test status maps are identical across the 3 reruns of each state;
- (e) the pinned dsh starts with the mounted Node runtime and prints the version
  D27 fixes;
- (f) the image is at most the R15 cap uncompressed and its archive entry exists;
- (g) HEAD is the recorded root commit and the working tree is clean;
- (h) `git rev-list --all --count` prints 1; the original base commit cannot be
  resolved; reflog and stash list are empty; there is no `ORIG_HEAD`; `git fsck
  --unreachable` reports nothing; the HEAD branch is the only ref; no `__pycache__`
  directory exists; among files of the original's size on the whole container
  filesystem (except /proc, /sys and /dev) no file has the original's SHA-256; and
  among files that are not tracked by the repository no file contains a restored
  block (a line the reference fix restores with its neighbours, whitespace stripped,
  and at least 20 non-whitespace characters).

A candidate rejected by these checks records the first failing sub-check as its
reason, `r31-failed-<letter>` (for example `r31-failed-h`) (changed under E-043).

At most 2 validated candidates are taken per repository and at most 8 candidates
are attempted per repository. The job stops at 20 validated candidates or 160
processed candidates (changed under E-043: the limit was 60).

## State, limits and the GPU

All state is under `/mnt/data/local-ai-research/data/bench/cache/tierb-job/`
(gitignored, main checkout): `status.txt` (one status line, written atomically when
it changes), `heartbeat.txt` (every 60 seconds, also while asleep), `pid.txt`,
`job.log`, `records.jsonl` (one line per processed candidate, append-only),
`index.json` (built images) and one directory per candidate with the bug patch, the
fix, the test lists and the check results. The job is resumable: recorded candidate
ids are skipped and a repository already at its validated or attempt limit is not
touched again. It holds no kit lock.

The job finds the main checkout as the parent of the absolute git-common-dir
(rule 4), so a job started from its code copy uses the main checkout's GPU lock,
GPU-busy flag, image-manager lock and image index.

Before every test-suite run and every container or image operation the job checks
the GPU lock, an unexpired `data/bench/cache/gpu-busy` flag, llama-server, an
effortctl proxy and a series session; if any is present it sleeps for 30 seconds
and checks again. Every test-suite run and every container or image operation is
bounded to 10 minutes; a timed-out candidate is rejected. No kit lock is taken, so
the job never blocks a measurement; it only sleeps.

The status line is

```
TIERB <NOT-STARTED|RUNNING|STOPPED|COMPLETE> processed=<n> validated=<n> rejected=<n> reason=<word>
```

`COMPLETE` means reason `target` (20 validated) or `candidate-limit` (160 processed
and at least 10 validated); `STOPPED` means `too-few` (160 processed and fewer than
10 validated) or another stop word (changed under E-043: the limit was 60). A
status file that says RUNNING with a heartbeat older than 10 minutes and no job
process is reported as STOPPED with
reason `stale`. `smallbench tierb status` prints the line; a missing status file is
`TIERB NOT-STARTED processed=0 validated=0 rejected=0 reason=none`.

## The Tier B set and its commands (T-248)

T-220 appends one record per candidate to `data/bench/admission/tierb-records.jsonl`
(append-only; the newest record per task wins). A record's `task` is the Tier B
task id (the job's candidate label, for example `<source task>-000`), and it also
carries `source_task`, `repository`, `image_id`, `licence`, `verdict` and `checks`
(R31's letters a to i). An admission is a record whose verdict is `admitted` with
every check recorded as passing.

`uv run python -m smallbench tierb sets` writes `data/bench/sets/tierb.json`:
`tasks` (objects with `id`, `repository`, `image_id`, `licence` and `source_task`,
for the admitted tasks in the records file's order, which is the seed-20261208
admission order), `records` and `records_file` (both
`data/bench/admission/tierb-records.jsonl`; `records` is the key the Step 2
campaign loader reads) and `sha256` over the canonical JSON of the list. It prints `TIERB SETS tasks=<n>` and
refuses, with `TIERB SETS refused: no Tier B task is admitted`, when no task is
admitted.

`uv run python -m smallbench tierb verify` prints `TIERB SETS OK` and exits 0 only
if those keys and shapes are present, the sha256 matches the list, `records` and
`records_file` both name the records file, every listed task's newest record is an admission with
R31's a to i recorded as passing, the task's `image_id` matches that record and is
in `data/bench/images/index.json`, the record's `hub_dir` is the task's own hub
`data/bench/cache/tierb-hubs/<id>/` and its `hub_sha256` matches that hub's files,
the per-task files below exist, no admitted record is missing from the list and no
id repeats. Otherwise it prints each
problem, one per line, and exits non-zero.

Each admitted task's directory `data/bench/tierb/<id>/` holds these exact file
names; they are the contract T-220 writes and `tierb verify` checks:

| file | content |
|---|---|
| `statement.md` | the problem statement |
| `bug.patch` | the injected bug as a unified patch |
| `fix.patch` | the reference fix (the reverse patch) |
| `fail_to_pass.json` | the FAIL_TO_PASS test node ids |
| `pass_to_pass.json` | the PASS_TO_PASS test node ids |
| `source_task.txt` | the source task id |
| `licence.txt` | the repository's licence |
| `generation_date.txt` | the generation date |

T-248 tests both commands on fixtures only; T-220 runs them on the real records.

## The per-task hub (T-249, E-073)

The Step 2 loader reads a unit's problem statement, test lists and test runner
from `hub_dir` (`src/smallbench/step2/loader.py`). Pointing `hub_dir` at the source
task's Harbor hub would run the unit with the source task's statement, test lists
and test patch; the source `tests/test.sh` also checks out the source base commit,
which R31 (h) removed from every Tier B image. E-073 therefore gives every Tier B
task a hub of its own.

`uv run python -m smallbench tierb hub <id>` writes
`data/bench/cache/tierb-hubs/<id>/` (gitignored operational state, rule 3) from the
committed `data/bench/tierb/<id>/` files and the source task's local hub under
`data/bench/cache/hub/`. It never downloads: a missing source hub is an error.

| path | content |
|---|---|
| `tests/config.json` | the source config with `problem_statement` from `statement.md` and `FAIL_TO_PASS` / `PASS_TO_PASS` from the task's JSON files |
| `tests/test.sh` | the pytest command the generation job validated (`src/smallbench/tierb/job.py`): the source command's test files, conda environment and `uv run` / `python -m` prefix, under `timeout 600 nice -n 10`, with **no** source checkout and **no** source test patch; its output goes to `LOG_FILE` and then through `parser.py` |
| `tests/parser.py` | copied unchanged from the source hub (environment only) |
| `task.toml` | copied unchanged from the source hub (environment only) |
| `environment/` | copied unchanged from the source hub (environment only) |

The command prints `TIERB HUB <id> sha256=<hex>`. The SHA-256 is over the hub's
files in sorted relative-path order, each file contributing its relative path, a
NUL byte, its bytes and another NUL byte; the build is deterministic, so the same
committed data and source hub give the same hash.

`uv run python -m smallbench tierb hub <id> --check` rebuilds the hub and runs the
unit's evaluation through the Step 2 loader and the same `run/eval.py` path a
measurement uses, in fresh `--network none` containers from the Tier B image, CPU
only and with no server:

- first with no patch: every FAIL_TO_PASS test must fail and every PASS_TO_PASS
  test must pass (the bug's state);
- then with `data/bench/tierb/<id>/fix.patch` applied: every test in both lists
  must pass.

It prints `TIERB-HUB <id> bug_fail=<a>/<n> bug_pass=<b>/<m> fix_pass=<c>/<k>
verdict=<OK|FAIL>` and exits non-zero unless all three counts are complete. The
image is loaded from the shared archive when it is not local; nothing is pulled.
The check writes nothing under `data/bench` outside the gitignored cache, and it
writes no admission record and no set file: T-220 appends the record with the
hub's `hub_dir` and `hub_sha256` after the check gives `verdict=OK` (E-073 rule 4).

## What this method does not do

The job only generates and validates candidates. Problem statements are written by
a fresh subagent, reviewed by a second fresh subagent and admitted by T-220 (R31
(d) and (i)); T-220 also writes the Tier B set and the campaign plans. No generated
figure is a measurement result.