# Tier B admission

Date: 2026-12-13. Executor: see docs/recon/executor-model.txt (D27).

<!-- sources: data/bench/cache/tierb-job/status.txt, data/bench/cache/tierb-job/records.jsonl, data/bench/admission/tierb-records.jsonl, data/bench/sets/tierb.json, data/bench/images/index.json, data/bench/runs/s2-tierb/plan.json, data/bench/runs/s2-milestone/plan.json -->

The generation job stopped COMPLETE:

```
TIERB COMPLETE processed=81 validated=20 rejected=61 reason=target
```

Of the 20 validated candidates, taken in the seed-20261208 order, 17 were processed: 15 were
admitted and 2 were rejected at the hub check. Admission stopped at 15 as D25 requires; the
three remaining validated candidates (`oemof__tespy-921-001`,
`sciunto-org__python-bibtexparser-515-001`, `sciunto-org__python-bibtexparser-515-003`) were
not processed and no per-task data was written for them.

## Two-phase records (E-074)

Every candidate whose R31 (d) and (i) checks passed followed E-074 rule 1 in the append-only
`data/bench/admission/tierb-records.jsonl` (the newest record per task wins):

1. `tierb hub <id>` built the task's own hub under `data/bench/cache/tierb-hubs/<id>/`;
2. a provisional record with every R31 check, `hub_dir`, `hub_sha256` and `"stage":
   "pre-check"` was appended;
3. `tierb sets` was run;
4. `tierb hub <id> --check` ran the unit's evaluation through the real path;
5. on `verdict=OK` a final record with the same fields, `"stage": "checked"` and the
   `TIERB-HUB` line verbatim was appended; on `verdict=FAIL` a rejection with reason
   `hub-check` and the line was appended, and `tierb sets` was run again.

The provisional records let the check run while the set is written from the same file; the
final record supersedes its provisional record, so every task in `data/bench/sets/tierb.json`
has a newest record that is a final, checked admission with `verdict=OK`. The `stage` and
`hub_check` fields are extra fields; the records readers (`tierb sets`, `tierb verify`, the
Step 2 loader) ignore them. `tierb verify` printed `TIERB SETS OK` after the last admission.

## Candidate check lines

The lines below are the `TIERB-HUB` line of each candidate's newest record, verbatim.

```
psd-tools__psd-tools-593-001          TIERB-HUB psd-tools__psd-tools-593-001 bug_fail=10/10 bug_pass=96/96 fix_pass=106/106 verdict=OK
psd-tools__psd-tools-593-003          TIERB-HUB psd-tools__psd-tools-593-003 bug_fail=27/27 bug_pass=79/79 fix_pass=106/106 verdict=OK
conan-io__conan-19735_interface-000   TIERB-HUB conan-io__conan-19735_interface-000 bug_fail=3/3 bug_pass=18/18 fix_pass=21/21 verdict=OK
conan-io__conan-19735_interface-001   TIERB-HUB conan-io__conan-19735_interface-001 bug_fail=3/3 bug_pass=18/18 fix_pass=21/21 verdict=OK
vprusso__toqito-1538-000              TIERB-HUB vprusso__toqito-1538-000 bug_fail=13/13 bug_pass=2/2 fix_pass=15/15 verdict=OK
vprusso__toqito-1538-001              TIERB-HUB vprusso__toqito-1538-001 bug_fail=4/4 bug_pass=11/11 fix_pass=15/15 verdict=OK
joke2k__django-environ-592-000        TIERB-HUB joke2k__django-environ-592-000 bug_fail=37/37 bug_pass=2/2 fix_pass=39/39 verdict=OK
joke2k__django-environ-592-001        TIERB-HUB joke2k__django-environ-592-001 bug_fail=33/33 bug_pass=6/6 fix_pass=39/39 verdict=OK
deepset-ai__haystack-10547-000        TIERB-HUB deepset-ai__haystack-10547-000 bug_fail=0/3 bug_pass=0/23 fix_pass=0/26 verdict=FAIL
deepset-ai__haystack-10547-001        TIERB-HUB deepset-ai__haystack-10547-001 bug_fail=0/3 bug_pass=0/23 fix_pass=0/26 verdict=FAIL
databricks__dbt-databricks-1428-000   TIERB-HUB databricks__dbt-databricks-1428-000 bug_fail=3/3 bug_pass=56/56 fix_pass=59/59 verdict=OK
databricks__dbt-databricks-1428-002   TIERB-HUB databricks__dbt-databricks-1428-002 bug_fail=2/2 bug_pass=57/57 fix_pass=59/59 verdict=OK
itsdnns__docsight-437-000             TIERB-HUB itsdnns__docsight-437-000 bug_fail=5/5 bug_pass=34/34 fix_pass=39/39 verdict=OK
itsdnns__docsight-437-001             TIERB-HUB itsdnns__docsight-437-001 bug_fail=2/2 bug_pass=37/37 fix_pass=39/39 verdict=OK
pandas-dev__pandas-64104-000          TIERB-HUB pandas-dev__pandas-64104-000 bug_fail=27/27 bug_pass=1/1 fix_pass=28/28 verdict=OK
pandas-dev__pandas-64104-001          TIERB-HUB pandas-dev__pandas-64104-001 bug_fail=2/2 bug_pass=1002/1002 fix_pass=1004/1004 verdict=OK
oemof__tespy-921-000                  TIERB-HUB oemof__tespy-921-000 bug_fail=4/4 bug_pass=42/42 fix_pass=46/46 verdict=OK
```

Rejections by check: R31 (d) 0, R31 (i) 0, hub check 2. The two hub-check rejections are the
two `deepset-ai__haystack-10547` candidates. Their source task's pytest command names
`haystack/testing/sample_components/future_annotations.py`, a file the source task's test
patch adds; R31 (h) leaves no such file in the Tier B image (and no source test patch is
applied), so the hub's runner aborts with `ERROR: file or directory not found` and no test
runs. The generation job had validated these candidates by filtering the command's paths to
files present at the base commit; the hub runner does not filter. Under E-074 rule 1 the
outcome is recorded as a rejection with reason `hub-check`, not as an admission.

## Images and archive space

The 15 admitted images are in `data/bench/images/index.json` and in
`/mnt/hdd/local-ai-docker-archive`; each plan image was checked against its index entry and
archive file size. The 15 admitted images use 21,703,816,986 bytes of archive. The shared
index also holds the two hub-check-rejected images that were loaded for their checks (17
Tier B entries, 25,291,365,916 bytes); the generation job's own index holds all 28 Tier B
images it built (39,594,494,693 bytes). <!-- derived: sums of archive.bytes in data/bench/images/index.json and data/bench/cache/tierb-job/index.json; GiB = bytes / 2^30 -->

Every admitted task's per-task directory `data/bench/tierb/<id>/` holds the statement, bug
patch, reference fix, FAIL_TO_PASS, PASS_TO_PASS, source task, licence and generation date.
The per-task hubs are rebuilt by `tierb hub` and live in the gitignored
`data/bench/cache/tierb-hubs/<id>/`.