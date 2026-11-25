"""The only code that pulls, saves, loads or removes images (S2, D16).

Every operation holds .locks/docker-images.lock. Docker's total SSD use
(`docker system df`: images, containers, volumes, build cache) is kept under
docker_ssd_cap_gb by evicting only least-recently-used smallbench-tracked images
and stopped smallbench-labelled containers; anything unlabelled is counted as
fixed and never touched. Pulled images cannot carry a Docker label, so the
manager's index.json is the label list for images; containers carry the literal
`smallbench` label. If the cap cannot be kept, operations stop with `ssd-cap`.

The archive on /mnt/hdd is written only while `mountpoint -q /mnt/hdd` succeeds
and only under min(archive_cap_gb, HDD free space - archive_free_margin_gb).
Loads verify the file SHA-256 and the loaded image id; on any mismatch the file
is deleted and the image re-pulled, which must match the recorded image id.
E-022 rule 4: before any pull or load the storage gate must pass (containerd on
the /mnt/data device, root fs >= 10 GB free, /mnt/data >= 20 GB free); on failure
nothing is pulled or loaded and StorageError is raised (the caller escalates).
"""

from __future__ import annotations

import contextlib
import fcntl
import hashlib
import json
import re
import shutil
import subprocess
import time
import tomllib
import urllib.request
from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

from ..run import env

REPO_ROOT = Path(__file__).resolve().parents[3]
ARCHIVE_DIR = Path("/mnt/hdd/local-ai-docker-archive")
MOUNT_POINT = Path("/mnt/hdd")
LABEL = "smallbench"
PULL_RETRY_DELAYS_S = [60, 300, 900]  # R17: retry 3 times, after 1, 5 and 15 minutes

_SIZE_RE = re.compile(r"^([\d.]+)\s*([A-Za-z]*)$")
_UNITS = {"B": 1, "kB": 1e3, "KB": 1e3, "MB": 1e6, "GB": 1e9, "TB": 1e12}


class DockerError(Exception):
    """A docker operation failed."""


class SsdCapError(DockerError):
    """The SSD cap cannot be kept by evicting smallbench's own images/containers."""


class ArchiveError(DockerError):
    """The archive is unavailable (not mounted) or would exceed its cap/margin."""


class StorageError(DockerError):
    """E-022 rule 4: the storage gate failed; nothing was pulled or loaded."""


def _now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _parse_size(text: str) -> float:
    m = _SIZE_RE.match(text.strip())
    if not m:
        raise DockerError(f"cannot parse docker size {text!r}")
    return float(m.group(1)) * _UNITS.get(m.group(2) or "B", 1)


def default_limits() -> dict:
    return tomllib.loads((REPO_ROOT / "configs" / "bench" / "limits.toml").read_text())


class Docker:
    """Subprocess wrapper around the docker CLI; tests replace it with a fake."""

    def _run(self, args: list[str]) -> subprocess.CompletedProcess:
        p = subprocess.run(["docker", *args], capture_output=True, text=True)
        if p.returncode != 0:
            raise DockerError(f"docker {' '.join(args)}: {p.stderr.strip()}")
        return p

    def pull(self, name: str) -> None:
        self._run(["pull", name])

    def inspect(self, ref: str) -> dict | None:
        p = subprocess.run(
            ["docker", "image", "inspect", ref, "--format", "{{json .}}"],
            capture_output=True,
            text=True,
        )
        if p.returncode != 0:
            return None
        return json.loads(p.stdout)

    def rmi(self, ref: str) -> None:
        self._run(["rmi", ref])

    def system_df_bytes(self) -> float:
        p = self._run(["system", "df", "--format", "{{json .}}"])
        return sum(_parse_size(json.loads(line)["Size"]) for line in p.stdout.splitlines())

    def stopped_labelled(self) -> list[str]:
        p = self._run(
            [
                "ps",
                "-aq",
                "--filter",
                f"label={LABEL}",
                "--filter",
                "status=exited",
                "--filter",
                "status=created",
            ]
        )
        return p.stdout.split()

    def rm_container(self, cid: str) -> None:
        self._run(["rm", cid])

    def save(self, name: str, dest: Path) -> None:
        saver = subprocess.Popen(["docker", "save", name], stdout=subprocess.PIPE)
        zstd = subprocess.Popen(["zstd", "-3", "-T0", "-o", str(dest)], stdin=saver.stdout)
        saver.stdout.close()
        zstd.communicate()
        saver.wait()
        if saver.returncode != 0 or zstd.returncode != 0:
            raise DockerError(f"docker save | zstd failed for {name}")

    def load(self, src: Path) -> str:
        zstd = subprocess.Popen(["zstd", "-dc", str(src)], stdout=subprocess.PIPE)
        loader = subprocess.Popen(
            ["docker", "load"], stdin=zstd.stdout, stdout=subprocess.PIPE, text=True
        )
        zstd.stdout.close()
        out, _ = loader.communicate()
        zstd.wait()
        if zstd.returncode != 0 or loader.returncode != 0:
            raise DockerError(f"zstd -dc | docker load failed for {src}")
        m = re.search(r"Loaded image: (\S+)", out)
        if not m:
            raise DockerError(f"docker load gave no image name: {out!r}")
        info = self.inspect(m.group(1))
        if info is None:
            raise DockerError(f"loaded image {m.group(1)} not inspectable")
        return info["Id"]


def _registry_digest(name: str) -> str:
    """Docker-Content-Digest from the registry (anonymous token), as in the T-106 spike."""
    repo, tag = name.rsplit(":", 1)
    with urllib.request.urlopen(
        f"https://auth.docker.io/token?service=registry.docker.io&scope=repository:{repo}:pull",
        timeout=60,
    ) as r:
        token = json.loads(r.read())["token"]
    req = urllib.request.Request(
        f"https://registry-1.docker.io/v2/{repo}/manifests/{tag}",
        method="HEAD",
        headers={
            "Authorization": f"Bearer {token}",
            "Accept": (
                "application/vnd.oci.image.manifest.v1+json, "
                "application/vnd.oci.image.index.v1+json, "
                "application/vnd.docker.distribution.manifest.v2+json, "
                "application/vnd.docker.distribution.manifest.list.v2+json"
            ),
        },
    )
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.headers["Docker-Content-Digest"]


class ImageManager:
    def __init__(
        self,
        docker: Docker | None = None,
        *,
        root: Path = REPO_ROOT,
        archive_dir: Path = ARCHIVE_DIR,
        limits: dict | None = None,
        sleep=time.sleep,
        mounted=None,
        disk_free=None,
        storage_gate=None,
    ):
        self.docker = docker or Docker()
        self.root = root
        self.archive_dir = archive_dir
        self.limits = limits if limits is not None else default_limits()
        self.sleep = sleep
        self.index_path = root / "data" / "bench" / "images" / "index.json"
        self.lock_path = root / ".locks" / "docker-images.lock"
        self._mounted = mounted or (
            lambda: subprocess.run(["mountpoint", "-q", str(MOUNT_POINT)]).returncode == 0
        )
        self._disk_free = disk_free or (lambda: shutil.disk_usage(MOUNT_POINT).free)
        self._storage_gate = storage_gate or env.storage_gate

    # -- state ------------------------------------------------------------

    @property
    def index(self) -> dict:
        if self.index_path.exists():
            return json.loads(self.index_path.read_text(encoding="utf-8"))
        return {}

    def _save_index(self, index: dict) -> None:
        self.index_path.parent.mkdir(parents=True, exist_ok=True)
        self.index_path.write_text(json.dumps(index, indent=1) + "\n", encoding="utf-8")

    @contextlib.contextmanager
    def _lock(self) -> Iterator[None]:
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        with self.lock_path.open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(f, fcntl.LOCK_UN)

    def archive_bytes(self) -> float:
        if not self._mounted():
            return 0.0
        return sum(f.stat().st_size for f in self.archive_dir.glob("*.tar.zst"))

    # -- operations -------------------------------------------------------

    def ensure(self, name: str, expected_id: str | None = None) -> dict:
        """Local image, else archive load with D16 checks, else pull with R17 retries."""
        with self._lock():
            info = self.docker.inspect(name)
            if info is not None and (expected_id is None or info["Id"] == expected_id):
                if info["Size"] > self.limits["image_max_gb"] * 1e9:
                    self.docker.rmi(name)
                    raise DockerError(f"image {name} uncompressed {info['Size']} B > image_max_gb")
                return self._track(name, info)
            # E-022 rule 4: everything below is an archive load or a pull.
            problems = self._storage_gate()
            if problems:
                raise StorageError("; ".join(problems))
            index = self.index
            entry = index.get(expected_id) if expected_id else None
            if entry is None:
                entry = next((e for e in index.values() if e["name"] == name), None)
            if entry is not None and entry.get("archive"):
                f = self.archive_dir / entry["archive"]["file"]
                if f.exists() and _sha256_file(f) == entry["archive"]["sha256"]:
                    loaded_id = self.docker.load(f)
                    if loaded_id == entry["image_id"]:
                        entry["last_used"] = _now()
                        index[entry["image_id"]] = entry
                        self._save_index(index)
                        # D16/S2: a load puts the image on the SSD, so enforce the
                        # cap here too, exactly as on the pull path below.
                        try:
                            self._enforce_ssd_cap()
                        except SsdCapError:
                            with contextlib.suppress(DockerError):
                                self.docker.rmi(loaded_id)
                            # keep the index entry: the archive is still valid.
                            raise
                        return entry
                # D16: corrupt file or wrong id -> delete, re-pull, must match.
                f.unlink(missing_ok=True)
                entry["archive"] = None
                index[entry["image_id"]] = entry
                self._save_index(index)
            self._pull_with_retries(name)
            info = self.docker.inspect(name)
            if info is None:
                raise DockerError(f"image {name} not inspectable after pull")
            if expected_id is not None and info["Id"] != expected_id:
                self.docker.rmi(name)
                raise DockerError(f"pulled id {info['Id']} != recorded {expected_id}")
            if info["Size"] > self.limits["image_max_gb"] * 1e9:
                self.docker.rmi(name)
                raise DockerError(f"image {name} uncompressed {info['Size']} B > image_max_gb")
            entry = self._track(name, info)
            try:
                self._enforce_ssd_cap()
            except SsdCapError:
                with contextlib.suppress(DockerError):
                    self.docker.rmi(name)
                index = self.index
                index.pop(info["Id"], None)
                self._save_index(index)
                raise
            return entry

    def _pull_with_retries(self, name: str) -> None:
        for attempt in range(len(PULL_RETRY_DELAYS_S) + 1):
            try:
                self.docker.pull(name)
                return
            except DockerError:
                if attempt == len(PULL_RETRY_DELAYS_S):
                    raise
                self.sleep(PULL_RETRY_DELAYS_S[attempt])

    def _track(self, name: str, info: dict) -> dict:
        index = self.index
        entry = index.get(info["Id"], {})
        digest = entry.get("registry_digest")
        if not digest:
            digests = info.get("RepoDigests") or []
            digest = digests[0].split("@")[1] if digests else _registry_digest(name)
        entry.update(
            {
                "name": name,
                "image_id": info["Id"],
                "size_bytes": info["Size"],
                "registry_digest": digest,
                "last_used": _now(),
            }
        )
        entry.setdefault("archive", None)
        index[info["Id"]] = entry
        self._save_index(index)
        return entry

    def _enforce_ssd_cap(self, incoming: float = 0) -> None:
        cap = self.limits["docker_ssd_cap_gb"] * 1e9
        if self.docker.system_df_bytes() + incoming <= cap:
            return
        for cid in self.docker.stopped_labelled():
            self.docker.rm_container(cid)
            if self.docker.system_df_bytes() + incoming <= cap:
                return
        index = self.index
        local = [e for e in index.values() if self.docker.inspect(e["image_id"]) is not None]
        for e in sorted(local, key=lambda e: e["last_used"]):
            try:
                self.docker.rmi(e["image_id"])
            except DockerError:
                continue  # in use by a running container: not evictable
            # An evicted archived image keeps its index entry (the archive on the
            # HDD is still valid and re-loadable); only unarchived images are dropped.
            if not e.get("archive"):
                index.pop(e["image_id"], None)
            self._save_index(index)
            if self.docker.system_df_bytes() + incoming <= cap:
                return
        raise SsdCapError("ssd-cap")

    def save_archive(self, image_id: str) -> dict:
        """Save once to <image id>.tar.zst; record SHA-256 and size in the index."""
        with self._lock():
            index = self.index
            entry = index[image_id]
            if not self._mounted():
                raise ArchiveError("not-mounted")
            f = self.archive_dir / f"{image_id}.tar.zst"
            if f.exists():
                sha = _sha256_file(f)
                if entry.get("archive") and entry["archive"]["sha256"] != sha:
                    f.unlink()  # corrupted since it was recorded: save again
                else:
                    entry["archive"] = {"file": f.name, "sha256": sha, "bytes": f.stat().st_size}
                    self._save_index(index)
                    return entry["archive"]
            # Conservative space check: the compressed file is no larger than the
            # uncompressed image, so reserving size_bytes can never overshoot.
            est = entry["size_bytes"]
            if self.archive_bytes() + est > self.limits["archive_cap_gb"] * 1e9:
                raise ArchiveError("archive-cap")
            if self._disk_free() - est < self.limits["archive_free_margin_gb"] * 1e9:
                raise ArchiveError("free-margin")
            self.archive_dir.mkdir(parents=True, exist_ok=True)
            self.docker.save(entry["name"], f)
            entry["archive"] = {
                "file": f.name,
                "sha256": _sha256_file(f),
                "bytes": f.stat().st_size,
            }
            self._save_index(index)
            return entry["archive"]

    def remove(self, ref: str) -> None:
        with self._lock():
            info = self.docker.inspect(ref)
            self.docker.rmi(ref)
            if info is not None:
                index = self.index
                index.pop(info["Id"], None)
                self._save_index(index)

    def status(self) -> str:
        with self._lock():
            ssd_gb = self.docker.system_df_bytes() / 1e9
            archive_gb = self.archive_bytes() / 1e9
            archived = sum(
                1
                for e in self.index.values()
                if e.get("archive") and (self.archive_dir / e["archive"]["file"]).exists()
            )
            return f"IMAGES ssd_gb={ssd_gb:.1f} archive_gb={archive_gb:.1f} archived={archived}"
