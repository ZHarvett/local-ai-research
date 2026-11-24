# Admission validator and image manager (T-107)

<!-- sources: data/bench/admission/records.jsonl, data/bench/images/index.json, data/bench/sources/spike-task.json, configs/bench/limits.toml, data/bench/cache/sources/image-sizes-first100.json, docs/recon/runner-spike.md, docs/recon/tier-a-source.md -->

Recorded 2026-11-24. Executor: see docs/recon/executor-model.txt (D18).

## What runs

- `smallbench admit run` works through `data/bench/sources/candidates.json` in the D12
  order (the E-018 pool, 215 ids, seed 20261116; the loader reproduces
  `configs/bench/pool-2026.txt` exactly and refuses any mismatch). For each candidate it
  gets the image through the image manager and runs R15 (a)–(g). It stops when 10 dev and
  60 milestone tasks are admitted, or 100 candidates have been processed, or the list ends;
  it is resumable (processed tasks are skipped), sleeps while a benchmark night
  (`pgrep -f 'smallbench campaign run'`) or a llama-server (`pgrep -x llama-server`) runs,
  and prints `HEARTBEAT <utc> op=<operation>` every 60 seconds.
- `smallbench admit status` prints one line
  `ADMISSION <NOT-STARTED|RUNNING|STOPPED|COMPLETE> processed=<n> admitted=<n> dev=<n> milestone=<n> rejected=<n> reason=<word>`.
  `smallbench admit verify` is read-only and exits 0 only if the status is COMPLETE and
  every dev and milestone record passes all of R15.
- `smallbench images status` prints one line
  `IMAGES ssd_gb=<x.x> archive_gb=<x.x> archived=<n>`.
- Sets (D12): admitted tasks fill dev first (at most 2 per repository, 10 total), then
  milestone (at most 3 per repository, 60 total); a task that would break a repository
  limit is offered to the next set. The milestone order is the campaign order. An
  admitted task that fits neither set (dev full and the milestone repository cap blocks
  it) is recorded `admitted` with `set=null`: it consumes a processed slot and an archive
  save but joins no set.

## The R15 checks

Evaluation uses the source's own `tests/test.sh`, `tests/parser.py` and `tests/config.json`
(the mechanism of the T-106 S6 re-run), fetched with the pinned Harbor CLI
(`harbor download swe-rebench/<id>`, HOME redirected to /tmp). The reference solution is
applied by the source's own `solution/solve.sh`. The parser's resolved rule is R8's: every
FAIL_TO_PASS and every PASS_TO_PASS test passes (PASSED or XFAIL).

| Check | What it does |
|---|---|
| a | 3 no-change runs: every FAIL_TO_PASS test fails (FAILED or ERROR) in each |
| b | 3 reference-solution runs: resolved (all F2P and P2P pass) in each |
| c | the per-test status maps are identical across the 3 reruns of each kind |
| d | the agent text is the problem statement only, and no reference-solution line of 20 or more characters appears in it |
| e | the pinned dsh starts inside the image with the mounted Node runtime and dsh install (both read-only) and prints 0.2.1-rc.5 |
| f | the image is at most 10 GB uncompressed (`docker image inspect`), its image id and registry digest are recorded, and it is saved to the archive |
| g | the repository at the image's working directory is at the task's base commit (`git rev-parse HEAD`) |

R15 d reading: a patch line "appears" in the agent text with its diff marker (`+`, `-` or
space) removed; `+++`/`---` headers are skipped; the check is a substring test of the
remaining line (>= 20 characters) in the problem statement. Only line numbers are recorded
in the admission record, never patch text (D17).

Every check container is started with `docker run -d --network none --cpus 2
--cpu-shares 256 --label smallbench=admit` (plus `--blkio-weight 100` where the host
cgroup v2 io controller supports it); test commands inside run under `nice -n 10` (and
`ionice -c 3` where the image has ionice), wrapped in the task's own verifier timeout.
At most `max_parallel_containers` (2) containers run at once. The docker-marked tests
prove the settings on the real spike image: cpu.weight below the default 100, cpu.max
quota 200000 (2 cpus), nice value 10, io.weight 100, and no eth0 (loopback only).

## The image manager (D16, R17)

`src/smallbench/images/` is the only code that pulls, saves, loads or removes images.
Every operation holds `.locks/docker-images.lock`.

- Pulls retry 3 times, after 1, 5 and 15 minutes (R17), then count as a failure.
- Docker's total SSD use (`docker system df`: images, containers, volumes, build cache)
  is kept under `docker_ssd_cap_gb` (40). Containers carry the `smallbench` label; pulled
  images cannot carry a Docker label, so the manager's `data/bench/images/index.json` is
  the label list for images. Eviction removes only least-recently-used index-listed images
  and stopped smallbench-labelled containers; anything unlabelled is counted as fixed and
  never touched. If the cap cannot be kept, the operation stops with the reason `ssd-cap`.
- An image whose uncompressed size exceeds `image_max_gb` (10) is rejected and removed.
- Each admitted image is saved once to `/mnt/hdd/local-ai-docker-archive/<image id>.tar.zst`
  (`docker save | zstd -3 -T0`), with its SHA-256 and size in the index — only while
  `mountpoint -q /mnt/hdd` succeeds, and only under the smaller of `archive_cap_gb` (400)
  and the HDD's free space minus `archive_free_margin_gb` (20). The space check reserves
  the uncompressed size (an upper bound on the compressed file), so it can never overshoot.
- A load from the archive verifies the file's SHA-256 and the loaded image id; on any
  mismatch the file is deleted and the image is pulled again, and the pull must match the
  recorded image id. A successful load puts the image on the SSD, so it enforces the SSD
  cap too (evict LRU / `ssd-cap`), exactly as on the pull path. An evicted archived image
  keeps its index entry (the archive stays valid and re-loadable); only unarchived images
  are dropped from the index.
- The registry digest comes from `docker image inspect` RepoDigests after a pull, falling
  back to the registry manifest API with an anonymous token (the T-106 S2 method).

## Admission record format

One append-only JSON line per processed candidate in `data/bench/admission/records.jsonl`
(never overwritten; a resume skips processed tasks):

```
time, task, repository, verdict (admitted|rejected), set (dev|milestone|null),
checks {a..g: {pass, ...detail}}, image_id, registry_digest, size_bytes, licence,
minutes, reason (only on error)
```

Check details carry counts and statuses, never dataset text: a/b keep per-run test-status
counts and the resolved flag; c keeps the identical-result flags; d keeps the leak count
and line numbers; e the printed version; f the id, digest, size and archive entry; g the
observed and expected commit. Full per-test reports stay in the gitignored cache
(`data/bench/cache/admission/<task>/run-<k>.json`).

Schema note: the first two records (pandas, tespy) were written before the D17 fix and
carry `d: {pass, leaked_lines: []}` (empty — no leak). The `leak_count` /
`leak_line_numbers` format described above applies from the D17 fix onward. Append-only
was respected: those two records were not rewritten.

## Measured run: the first three candidates (S5)

Detached job `data/logs/jobs/t107-admit-first3b-20261124T114313Z` (the first attempt
`t107-admit-first3-20261124T113922Z` was stopped after two records to load a D17 fix —
records store leak line numbers, not patch text; the resume skipped the two processed
tasks). The candidates are the first three lines of the D12 order; they become the first
records of the admission job. T-112 resumes the full list.

Pre-release tasks, contamination not excluded (E-018 rule 1).

| Task | Verdict | Set | Minutes | a | b | c | d | e | f | g |
|---|---|---|---|---|---|---|---|---|---|---|
| pandas-dev__pandas-64104 | admitted | dev | 0.13 | pass | pass | pass | pass | pass | pass | pass |
| oemof__tespy-921 | admitted | dev | 1.46 | pass | pass | pass | pass | pass | pass | pass |
| keras-team__keras-22642 | rejected | — | 3.12 | — | — | — | — | — | fail | — |

Minutes are the record's `minutes` field (image get + all checks; the pandas image was
already local from the spike, tespy's was pulled and archived during its run). The keras
image is 14115176463 B uncompressed (14.1 GB <!-- derived: record reason, bytes / 1e9 -->),
over the 10 GB cap: it was pulled (4.33 GB compressed <!-- derived: image-sizes-first100.json keras entry / 1e9 -->),
rejected by R15 f and removed, so no other check could run; the record carries the size
error as every check's detail and as its reason. This is the cap working as written, not
an infrastructure error.

Space after the run (the two status lines, verbatim):

```
ADMISSION STOPPED processed=3 admitted=2 dev=2 milestone=0 rejected=1 reason=end-of-list
IMAGES ssd_gb=7.6 archive_gb=3.3 archived=2
```

The archive holds the two admitted images: pandas 1678061800 B and tespy 1612100832 B
compressed (index.json). The SSD total counts shared base layers once; the unlabelled
spike-era Harbor build image and hello-world are counted as fixed and were not touched.
`admit verify` exits 1 here, correctly: the job is STOPPED (3 of 215 candidates processed),
not COMPLETE.

## Expected total download

T-104's S2 10-image D12 sample was not applicable (the D11 pool was empty then); its
registry-API capability is recorded in `docs/recon/tier-a-source.md` §3 and
`data/bench/sources/inventory.json`. Using that capability, the compressed download sizes
(`hub.docker.com` tag API `images[0].size`, equal to the registry compressed layer sum)
were fetched for the first 100 candidates in D12 order — the admission processing cap —
into `data/bench/cache/sources/image-sizes-first100.json` (2026-11-24, 100 sizes, 0 errors):

- Expected total: 183.1 GB compressed. <!-- derived: sum of sizes.compressed_bytes / 1e9 -->
- Mean 1.83 GB, max 7.53 GB per image. <!-- derived: mean and max of sizes.compressed_bytes / 1e9 -->

This sits inside D19's expected 100–250 GB for the step. The spike image
(pandas-dev__pandas-64104, 1.70 GB compressed <!-- derived: spike-task.json compressed_download_bytes / 1e9 -->)
is already archived, so the remaining pull traffic is correspondingly lower. An image
whose uncompressed size exceeds 10 GB is rejected after its pull (R15 f); the compressed
maximum alone does not decide admission.
