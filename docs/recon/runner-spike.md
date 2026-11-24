# Runner spike (T-106)

<!-- sources: pyproject.toml, uv.lock, docs/recon/bench-commands.env -->

Recorded 2026-11-24T07:43:54Z. Executor: see docs/recon/executor-model.txt (D18).

## S1 — Pin Harbor (D15)

Package: `harbor` on PyPI ("A framework for evaluating and optimizing agents and models
using sandboxed environments"). Pinned: **harbor==0.26.0**, wheel upload 2026-11-13T23:49:05 UTC
(10 days old at pinning), requires-python `>=3.12`, satisfied by the repo Python 3.14.10
(`uv run python --version`). The newest stable release 0.27.0 (2026-11-21T04:35:17) is only
3 days old and fails the 7-day rule; 0.26.0 is the newest release that passes it.

Commands:

```
curl -s https://pypi.org/pypi/harbor/json            # release list, upload dates
curl -s https://pypi.org/pypi/harbor/0.26.0/json     # requires-python, requires_dist
uv add 'harbor==0.26.0'
```

The first resolution gained 102 packages in uv.lock, of which 17 were younger than 7 days
(youngest: litellm 1.110.3, uploaded 2026-11-24T04:09:58, 0.3 days). <!-- derived: PyPI upload_time fetch 2026-11-24; age = now - upload --> For each, an older release
at least 7 days old exists, so Harbor IS usable at the 7-day rule: each was constrained in
`[tool.uv] constraint-dependencies` (pyproject.toml) to its newest release uploaded on or before
2026-11-17T07:38 UTC (now minus 7 days), then `uv lock && uv sync --frozen` re-resolved.
The constraints also pulled huggingface-hub 2.4.0 -> 1.33.0 and py-key-value-aio 0.5.0 -> 0.4.6
(transitive), and botocore's `python-dateutil<3` downgraded the pre-existing python-dateutil
4.0.0 -> 2.9.0.post0 (uploaded 2019, no repo code imports dateutil; CI green below). <!-- derived: git show HEAD:uv.lock vs working uv.lock -->

Initial young resolution -> constrained version (all constrained versions >=7 days old):

```
package         first-resolved   constrained (>=7d)
litellm         1.110.3          1.108.10
regex           2026.11.23       2026.11.15
boto3           1.44.10          1.44.4
botocore        1.44.10          1.44.4
filelock        4.3.1            4.2.11
openai          3.58.0           3.52.0
fastmcp         4.2.5            4.2.0
fastmcp-slim    4.2.5            4.2.0
sse-starlette   3.7.1            3.7.0
authlib         1.9.10           1.9.8
platformdirs    4.14.8           4.14.5
exceptiongroup  1.3.2            1.3.1
uncalled-for    0.6.2            0.6.1
cachetools      8.0.2            7.3.2
fastapi         0.165.0          0.163.1
annotated-doc   0.0.7            0.0.6
typer           0.29.2           0.29.1
```

After re-lock, all 102 gained packages are >=7 days old (minimum age: filelock 4.2.11,
uploaded 2026-11-17T06:35:24, 7.0 days). <!-- derived: age = 2026-11-24T07:38Z - upload_time --> Upload dates below were fetched per package from
`https://pypi.org/pypi/<name>/<version>/json` (min upload_time over the release files) on
2026-11-24 UTC; the full list is the evidence for the constraint choices above.

Every package the lock gained, with its upload date (UTC):

```
package                       version          upload_time          age_days

filelock                      4.2.11           2026-11-17T06:35:24  7.0
litellm                       1.108.10         2026-11-16T21:56:34  7.4
openai                        3.52.0           2026-11-16T22:41:05  7.4
boto3                         1.44.4           2026-11-16T20:47:37  7.5
botocore                      1.44.4           2026-11-16T20:47:28  7.5
cyclopts                      5.5.2            2026-11-16T16:26:26  7.6
authlib                       1.9.8            2026-11-16T10:39:37  7.9
httpcore2                     2.16.2           2026-11-16T10:12:16  7.9
httpx2                        2.16.2           2026-11-16T10:12:18  7.9
python-multipart              0.0.34           2026-11-16T10:40:37  7.9
regex                         2026.11.15       2026-11-15T17:01:33  8.6
semver                        3.1.2            2026-11-15T17:01:41  8.6
fastapi                       0.163.1          2026-11-15T09:51:29  8.9
cachetools                    7.3.2            2026-11-14T21:19:05  9.4
email-validator               2.4.0            2026-11-14T20:21:27  9.5
harbor                        0.26.0           2026-11-13T23:49:05  10.3
fastmcp                       4.2.0            2026-11-13T17:08:59  10.6
fastmcp-slim                  4.2.0            2026-11-13T17:07:20  10.6
pydantic-settings             2.16.3           2026-11-13T11:18:28  10.8
typer                         0.29.1           2026-11-11T09:18:38  12.9
uncalled-for                  0.6.1            2026-11-10T21:53:01  13.4
annotated-doc                 0.0.6            2026-11-10T18:17:10  13.6
markdown-it-py                4.3.0            2026-11-10T16:18:28  13.6
sse-starlette                 3.7.0            2026-11-07T11:15:47  16.8
click                         8.5.1            2026-11-06T17:36:59  17.6
jiter                         0.19.0           2026-11-06T15:01:03  17.7
postgrest                     2.34.1           2026-11-06T15:22:57  17.7
realtime                      2.34.1           2026-11-06T15:22:58  17.7
storage3                      2.34.1           2026-11-06T15:22:59  17.7
supabase                      2.34.1           2026-11-06T15:23:00  17.7
supabase-auth                 2.34.1           2026-11-06T15:23:01  17.7
supabase-functions            2.34.1           2026-11-06T15:23:02  17.7
platformdirs                  4.14.5           2026-11-04T16:54:48  19.6
dnspython                     2.9.2            2026-11-03T23:56:52  20.3
joserfc                       1.8.0            2026-11-03T10:45:56  20.9
hf-xet                        1.8.0            2026-10-30T10:04:03  24.9
opentelemetry-api             1.45.2           2026-10-29T17:29:06  25.6
multidict                     7.2.1            2026-10-24T20:40:02  30.5
starlette                     1.10.0           2026-10-24T15:04:10  30.7
caio                          0.12.10          2026-10-22T21:34:14  32.4
pycparser                     3.12             2026-10-22T13:40:02  32.7
griffelib                     2.4.1            2026-10-22T11:19:59  32.8
zipp                          4.1.2            2026-10-21T18:57:03  33.5
s3transfer                    0.19.3           2026-10-19T19:19:48  35.5
truststore                    0.10.5           2026-10-12T22:27:30  42.4
beartype                      0.23.1           2026-10-11T05:36:52  44.1
aiohttp                       3.14.5           2026-10-11T00:59:07  44.3
tokenizers                    0.23.3           2026-10-09T10:00:51  45.9
tenacity                      9.2.1            2026-10-07T12:13:00  47.8
rpds-py                       2026.9.1         2026-10-04T16:28:55  50.6
markupsafe                    3.0.4            2026-10-02T23:04:20  52.4
mcp                           2.3.0            2026-10-02T22:06:52  52.4
mcp-types                     2.3.0            2026-10-02T22:06:54  52.4
openapi-pydantic              0.6.0            2026-10-02T12:19:58  52.8
python-dotenv                 1.2.4            2026-10-01T05:36:08  54.1
cryptography                  50.0.2           2026-09-30T14:43:44  54.7
pyjwt                         2.15.1           2026-09-28T18:40:41  56.5
rich-rst                      2.2.0            2026-09-27T19:12:40  57.5
uvicorn                       0.54.0           2026-09-25T06:52:35  60.0
huggingface-hub               1.33.0           2026-09-24T09:49:28  60.9
watchfiles                    1.3.0            2026-09-21T09:08:13  63.9
fsspec                        2026.9.0         2026-09-18T17:50:41  66.6
py-key-value-aio              0.4.6            2026-09-18T15:29:50  66.7
propcache                     0.5.4            2026-09-16T00:13:43  69.3
yarl                          1.25.1           2026-09-15T19:29:53  69.5
tiktoken                      0.14.0           2026-08-17T19:48:31  98.5
httpx2-jsfetch                1.0              2026-08-07T00:13:06  109.3
aiofile                       3.12.3           2026-08-04T22:59:25  111.4
cffi                          2.1.1            2026-08-03T21:19:15  112.4
h2                            4.4.1            2026-08-03T11:44:59  112.8
aiohappyeyeballs              2.7.1            2026-07-01T17:11:54  145.6
hpack                         4.2.0            2026-06-23T18:34:45  153.5
pywin32                       312              2026-06-04T07:49:04  173.0
jsonschema-path               0.5.0            2026-05-19T20:44:59  188.5
pathable                      0.6.0            2026-05-19T18:15:10  188.6
pathspec                      1.1.1            2026-04-27T01:46:07  211.2
docstring-parser              0.18.0           2026-04-14T04:09:18  224.1
rich                          15.0.0           2026-04-12T08:24:00  226.0
importlib-metadata            8.9.0            2026-03-20T16:56:25  248.6
attrs                         26.1.0           2026-03-19T14:22:23  249.7
jmespath                      1.1.0            2026-01-22T16:35:24  305.6
jsonschema                    4.26.0           2026-01-07T13:41:05  320.7
exceptiongroup                1.3.1            2025-11-21T23:01:53  367.4
fastuuid                      0.14.0           2025-10-19T22:19:22  400.4
referencing                   0.37.0           2025-10-13T15:30:47  406.7
frozenlist                    1.8.0            2025-10-06T05:35:23  414.1
pyperclip                     1.11.0           2025-09-26T14:40:36  423.7
jsonschema-specifications     2025.9.1         2025-09-08T01:34:57  442.3
aiosignal                     1.4.0            2025-07-03T22:54:42  508.4
jinja2                        3.1.6            2025-03-05T20:05:00  628.5
websockets                    15.0.1           2025-03-05T20:01:35  628.5
hyperframe                    6.1.0            2025-01-22T21:41:47  670.4
six                           1.17.0           2024-12-04T17:35:26  719.6
dirhash                       0.5.0            2024-08-03T22:14:11  842.4
scantree                      0.0.4            2024-08-03T20:08:58  842.5
shortuuid                     1.0.13           2024-03-11T20:11:04  987.5
sniffio                       1.3.1            2024-02-25T23:20:01  1002.3
shellingham                   1.5.4            2023-10-24T04:13:38  1127.1
jsonref                       1.1.0            2023-01-16T16:10:02  1407.6
mdurl                         0.1.2            2022-08-14T12:40:09  1562.8
toml                          0.10.2           2020-11-01T01:40:20  2214.2
deprecation                   2.1.0            2020-04-20T14:23:36  2408.7
```

Verification:

```
$ uv run python -c "import harbor; print(harbor.__version__)"
0.26.0
$ uv run harbor --help        # CLI starts; commands: check lint analyze init run serve exec ...
$ source docs/recon/bench-commands.env && eval "$BENCH_CI_CMD"
... 1145 passed, 2 deselected in 264.46s (0:04:24)
```

(The 2 deselected are the known sandbox tests CI skips when the repo is not under /home.)

S1 result: Harbor pinned and usable at the 7-day rule. Runner decision deferred to S3/S7.

## S2 — First candidate: image pull, archive round-trip

<!-- sources: data/bench/sources/spike-task.json, configs/bench/pool-2026.txt -->

First line of configs/bench/pool-2026.txt (D12 order, seed 20261116, E-018 pool):
`pandas-dev__pandas-64104`. Full record with evidence pointers:
data/bench/sources/spike-task.json. Registry digest and licence fetched 2026-11-24:

```
$ curl -sI -H "Authorization: Bearer $TOKEN" \
    -H "Accept: application/vnd.oci.image.manifest.v1+json, ..." \
    https://registry-1.docker.io/v2/swerebench/sweb.eval.x86_64.pandas-dev_1776_pandas-64104/manifests/latest
docker-content-digest: sha256:110bbda171eb6c55aaef461855aef47470ad9dd37df17dcf07fb8c308e0e32e0
manifest layers: 7, compressed total 1699026592 bytes
$ curl -s https://api.github.com/repos/pandas-dev/pandas/license
license.spdx_id: BSD-3-Clause
```

Pull (detached, scripts/run-detached.sh; job data/logs/jobs/spike-pull-20261124T074506Z):

```
start 2026-11-24T07:45:06Z  end 2026-11-24T07:47:43Z  exit 0   (157 s)
Digest: sha256:110bbda171eb6c55aaef461855aef47470ad9dd37df17dcf07fb8c308e0e32e0  (matches registry)
$ docker image inspect ... --format '{{.Id}} {{.Size}}'
sha256:110bbda171eb6c55aaef461855aef47470ad9dd37df17dcf07fb8c308e0e32e0 5600604017
```

Uncompressed 5600604017 bytes (5.6 GB) <= 10 GB (D19/R15f). <!-- derived: 5600604017 / 1e9 --> Download speed
1699026592 / 157 / 1e6 = 10.8 MB/s. <!-- derived: manifest bytes / pull seconds -->

Save / rmi / load (detached job data/logs/jobs/spike-save-load-20261124T074822Z;
mountpoint -q /mnt/hdd succeeded; archive dir created by this task):

```
$ docker save IMAGE | zstd -3 -T0 -o /mnt/hdd/local-ai-docker-archive/sha256:110bbda1...e0e32e0.tar.zst
SAVE_SECONDS=11
file bytes: 1678061800
sha256: fada497d67714b6f0efb44cab67b838097ce3f227ac25fa931e965e632d67e56
$ docker rmi IMAGE            # Untagged + Deleted
$ zstd -dc FILE | docker load
LOAD_SECONDS=14
Loaded image: swerebench/sweb.eval.x86_64.pandas-dev_1776_pandas-64104:latest
LOADED_ID=sha256:110bbda171eb6c55aaef461855aef47470ad9dd37df17dcf07fb8c308e0e32e0
ID_MATCH=yes
```

S2 result: PASS.

## S3 — Task twice without a model (Harbor)

Harbor Hub has the task in native format, so no conversion was needed:

```
$ HOME=/tmp/local-ai-research-harbor-home uv run harbor download \
    swe-rebench/pandas-dev__pandas-64104 -o data/bench/cache/spike/hub
Successfully downloaded 1 task(s)
```

(HOME is redirected to /tmp so Harbor's hardcoded ~/.cache/harbor stays in scratch.)
Task layout: instruction.md, task.toml, environment/Dockerfile
(`FROM swerebench/sweb.eval.x86_64.pandas-dev_1776_pandas-64104:latest`, plus a uv
install layer), solution/solve.sh (applies the reference patch), tests/test.sh +
parser.py + config.json. The parser's resolved rule is exactly R8: every FAIL_TO_PASS
and every PASS_TO_PASS test must pass (7 and 1008 tests; tests/config.json). test.sh
restores the test files to the base commit, applies the test patch, runs pytest, restores
again; evaluation runs after the agent exits.

Two runs, no model (detached job data/logs/jobs/spike-s3-20261124T075011Z):

```
$ uv run harbor run --path data/bench/cache/spike/hub/pandas-dev__pandas-64104 \
    --agent oracle --env docker --jobs-dir data/bench/cache/spike/jobs \
    --job-name spike-oracle --n-concurrent 1 --yes
ORACLE_EXIT=0   Total runtime: 22s   Reward 1.0
$ uv run harbor run ... --agent nop ... --job-name spike-nop ...
NOP_EXIT=0      Total runtime: 14s   Reward 0.0

verifier/report.json (jobs/spike-oracle/*/verifier/):
  fail_to_pass_ok=True  pass_to_pass_ok=True  resolved=True
  fail_to_pass: 7 PASSED      pass_to_pass: 1008 PASSED
verifier/report.json (jobs/spike-nop/*/verifier/):
  fail_to_pass_ok=False pass_to_pass_ok=True  resolved=False
  fail_to_pass: 7 FAILED      pass_to_pass: 1008 PASSED
```

R15(g) checked in the image via a minimal probe task (data/bench/cache/spike/probe-task,
nop agent, verifier records git state; job spike-s4-probe2):

```
PWD=/testbed
REPO_HEAD=939cca6a9004681c160af0d15d7f83b29393fce7   (= base_commit, tests/config.json)
REPO_DIRTY=                                          (clean)
```

S3 result: PASS, runner HARBOR (oracle resolved, no-change unresolved, R15(g) holds).

## S4 — Node.js runtime and dsh in the container

```
$ curl -O https://nodejs.org/dist/v26.13.0/node-v26.13.0-linux-x64.tar.xz
$ curl -O https://nodejs.org/dist/v26.13.0/SHASUMS256.txt
$ grep 'node-v26.13.0-linux-x64.tar.xz$' SHASUMS256.txt | sha256sum -c -
node-v26.13.0-linux-x64.tar.xz: OK
archive bytes: 34083252
archive sha256: d28a96af6c38596f6d9d97c0ee531c13d238d757742387d1928de822d959e997
$ tar -xJf node-v26.13.0-linux-x64.tar.xz -C third_party/node-runtime --strip-components=1
$ third_party/node-runtime/bin/node --version
v26.13.0
$ node third_party/node/node_modules/@deepseek-ai/dsh/lib/bin.js --version   (DSH_CMD, host)
0.2.1-rc.5
```

third_party/node-runtime/ is gitignored (T-105). In-container proof (Harbor nop probe
trial spike-s4-probe2, mounts via --mounts bind entries, both read-only):

```
--mounts '[{"type":"bind","source":"<repo>/third_party/node-runtime","target":"/opt/node-runtime","read_only":true},
           {"type":"bind","source":"<repo>/third_party/node","target":"/opt/dsh","read_only":true}]'
$ docker exec probe-task__6ajgcue__env-main-1 \
    /opt/node-runtime/bin/node /opt/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js --version
0.2.1-rc.5
$ docker exec ... ldd /opt/node-runtime/bin/node | grep atomic
libatomic.so.1 => /lib/x86_64-linux-gnu/libatomic.so.1 (0x00007fc2bffb2000)
```

Mechanism: the runtime and the dsh install are bind-mounted read-only at /opt/node-runtime
and /opt/dsh; dsh runs as `/opt/node-runtime/bin/node /opt/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js`.
No libatomic copy was needed: this image ships libatomic.so.1. What an image must provide
for the mounted runtime: glibc compatible with the official Node 26 linux-x64 build and
libatomic.so.1 (else the S4 lib-extra copy with LD_LIBRARY_PATH applies); bash and git for
the task scripts; a python3 for the netbridge listener (S5). /proc/mounts in the probe
container showed, besides the overlay root and docker's /etc/{hostname,hosts,resolv.conf},
exactly the two read-only binds:

```
/dev/nvme0n1p1 /opt/dsh btrfs ro,...
/dev/nvme0n1p1 /opt/node-runtime btrfs ro,...
```

S4 result: PASS.

## S5 — Endpoint-only reachability from a --network none container (Harbor)

Ledger and server (R16): start line id 3eb7f3c6db0d4e2f9843bc4cd3d3e0d5
(`ledger start --what spike --reserve-minutes 60`, written and flushed before the server
started). Tuned server through scripts/launch-server.sh (configs/bench/server/tuned-64k.toml,
explicit port 8080 from configs/machine.toml; the script takes the GPU lock on fd 9 and the
server inherits it):

```
job data/logs/jobs/spike-s5-server-20261124T080042Z: start 2026-11-24T08:00:42Z
server healthy: pid=326089 http://127.0.0.1:8080        (job end 2026-11-24T08:00:57Z)
$ curl -s http://127.0.0.1:8080/props
default_generation_settings.n_ctx = 65536, total_slots = 1   (D10: 65536 per slot)
$ bash scripts/stop-server.sh spike-s5
stopped: method=sigint exit_code=0, stopped_utc 2026-11-24T08:03:03Z
$ uv run python -m smallbench ledger end 3eb7f3c6db0d4e2f9843bc4cd3d3e0d5
$ uv run python -m smallbench ledger total
GPU_HOURS 0.04
GPU lock free afterwards (flock -n probe succeeded).
```

Bridge (src/smallpc/netbridge.py imported and used unmodified, not changed):

```
host side (detached job data/logs/jobs/spike-bridge-host-20261124T080054Z):
  uv run python -m smallpc.netbridge host \
      --sock /tmp/local-ai-research-bridge/spike.sock --target 127.0.0.1:8080
container side: src/smallpc/netbridge.py copied with docker cp into the container's
writable layer at /tmp/netbridge.py (no mount), then executed unmodified:
  docker exec -d <ctr> /opt/conda/bin/python /tmp/netbridge.py \
      run --bridge 8080:/bridge/spike.sock -- sleep infinity
```

The container is a Harbor nop trial of the probe task (job spike-s5-probe) with the
compose overlay data/bench/cache/spike/probe-nonet.yaml: `network_mode: none`,
`cap_add: [NET_ADMIN]` (only to bring lo up; netbridge.loopback_up needs it), and the R11
environment allowlist. Mounts: node-runtime and dsh read-only (S4) plus the bridge socket
bind `/tmp/local-ai-research-bridge/spike.sock -> /bridge/spike.sock`. The socket is created
per attempt and removed afterwards (the host listener unlinks/rebinds it on start).

Proofs, each command run with docker exec inside the container
(proof script /tmp/spike-s5-proofs.py, output /tmp/spike-s5-proofs.out):

```
$ cat /proc/net/dev
    lo: ...   (the only interface)
$ python -c "urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=10)"
{"status":"ok"}
1.1.1.1:443 -> blocked (OSError: [Errno 101] Network is unreachable)
[2606:4700:4700::1111]:443 -> blocked (OSError: [Errno 101] Network is unreachable)
DNS example.com -> blocked (gaierror: [Errno -3] Temporary failure in name resolution)
172.17.0.1:22/80/443/2375/9931 -> all blocked (Errno 101)      (docker0 gateway, host ip addr)
192.168.3.216:22/80/443/2375/9931 -> all blocked (Errno 101)  (host LAN src, ip route get 1.1.1.1)
169.254.169.254:80 -> blocked (Errno 101)
```

/proc/mounts showed, besides the overlay root and docker's standard pseudo-filesystems
(proc, sysfs, devpts, mqueue, shm, cgroup) and /etc/{hostname,hosts,resolv.conf}: exactly
the socket bind (/bridge/spike.sock) and the two read-only binds /opt/dsh, /opt/node-runtime.
No Docker socket, no home directory, no ~/.ssh, ~/.config or other host configuration.
The task working tree is /testbed inside the image's own overlay.

env showed exactly: the allowlist set by the overlay (PATH starting /opt/node-runtime/bin,
HOME=/root, LANG=C.UTF-8, DSH_HOME=/opt/dsh-home, DSH_LOCAL_API_KEY=sk-local-dummy,
DSH_TELEMETRY_MODE=DISABLED, DSH_PERMISSION_MODE=workspace-write — the last two are the
unchanged Step 0 dsh environment, D10), plus the image's own baked variables
(CONDA_DEFAULT_ENV=testbed, JAVA_HOME=/lib/jvm/java-17-openjdk-amd64, LC_ALL=C.UTF-8,
image PATH replaced by the overlay) and docker's HOSTNAME=<container id>. Reading of the
allowlist recorded here: no host environment variable is present (the host env has ~100
variables; none appears); the extra variables are baked into the pinned task image or set
by docker itself, identical for both arms, and cannot be removed by any runner without
modifying the image. The endpoint URL reaches dsh through the rendered config file
(HARNESS_RENDER_CMD), not an environment variable.

S5 result: PASS (Harbor runs a --network none container with the bridge; every external
target unreachable; only the endpoint reachable).

## S6 — End-to-end dsh trial (15-minute cap): FAIL on the PCIe link check

<!-- sources: docs/recon/pcie-link.md, data/bench/gpu-ledger.jsonl -->

Ledger id ebd4363826304879bbbdfe15e98935a2 (`ledger start --what spike --reserve-minutes 60`).
Tuned server through scripts/launch-server.sh with SMALLPC_LOG_ROOT=/tmp/local-ai-research-logs
(server logs in /tmp per the card): job spike-s6-server start 2026-11-24T08:04:05Z, healthy
2026-11-24T08:04:13Z (pid 327976), /props 65536 per slot, 1 slot. Config rendered by
HARNESS_RENDER_CMD (PORT=8080): data/bench/cache/spike/s6/dsh.cordis.patch.yml.

Trial container: Harbor nop trial of the probe task (job spike-s6-probe) with the S5 overlay
(no-network, NET_ADMIN, allowlist env) and the S5 mounts (node-runtime, dsh, bridge socket).
The same host bridge listener and socket as S5; the in-container listener started the same way.
The trial script (detached job spike-s6-trial) ran dsh with the Step 0 invocation:
`timeout --signal=INT --kill-after=30 900 /opt/node-runtime/bin/node
/opt/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js --profile headless
--patch /tmp/dsh.cordis.patch.yml --json "<problem statement>"` in /testbed, with the
container's allowlist env. The prompt was the problem statement only (3719 chars,
data/bench/cache/spike/s6/problem.txt; no patch, test patch or hints — R15d).

Captures (data/bench/cache/spike/s6/):

```
transcript:            events.jsonl, 189374 bytes (49 turns/steps of dsh events)   CAPTURED
final patch:           final.patch, 0 bytes (git diff; dsh made no file edit)     CAPTURED (empty)
R11 timestamps:        server start 2026-11-24T08:04:05Z (launch job start)
                       server ready 2026-11-24T08:04:13Z (launch job end, /health ok)
                       container ready 2026-11-24T08:04:32Z (docker inspect StartedAt)
                       agent start 2026-11-24T08:04:45Z, agent end 2026-11-24T08:15:42Z
                       evaluation end 2026-11-24T08:19:43Z                          CAPTURED
per-request timings:   smallpc.requests.parse_server_requests on the /tmp server log:
                       49 requests with prompt_n, predicted_n, prompt_ms, predicted_ms
                       (cache_n not reported in these log lines)                   CAPTURED
evaluation (R8):       NOT CAPTURED — see below
```

dsh ran 657 s and exited 1: the turn ended at the context limit (last status event:
totalTokens 63252 of 65536, reason max-tokens) with no file edit applied. Whether the task
is solved does not matter for S6; the endpoint, generation and transcript path all worked.

Link samples (ten, one second apart, 45 s after agent start, during confirmed generation;
the card's exact nvidia-smi query):

```
3, 8, 69.99 W, P1
3, 8, 61.97 W, P1
3, 8, 50.45 W, P1
3, 8, 52.99 W, P1
3, 8, 78.89 W, P1
3, 8, 79.97 W, P1
3, 8, 62.68 W, P1
3, 8, 66.22 W, P1
3, 8, 45.74 W, P1
3, 8, 57.91 W, P1
```

All ten are counted under R12 (pstate P1; nine also >= 50 W) and all read "3, 8", not
"4, 8". This fires the card's must_escalate ("a counted link sample under load other than
4, 8"). Read-only evidence gathered 2026-11-24T08:21Z (hostname scrubbed):

```
$ nvidia-smi --query-gpu=name,pcie.link.gen.current,pcie.link.gen.max,pcie.link.width.current,pcie.link.width.max,driver_version --format=csv
NVIDIA GeForce RTX 5060 Ti, 1, 3, 8, 8, 620.73.04
$ uname -r
7.3.6-1-cachyos
$ journalctl -k -b | grep '0000:01:00.0.*limited by'
Nov 24 01:05:53 <hostname> kernel: pci 0000:01:00.0: 63.008 Gb/s available PCIe bandwidth, limited by 8.0 GT/s PCIe x8 link at 0000:00:01.1 (capable of 252.056 Gb/s with 32.0 GT/s PCIe x8 link)
$ journalctl -k -b | grep 'PM: suspend'        # no lines: no suspend/resume this boot
```

The negotiated maximum itself is Gen3 (gen.max 3), and the current boot (started
2026-11-24 01:05:53 SAST) trained the link at 8.0 GT/s = Gen3 x8. <!-- derived: journal line in the fenced block above; 8.0 GT/s per lane = Gen3 --> This is the Stage 4 run 1
failure mode (docs/recon/pcie-link.md), but at boot negotiation rather than a runtime drop;
there was no suspend/resume this boot. Kernel and driver differ from Step 0 run 2's verified
Gen4 state (7.3.4-1-cachyos / 620.70.06). The link is a hardware state no runner can fix;
it is not a Harbor defect.

Evaluation failure (separate, spike-setup error, fixable on re-run): the probe task's
verifier timeout_sec was 900 while its keep-alive sleep was 2400, so Harbor raised
VerifierTimeoutError at 2026-11-24T08:19:44Z and tore the container down while the R8
evaluation (the real task's tests/test.sh, started 08:15:42) was still running; the exec
was SIGKILLed (exit 137) and no report.json was produced. The probe's memory limit (4G)
was also below the task's own 8G. Re-run fix: verifier timeout above the keep-alive,
memory 8G. Neither is a Harbor runner defect.

Cleanup: server stopped (stop-status.json stopped_utc 2026-11-24T08:21:36Z, sigint, exit 0),
`ledger end ebd43638...`, `ledger total` GPU_HOURS 0.33 (both spike entries), <!-- derived: ledger end lines, data/bench/gpu-ledger.jsonl --> no llama-server
process, GPU lock free, bridge host job stopped and /tmp/local-ai-research-bridge/spike.sock
removed.

S6 result: FAIL (link samples "3, 8" under load; evaluation not captured). Escalated;
S7 and the runner decision wait for the decision.

## S6 re-run — end-to-end dsh trial (15-minute cap) under DECISION E-019: PASS

<!-- sources: docs/recon/pcie-link.md, data/bench/gpu-ledger.jsonl, docs/decisions.md -->

Gate (DECISION E-019, option A; docs/recon/pcie-link.md, heading "2026-11-24 — E-019
re-verification"): rule 3 idle check "4, 8" before each server start; rule 2(a) ten samples
during confirmed generation all "4, 8"; rule 2(b) pcie_bw 15 pinned H2D reps median
14.3709 GB/s >= 13 GB/s; rule 4 environment freeze (kernel 7.3.6-1-cachyos, driver 620.73.04,
libcudart.so.13.5.37 SHA-256 be114eaa…) confirmed against the running server's /proc maps.

Probe fixes (E-019 rule 6, approved spike setup, not a Harbor defect):
data/bench/cache/spike/probe-task/task.toml verifier timeout_sec 900 -> 3000 (>= the 2400 s
keep-alive; the task's own verifier timeout is 3000) and memory 4G -> 8G (the task's own value).

Ledger and server (R16): start line id 0488b3cd89eb438f929982ceadd0fcb1
(`ledger start --what spike --reserve-minutes 60`, 2026-11-24T11:00:03Z, written and flushed
before the server started). Tuned server through scripts/launch-server.sh
(configs/bench/server/tuned-64k.toml, explicit port 8080, GPU lock held by the launcher,
SMALLPC_LOG_ROOT=/tmp/local-ai-research-logs — server logs in /tmp per the card): job
spike-s6b-server-20261124T110008Z, start 2026-11-24T11:00:08Z, healthy 2026-11-24T11:00:10Z
(pid 7697). /props: n_ctx 65536, total_slots 1. Config rendered by HARNESS_RENDER_CMD
(PORT=8080): data/bench/cache/spike/s6b/dsh.cordis.patch.yml, byte-identical to the first
attempt's rendered config.

Bridge: the first host-listener job (spike-s6b-bridge) failed with FileNotFoundError on bind —
/tmp/local-ai-research-bridge/ had been removed in the first attempt's cleanup. The directory
was recreated and the listener restarted (job spike-s6b-bridge2-20261124T110048Z):
`uv run python -m smallpc.netbridge host --sock /tmp/local-ai-research-bridge/spike.sock
--target 127.0.0.1:8080`. Container side as in S5: src/smallpc/netbridge.py docker-cp'd to
/tmp/netbridge.py and run unmodified (`run --bridge 8080:/bridge/spike.sock -- sleep infinity`).
Health via the bridge from inside the container: the /health JSON body reported status ok;
/proc/net/dev lists only lo (data/bench/cache/spike/s6b/proc-net-dev.txt).

Trial container: Harbor nop trial of the probe task (job spike-s6b-probe-20261124T110102Z,
start 2026-11-24T11:01:02Z, end 2026-11-24T11:12:02Z, exit 0; 1 completed trial, 0 errors) with
the S5 overlay (network_mode none, NET_ADMIN, R11 allowlist env) and the S5 mounts
(node-runtime, dsh read-only, bridge socket). Container 792ba2ee2cdf, StartedAt
2026-11-24T11:01:08.245576448Z. <!-- derived: docker inspect StartedAt, s6b/container-ready.txt --> The trial script (/tmp/spike-s6b-trial.sh, detached job
spike-s6b-trial-20261124T110143Z, start 11:01:43Z end 11:11:50Z exit 0) ran dsh with the Step 0
invocation in /testbed with the container's allowlist env:
`timeout --signal=INT --kill-after=30 900 /opt/node-runtime/bin/node
/opt/dsh/node_modules/@deepseek-ai/dsh/lib/bin.js --profile headless
--patch /tmp/dsh.cordis.patch.yml --json "<problem statement>"`. The prompt was the problem
statement only (3719 chars, verified equal to tests/config.json problem_statement; no patch,
test patch or hints — R15d).

Captures (data/bench/cache/spike/s6b/):

```
transcript:            events.jsonl, 185837 bytes (405 dsh events, 71 steps)          CAPTURED
final patch:           final.patch, 3326 bytes (git diff HEAD; 3 files:               CAPTURED
                       doc/source/whatsnew/v3.1.0.rst, pandas/core/internals/construction.py,
                       pandas/tests/frame/constructors/test_from_records.py)
R8 evaluation:         report.json, resolved=False: fail_to_pass 7 FAILED,            CAPTURED
                       pass_to_pass 1008 PASSED (pytest 0.77 s: 7 failed, 1009 passed,
                       63 skipped, 1 xfailed); eval exit 1
R11 timestamps:        server start 2026-11-24T11:00:08Z (launch job start)
                       server ready 2026-11-24T11:00:10Z (launch job end, /health ok)
                       container ready 2026-11-24T11:01:08.245576448Z (docker inspect StartedAt)
                       agent start 2026-11-24T11:01:45Z, agent end 2026-11-24T11:11:48Z
                       evaluation end 2026-11-24T11:11:50Z                            CAPTURED
per-request timings:   smallpc.requests on the /tmp server log (--harness dsh
                       --main-steps 71): requests.json, 72 requests with prompt_n,
                       predicted_n, prompt_ms, predicted_ms (cache_n not reported
                       in these log lines)                                            CAPTURED
```

dsh ran 603 s and exited 1: turn 1 ended at the context limit (turn_end reason max-tokens,
totalTokens 62753 of 65536) after applying a partial fix. The task is unresolved; whether the
task is solved does not matter for S6 — the endpoint, generation, transcript, patch and
evaluation paths all worked.

Evaluation mechanism: the task's own tests/test.sh (hub copy) docker-cp'd to /tmp/eval-test.sh,
with tests/parser.py and tests/config.json docker-cp'd to /tests in the probe container; run
via docker exec after the agent exited (eval start 11:11:48Z, end 11:11:50Z). test.sh restored
the test files to the base commit, applied the test patch, ran pytest, restored again, and the
parser wrote /logs/verifier/report.json (copied to s6b/report.json). All 1015 configured test
names matched. The probe's keep-alive `sleep 2400` was then sent SIGTERM (exact /proc cmdline
match) so the probe verifier completed and Harbor tore the container down cleanly; Harbor's
reward 1.0 is the probe scaffolding's own reward — the R8 result is report.json above.

Link samples (ten, one second apart, 45 s after agent start, during confirmed generation;
the card's exact nvidia-smi query):

```
4, 8, 77.99 W, P1
4, 8, 67.81 W, P1
4, 8, 43.34 W, P1
4, 8, 82.17 W, P1
4, 8, 92.82 W, P1
4, 8, 90.71 W, P1
4, 8, 89.24 W, P1
4, 8, 78.94 W, P1
4, 8, 82.46 W, P1
4, 8, 90.45 W, P1
```

All ten counted under R12 (pstate P1; nine also >= 50 W) and all read "4, 8". Post-window load
check: utilization.gpu 86 %, power.draw 79.76 W. <!-- derived: nvidia-smi, s6b/link-samples-util.txt -->

Cleanup: server stopped (stop-status.json stopped_utc 2026-11-24T11:13:49Z, sigint, exit 0),
`ledger end 0488b3cd…` (831.605406 s), `ledger total` GPU_HOURS 0.61. <!-- derived: ledger end lines, data/bench/gpu-ledger.jsonl --> Non-agent server times:
server start to agent start 97 s (11:00:08 -> 11:01:45); agent end to server stop 121 s
(11:11:48 -> 11:13:49). <!-- derived: timestamps recorded above --> GPU lock free (fcntl flock probe), no llama-server process,
bridge socket removed, listeners stopped. Note: the bridge2 job's runner was killed before it
could rewrite its status.json, so that file still reads "running"; the processes are confirmed
gone (pgrep -af netbridge empty) and job.log is empty.

S6 re-run result: PASS (all five captures present; link "4, 8" under load; the first attempt's
FAIL was the Gen3 hardware link state plus the probe-setup error, neither a Harbor defect).

## S7 — Runner decision and result

Runner kept: **HARBOR**. S3 and S5 passed with Harbor; the first S6 attempt failed on the
Gen3 PCIe link state (hardware, E-019) and a probe-setup error (verifier timeout below the
keep-alive, memory below the task's 8 G) — neither is a Harbor defect, and the S6 re-run under
DECISION E-019 with the fixed probe parameters passed with Harbor. S7's switch condition
("S3, S5 or S6 failed because of Harbor") is not met, so the thin runner was not needed and
no steps were repeated with it.

docs/recon/bench-commands.env gains (this card): RUNNER='HARBOR', RUNNER_CMD (the Harbor trial
command with $TASK / $OUT placeholders, including the no-network overlay and the R11 mounts),
ENDPOINT_MODE='bridge', NODE_RUNTIME_DIR='/mnt/data/local-ai-research/third_party/node-runtime'.

Runner table (Harbor, the runner kept):

| Step | Result | Evidence |
|------|--------|----------|
| S2 | PASS | image pull 157 s, 10.8 MB/s; save/rmi/load round-trip, image id match (data/bench/sources/spike-task.json; S2 section; jobs spike-pull-20261124T074506Z, spike-save-load-20261124T074822Z) |
| S3 | PASS | oracle resolved=True (7 F2P + 1008 P2P PASSED), nop resolved=False under R8; R15(g) base commit 939cca6a… clean (S3 section; jobs spike-oracle, spike-nop, spike-s4-probe2) |
| S4 | PASS | Node v26.13.0 (SHASUMS256 OK) + dsh 0.2.1-rc.5 printed inside the container, read-only mounts, libatomic present in the image (S4 section) | <!-- derived: S4 section, node --version and SHASUMS256 check -->
| S5 | PASS | --network none container: only lo; endpoint-only reachability via the unix-socket bridge; every external target blocked; mounts and env within R11 (S5 section; job spike-s5-probe) |
| S6 | PASS | re-run under E-019: transcript 185837 B, patch 3326 B, R8 report.json (resolved=False), all six R11 timestamps, 72 per-request timings; ten link samples "4, 8" under load (S6 re-run section; jobs spike-s6b-server/probe/trial). First attempt FAIL: Gen3 link (E-019, hardware) + probe setup, not Harbor |

Result: runner HARBOR
