# Admission result (T-113)

<!-- sources: data/bench/admission/records.jsonl, data/bench/images/index.json, data/bench/cache/sources/image-sizes-first100.json, configs/bench/limits.toml, escalations/E-022.md, docs/decisions.md, data/logs/jobs/t112-admit-full-20261124T140803Z/status.json, data/logs/jobs/t113-rerun-e022-20261125T090301Z/status.json, data/logs/jobs/t113-rerun-e022-20261125T090301Z/job.log -->

Recorded 2026-11-25. Executor: see docs/recon/executor-model.txt (D18).
Authority for the re-runs: docs/decisions.md DECISION E-022 (option B narrowed).

## Summary (E-022 rule 6)

12 admission pulls failed because the root filesystem was full — Docker's containerd content
store sat on the 80 GB root fs, not the capped SSD — and all 12 were re-processed under E-022
after Zack's storage fix; 7 were admitted to milestone, 3 were rejected by the R15 f size cap
(their images exceed 10 GB uncompressed) and 2 by genuine R15 check failures.

## Storage fix verification (E-022 rule 1)

All five checks passed before any re-processing:

| Check | Result | Evidence |
|---|---|---|
| (a) device id match | PASS | stat -c %d = 61 for both /var/lib/containerd and /mnt/data; findmnt: /dev/nvme0n1p1[/containerd] on /var/lib/containerd |
| (b) root fs >= 20 GB free | PASS | 38.28 GB free <!-- derived: shutil.disk_usage('/').free / 1e9 --> |
| (c) same images as before the move | PASS | docker image ls: 24 images, 39.54 GB <!-- derived: docker system df; equals the pre-move snapshot quoted in escalations/E-022.md -->; all 22 admission image ids match the pre-move index.json; the 2 non-index images (hello-world, the T-107 pandas env) pre-date the move |
| (d) admit verify exit 0 | PASS | uv run python -m smallbench admit verify, exit 0 |
| (e) archive round-trip + nop check | PASS | django-environ-592 deleted from cache, loaded from the HDD archive (image id and SHA-256 match), nop dsh probe prints 0.2.1-rc.5 <!-- derived: check_dsh, DSH_VERSION in src/smallbench/admit/checks.py --> |

Round-trip verbatim (gate checked before the load):

```
GATE dev_match=True root_free_gb=38.28 data_free_gb=127.48 pass=True
image_id_before sha256:9d95b539e1f0a5d7efeddf8d64855420fddceeb8fe20c337f7b5bedee370e55d
deleted_from_cache True
loaded_id sha256:9d95b539e1f0a5d7efeddf8d64855420fddceeb8fe20c337f7b5bedee370e55d match= True
archive_file sha256:9d95b539e1f0....tar.zst sha256 3a95db049dd9c797
NOP_CHECK_dsh {"pass": true, "version": "0.2.1-rc.5"}
ROUNDTRIP_PASS True
```

## Re-processing set (E-022 rule 2)

Exactly the 12 named ENOSPC candidates were re-processed; no other candidate was. The 25
genuine check failures' stored evidence logs (data/bench/cache/admission/<task>/run-*.json)
and the admission job log were scanned for "No space left on device", "ENOSPC" and "Errno 28":
0 hits. The 6 R15 f size-cap rejections are excluded by rule 2. Matched ids and the matching
log line for each (the record's reason, verbatim):

```
huggingface__transformers-43721_interface | error: docker pull swerebench/sweb.eval.x86_64.huggingface_1776_transformers-43721_interface:latest: Error response from daemon: write /var/lib/containerd/io.containerd.metadata.v1.bolt/meta.db: no space left on device
keras-team__keras-22330 | error: docker pull swerebench/sweb.eval.x86_64.keras-team_1776_keras-22330:latest: failed to extract layer (application/vnd.oci.image.layer.v1.tar+gzip sha256:03caab9d3e2507876c7702ca9615926ff7585d68c7c5c06a0835ae357ec9a429) to overlayfs as "extract-315369952-h-OD sha256:5b00ad01a4dbfd3ff7f58f3646ac5f23b81b2c9d955b31fc20b56bf9c1ce4cbb": write /var/lib/containerd/io.containerd.snapshotter.v1.overlayfs/snapshots/995/fs/root/.cache/pip/http-v2/e/5/7/3/c/e573cf0f407b56b1dd7316c6b163fee2491af20be687705038901a4b.body: no space left on device
genericmappingtools__pygmt-4463 | error: docker pull swerebench/sweb.eval.x86_64.genericmappingtools_1776_pygmt-4463:latest: Error response from daemon: write /var/lib/containerd/io.containerd.metadata.v1.bolt/meta.db: no space left on device
copier-org__copier-2646 | error: docker pull swerebench/sweb.eval.x86_64.copier-org_1776_copier-2646:latest: Error response from daemon: write /var/lib/containerd/io.containerd.metadata.v1.bolt/meta.db: no space left on device
tobymao__sqlglot-7187 | error: docker pull swerebench/sweb.eval.x86_64.tobymao_1776_sqlglot-7187:latest: failed to copy: failed to send write: write /var/lib/containerd/io.containerd.content.v1.content/ingest/cb194ff1149af012cf8e6f86d0b3236efaf6d3ce1663cc163c92494c4c0e03d2/data: no space left on device
astronomy-commons__lsdb-1349 | error: docker pull swerebench/sweb.eval.x86_64.astronomy-commons_1776_lsdb-1349:latest: failed to copy: failed to send write: write /var/lib/containerd/io.containerd.content.v1.content/ingest/df7dc921ffef7fcb9617e58f95fe35197a15fd43b1c33af16c22bd5b1100e4c8/data: no space left on device
python-scim__scim2-models-139_interface | error: docker pull swerebench/sweb.eval.x86_64.python-scim_1776_scim2-models-139_interface:latest: failed to copy: failed to send write: write /var/lib/containerd/io.containerd.content.v1.content/ingest/72f8f905400d73ab6f0732f484717072c13065f70fa3c53e384d1991c3d39a2e/data: no space left on device
agronholm__anyio-1134 | error: docker pull swerebench/sweb.eval.x86_64.agronholm_1776_anyio-1134:latest: failed to copy: failed to send write: write /var/lib/containerd/io.containerd.content.v1.content/ingest/30bd43155ada08d937027580c7c1ae109e90381840918ddf9d157651a8606abb/data: no space left on device
delgan__loguru-1425 | error: docker pull swerebench/sweb.eval.x86_64.delgan_1776_loguru-1425:latest: failed to copy: failed to send write: write /var/lib/containerd/io.containerd.content.v1.content/ingest/ebce016342dab6198b46839cf264b6abc99f7e126e074191885fe449113c75a6/data: no space left on device
docling-project__docling-2998 | error: docker pull swerebench/sweb.eval.x86_64.docling-project_1776_docling-2998:latest: Error response from daemon: write /var/lib/containerd/io.containerd.metadata.v1.bolt/meta.db: no space left on device
keras-team__keras-22138 | error: docker pull swerebench/sweb.eval.x86_64.keras-team_1776_keras-22138:latest: Error response from daemon: write /var/lib/containerd/io.containerd.metadata.v1.bolt/meta.db: no space left on device
youssofal__mtplx-21 | error: docker pull swerebench/sweb.eval.x86_64.youssofal_1776_mtplx-21:latest: Error response from daemon: write /var/lib/containerd/io.containerd.metadata.v1.bolt/meta.db: no space left on device
```

## First-pass and after-re-run counts (E-022 rule 6)

| Metric | First pass | After re-run |
|---|---|---|
| Candidates processed | 100 | 100 (re-runs do not count, rule 3a) |
| Admitted | 57 | 64 |
| Dev | 10 | 10 |
| Milestone | 47 | 54 |
| Rejected | 43 | 36 |
| - genuine R15 check failures | 25 | 27 |
| - R15 f size cap | 6 | 9 |
| - ENOSPC image pull | 12 | 0 |

The newest record per task id decides the outcome (rule 3b). records.jsonl is append-only:
112 lines = 100 original + 12 marked rerun:'E-022'; the originals are kept. Dev stays exactly
10. The 7 passing re-runs joined milestone under the 3-per-repository cap (no repository
exceeds 3; tox-dev/tox is the only repository at 3) and displaced no admitted task. R17's
single automatic re-run applied within each re-run (rule 3d).

## Rejections by R15 check (after re-run)

Genuine check failures (27 tasks; 5 fail more than one check; the 2 new re-run failures
pygmt-4463 and scim2-models-139_interface both fail check a):

| Check | a | b | c | d | e | f | g |
|---|---|---|---|---|---|---|---|
| Failing tasks | 8 | 10 | 0 | 13 | 0 | 0 | 2 |

The 9 R15 f size-cap rejections (the cap working as written, not infrastructure errors),
uncompressed bytes from docker image inspect via the record reason:

| Task | Uncompressed bytes | Pass |
|---|---|---|
| chaoss__augur-3512 | 10724459171 | first pass |
| genericmappingtools__pygmt-4342 | 10059195953 | first pass |
| genericmappingtools__pygmt-4371 | 10058969041 | first pass |
| keras-team__keras-22642 | 14115176463 | first pass |
| optuna__optuna-6428 | 19283293841 | first pass |
| pytorch__ignite-3532_interface | 18341591953 | first pass |
| docling-project__docling-2998 | 19721193506 | re-run |
| huggingface__transformers-43721_interface | 18642881629 | re-run |
| keras-team__keras-22330 | 13926910901 | re-run |

## Minutes per task

- First-pass job wall time 2026-11-24T14:08:03Z to 2026-11-24T22:10:03Z (status.json); per-candidate minutes sum 486.6, mean 4.87, max 52.76 <!-- derived: sum/mean/max of the first 100 records.minutes --> (this includes the failed ENOSPC pull retries).
- Mean minutes per admitted task: first pass 1.57, after re-run 1.55 <!-- derived: mean of admitted records.minutes, newest per task -->; the 7 re-run admissions mean 1.38 <!-- derived: mean of rerun admitted records.minutes -->.
- E-022 re-run wall time 2026-11-25T09:03:01Z to 2026-11-25T10:06:33Z (status.json), 63.6 min for 12 candidates <!-- derived: sum of the 12 rerun records.minutes -->.
- Note: the 3 over-size re-runs (transformers-43721_interface, keras-22330, docling-2998) were pulled twice (19.25 / 10.57 / 20.71 min <!-- derived: rerun records.minutes -->) because the manager signals the size cap with the same exception type as a pull failure, so the driver's R17 retry fired once unnecessarily; the verdict (R15 f rejection) is unchanged.

## Download total and space used

- Download total (registry compressed sizes, first 100 candidates): 183.1 GB <!-- derived: sum of image-sizes-first100.json sizes.compressed_bytes / 1e9 -->; the 12 ENOSPC candidates account for 34.1 GB <!-- derived: sum of the 12 sizes.compressed_bytes / 1e9 -->, re-pulled under E-022.
- SSD use (docker system df): first pass 39.5 GB, after re-run 39.1 GB <!-- derived: smallbench images status ssd_gb -->; the cap is 40 GB (configs/bench/limits.toml docker_ssd_cap_gb).
- Archive (/mnt/hdd/local-ai-docker-archive): first pass 81.8 GB across 57 images, after re-run 92.9 GB across 64 images <!-- derived: smallbench images status archive_gb and archived; first-pass values quoted in escalations/E-022.md -->.

## D16 reading and the permanent gates (E-022 rules 4-5)

From now on D16's "Docker's data root" means both /mnt/data/docker and /var/lib/containerd
(bind-mounted from /mnt/data/containerd). The 40 GB docker system df cap is unchanged. Before
every image pull or load the image manager checks that rule 1(a) holds, the root fs has at
least 10 GB free and /mnt/data at least 20 GB free; otherwise it does not pull or load and sets
ESCALATE. Every GPU session's pre-flight runs the same checks after the E-019 idle-link check.
During this session's re-runs the driver enforced that gate before every pull/load (the START
gate line in the job log, re-checked before each candidate). The permanent code is outside
T-113's files_write, so it is added as task T-120 (PLAN-ADDED.md, authority E-022): the
ImageManager rule-4 gate, the GPU-session rule-5 pre-flight gate, and newest-record-per-task
admit status/verify accounting. T-120 must run before T-114's first benchmark night.

## Accounting note (admit status display)

admit status currently counts raw append-only rows (processed=112, rejected=48); the correct
per-task counts are processed=100, rejected=36 (newest record per task). admit verify exits 0
(it checks the set-bearing records, which are correct). The set manifests (sets.py) already
use the newest record per task. T-120 S3 makes status/verify newest-record-aware.
