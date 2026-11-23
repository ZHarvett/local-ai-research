# T-103 — Docker Engine verification

<!-- sources: docs/recon/T-101.md, configs/quiet-check.toml, scripts/check-quiet.sh, docs/decisions.md, escalations/E-017.md -->

Zack installed Docker Engine at this card's gate (his commands, with sudo) and replied go:
data root on the NVMe, docker group applied by a reboot, hello-world verified by him first.
This session verifies and records; it ran no sudo and changed no system configuration.
Run 2026-11-24 (UTC 2026-11-23 evening). No GPU job; the only container started was the
card's own `docker run --rm hello-world`.

## S1 — fresh install, data root, group

docs/recon/T-101.md A29 recorded docker and podman absent and /etc/docker/daemon.json absent,
so this is a fresh install, not a reconfiguration of an existing one.

`docker info --format '{{.DockerRootDir}}'` (no sudo, daemon answering):

```
/mnt/data/docker
```

`id -nG` lists `docker` among the current user's groups.

## S2 — versions

`docker version --format '{{.Server.Version}}'`:

```
29.10.0
```

`docker info --format '{{.Driver}} {{.DockerRootDir}} {{.CgroupDriver}}'`:

```
overlayfs /mnt/data/docker systemd
```

`docker compose version`:

```
Docker Compose version 5.8.0
```

`docker run --rm hello-world | head -n 3` (3 lines; the first is blank):

```

Hello from Docker!
This message shows that your installation appears to be working correctly.
```

## S2 — system identity compared with A25

The install must not have changed the kernel, the driver or the CUDA version.
A25 (docs/recon/T-101.md) recorded the recon-time values; now:

`uname -r`:

```
7.3.6-1-cachyos
```

`nvidia-smi --query-gpu=driver_version --format=csv,noheader`:

```
620.73.04
```

`nvidia-smi | head -4`:

```
Tue Nov 24 01:13:02 2026
+-----------------------------------------------------------------------------------------+
| NVIDIA-SMI 620.73.04              KMD Version: 620.73.04     CUDA UMD Version: 13.5     |
+-----------------------------------------+------------------------+----------------------+
```

All three match A25 exactly (kernel `7.3.6-1-cachyos`, driver `620.73.04`, CUDA UMD `13.5`):
unchanged by the install. <!-- derived: side-by-side with the A25 block in docs/recon/T-101.md -->

## S2 — quiet check, Docker daemon idle

`docker ps -q` printed nothing (no running containers) before the check.
`bash scripts/check-quiet.sh`, run once, exit code 1:

```
quiet-machine check: 457 processes (names only)
NOT QUIET: close these apps (blocklisted, process name and count):
  antigravity-ide  x14
  kilo  x1
CPU idle check (informational): busy 0.0% over 10 s (the runner's precondition needs below 10%)
RESULT: NOT QUIET (exit 1)
```

The two blocklisted names are Zack's open IDE apps (configs/quiet-check.toml blocklist),
not Docker processes; no Docker process is blocklisted and the CPU was idle. The card's
PASS condition requires this check to exit 0, and its decision rights reserve a quiet-check
failure with an idle daemon for the planning chat: escalated as E-017.

**Environmental deviation — decision E-017, option C (docs/decisions.md):** the NOT QUIET
above is ruled environmental for T-103 S3 only. It is caused solely by Zack's intentionally
open IDE apps (antigravity-ide x14, kilo x1) with an idle Docker daemon (`docker ps -q`
empty) and CPU busy 0.0%; this card runs no measurement, so the quiet check's
measurement-night purpose is not engaged. Per the decision, Zack's apps were not closed
and check-quiet was not re-run on this card. The quiet check (scripts/check-quiet.sh
exit 0 with an idle machine) MUST still pass before any benchmark night (T-106 runner
spike onward and scripts/bench-campaign.sh); this deviation does not waive it there.

Result: docker PASS
