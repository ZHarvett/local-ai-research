# T-104 — Tier A source inventory

<!-- sources: data/bench/sources/inventory.json, configs/bench/sources.toml -->

Read-only network inventory of the two Tier A candidate sources named by decision D11,
run 2026-11-23 UTC (local 2026-11-24). Python stdlib urllib and curl only; no login, no
image pull, no new dependency, no file over 100 MB. Counts and sizes are in
data/bench/sources/inventory.json; the D11 outcome is in configs/bench/sources.toml.
Every count below is copied from that inventory, which records the endpoint, the reading
date and the fetch job for each number.

Candidate definition (D11): a Python task created on or after 2026-08-20 (after Ornith's
release on 19 August 2026) that names a pre-built public Docker image. The creation-date
field is `created_at` (the pull-request creation date) in every source that has one;
dates are compared as UTC calendar dates.

## 1. SWE-rebench

Locations read: the Hugging Face dataset nebius/SWE-rebench-leaderboard, the Harbor Hub
dataset swe-rebench/swe-rebench-leaderboard, and the swe-rebench.com leaderboard.

- Licence: cc-by-4.0 (README and HF tags). Attribution it asks for: cite the paper
  (Badertdinov et al., arXiv:2505.20411, bibtex in the README), link the dataset, indicate
  changes; the README also asks users to respect each task repository's own licence.
- Creation-date field: `created_at`, string `YYYY-MM-DD HH:MM:SS`.
- Repository-licence field: NONE in the data. The README schema table lists
  `license_name`, but the actual schema (HF cardData and all 860 fetched rows) has no
  licence field. Per-repo licences must be obtained elsewhere (R15 already requires the
  admission record to carry the repository licence).
- Image registry and naming: Docker Hub, namespace `swerebench` (8127 public repositories
  in the namespace). Every row names
  `swerebench/sweb.eval.x86_64.<owner-lowercase>_1776_<repo-name>-<pr-number>:latest`
  (`docker_image` and `image_name` identical; all 860 non-empty).

Splits and windows (HF `/size` endpoint; row counts):

| Split | Tasks | | Split | Tasks |
|---|---|---|---|---|
| test | 860 | | 2025_08 | 52 |
| 2025_01 | 109 | | 2025_09 | 50 |
| 2025_02 | 76 | | 2025_10 | 51 |
| 2025_03 | 62 | | 2025_11 | 47 |
| 2025_04 | 40 | | 2025_12 | 48 |
| 2025_05 | 40 | | 2026_01 | 48 |
| 2025_06 | 40 | | 2026_02 | 57 |
| 2025_07 | 30 | | 2026_03 | 110 |

The 15 monthly splits sum to 860 and are release batches, not strict created_at-month
partitions: the batch named 2026_03 (110 rows) holds tasks created 2026-03 through
2026-05 (46 + 43 + 21 in the test-split month histogram). The test split was paged
row-by-row (860 rows): all Python, created 2025-01-03 to 2026-05-12, all with an image.
**Fresh candidates (created >= 2026-08-20): 0.**

- Harbor Hub mirror swe-rebench/swe-rebench-leaderboard, version 1.0.1 (revision 2, tag
  latest): 860 tasks, and the task-name set equals the HF instance-id set exactly. Its
  README lists only split test (860, Python); no newer tasks than HF.
- swe-rebench.com leaderboard (/leaderboard redirects to /): the embedded task pool holds
  970 unique tasks — 879 Python, 25 Rust, 24 TypeScript, 21 Go, 21 Java — created
  2025-01-03 to 2026-06-15 (Python max 2026-06-11). Composition: 859 of the HF 860
  (openai__openai-agents-python-1782 is absent from the site pool) plus all 111 tasks of
  the July 2026 evaluation split. Evaluation windows on the site: August 2025, September
  2025, October 2025, November 2025, December 2025, January 2026, February 2026,
  April-May 2026, June-July 2026. The latest window is June-July 2026; no window after
  July 2026 exists at this reading. **Fresh candidates: 0.**
- The July 2026 evaluation split is the Harbor Hub dataset
  ibragim-badertdinov/swe-rebench-07-2026 (linked from the nebius README): 111 tasks —
  20 Python, 21 Java, 21 Go, 24 TypeScript, 25 Rust — created 2026-05-15 to 2026-06-15
  (dates and languages from the site's per-task data; all 111 names matched).
  **Fresh candidates: 0.**
- Adjacent, NOT one of the three named locations: ibragim-badertdinov/swe-rebench-v2 on
  Harbor Hub, described on the org page as 21,272 verified SWE-rebench V2.1 tasks for RL
  training across 20 languages with public prebuilt images. Its public tasks API returns
  0 items (not readable without login), so it cannot be inventoried publicly; recorded
  for the escalation brief only.

SWE-rebench fresh Python tasks naming an image, total: **0**.

## 2. SWE-bench-Live

Location read: the Hugging Face organisation SWE-bench-Live — 6 public datasets
(confirmed on the org page and in the org collection). The collection also lists
cross-platform-bench, which returns HTTP 401 (gated; not publicly inventoriable).

- Licence: mit (main dataset README); MultiLang and Windows mit; OS-bench,
  repo-build-test-benchmark and ORACLE-SWE cc-by-4.0 (HF tags). Attribution: keep the
  MIT copyright/licence notice; the README cites arXiv:2505.23419 and
  github.com/microsoft/SWE-bench-Live. Leaderboard submissions must include rollout
  trajectories (Aug 2026 submission policy) — a submission requirement, not a restriction
  on publishing task ids or per-task results.
- Creation-date field: `created_at` (timestamp[s], PR creation) in SWE-bench-Live,
  MultiLang, Windows and repo-build-test-benchmark; OS-bench and ORACLE-SWE have NO
  created_at field.
- Repository-licence field: NONE in any of the 6 public schemas (as for SWE-rebench,
  per-repo licences must come from elsewhere; R15 carries them in the admission record).
- Image registry and naming: Docker Hub, namespace `starryzhang`. Linux:
  `starryzhang/sweb.eval.x86_64.<owner>_1776_<repo-name>-<pr-number>` (no tag in the
  field); Windows: `starryzhang/sweb.eval.win.…`. 51 of the 1888 full-split rows use an
  immutable digest (`@sha256:`) per the README's issue-#100 environment corrections.

Splits and task counts (HF `/size` endpoint):

| Dataset | Split | Tasks | | Dataset | Split | Tasks |
|---|---|---|---|---|---|---|
| SWE-bench-Live | test | 1000 | | MultiLang | rust | 171 |
| SWE-bench-Live | lite | 300 | | MultiLang | java | 160 |
| SWE-bench-Live | verified | 500 | | MultiLang | ts | 111 |
| SWE-bench-Live | full | 1888 | | MultiLang | cs | 136 |
| MultiLang | c | 111 | | Windows | test | 66 |
| MultiLang | cpp | 142 | | OS-bench | windows2linux | 91 |
| MultiLang | go | 138 | | OS-bench | linux2windows | 49 |
| MultiLang | js | 108 | | repo-build-test-benchmark | test | 152 |
| ORACLE-SWE | 4 splits | 2 each | | | | |

- SWE-bench-Live (Python; the leaderboard site says Lite, Full and Verified are Python
  only; all 1888 full rows have log_parser pytest). The full split was paged row-by-row
  (1888 rows): created 2021-07-22 to **2025-09-02**, all with an image; the max matches
  the `/statistics` endpoint exactly. Frozen splits' created maxima (statistics, hist
  sums equal the current split sizes): test 2025-08-30, lite 2025-03-30, verified
  2025-04-30. **Fresh candidates: 0 in every split.**
  Update history: the README announced +50 verified issues per month (2025-09-17 news),
  but the rows show collection stopped at 2025-09-02; lastModified 2026-11-03 matches the
  issue-#100 environment corrections (51 instances), not new tasks. The leaderboard's
  reports file shows no `full` submission after the 1319-row era; recent Python
  submissions (Aug-Oct 2026) are all on the frozen lite split (300).
- MultiLang: 8 non-Python language splits (1077 rows); 1-row samples per split confirm
  non-Python repos; no Python split exists. Actively updated (cs created max 2026-07-30,
  ts 2026-04-20) but **fresh Python candidates: 0**.
- Windows: 66 rows, 9 languages; 3 Python (created max 2025-06-27; dataset max
  2026-07-14). **Fresh Python candidates: 0.**
- OS-bench: 140 rows, languages go/c/cpp/cs/rust only; no created_at field.
  **Fresh Python candidates: 0.**
- repo-build-test-benchmark: 152 rows, 42 Python (created max 2023-08-07); the schema has
  NO docker_image field, so no row can name an image. **Fresh candidates: 0.**
- ORACLE-SWE: 8 oracle/debug records (2 per benchmark subset); no created_at field; not a
  task source. **Fresh candidates: 0.**

SWE-bench-Live fresh Python tasks naming an image, total: **0**.

## 3. Registry public API and the D12 image-size sample

The Docker Hub public API allows size queries without a login: the tag endpoint
`hub.docker.com/v2/repositories/<repo>/tags/<tag>` returns `images[].size`, and the
registry manifest API (registry-1.docker.io with an anonymous auth.docker.io pull token)
returns the compressed layer sizes. On both probes the hub size equals the manifest's
sum of compressed layer sizes exactly (config blob excluded):

| Image (tag latest) | Compressed bytes |
|---|---|
| swerebench/sweb.eval.x86_64.pennylaneai_1776_pennylane-7671 | 1604711272 |
| starryzhang/sweb.eval.x86_64.python-babel_1776_babel-1120 | 500790404 |

The card's 10-image sample chosen by the D12 shuffle (seed 20261116) is **not
applicable**: the D11 candidate pool is empty in every named source, so the shuffle has
no candidates to order and there are no candidate images to sample. The API capability
and the two example sizes are recorded in the inventory instead. No image was pulled.

## 4. D11 applied

| D11 line | Condition | Count | Holds? |
|---|---|---|---|
| 1 | SWE-rebench alone >= 150 | 0 | no |
| 2 | SWE-bench-Live alone >= 150 | 0 | no |
| 3 | union >= 150 | 0 | no |
| 4 | otherwise FALLBACK | — | YES |

The union is 0 rather than a sum because both sources contribute 0 fresh candidates;
there is also no cross-source overlap to dedup among fresh tasks. configs/bench/sources.toml
records `source = "FALLBACK"`, `candidate_count = 0`, the date filter and the split names.

No source's licence forbids publishing task ids or per-task results: cc-by-4.0 and mit
both permit redistribution with attribution/notices, and D17's per-repo licence check
still applies at admission and release. The escalation is therefore about the empty
candidate pool only (assumption-mismatch), not about licences.

## 5. Escalation

S3 files an assumption-mismatch escalation with the counts, the licences and the options
(the plan assumed at least one named source would yield >= 150 fresh tasks; none yields
any). The task is blocked-decision until the planning chat decides; after the DECISION,
a `Resolved by decision E-NNN` line is appended here.

Result: source FALLBACK
Resolved by decision E-018 (SWE-rebench 2026 subset, 215 tasks)
