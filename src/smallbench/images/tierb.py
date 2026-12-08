"""Tier B image builder (T-208 S2), beside the Step 1 image manager.

`build_tierb` turns an admitted image id into a Tier B task image: the bug is
already in the working tree, then the repository's history is replaced by one
orphan root commit of the bugged tree, every other ref is deleted, the reflog is
expired, unreachable objects are pruned and __pycache__ is removed. The commit is
labelled smallbench and its index entry goes to the job's own index file, never to
data/bench/images/index.json (D35).

Every docker operation is bounded by OP_TIMEOUT_S (T-208 S2's 10-minute limit).
"""

from __future__ import annotations

import json
import re
import subprocess
import tempfile
from pathlib import Path

from .manager import (
    Docker,
    DockerError,
    ImageManager,
    SsdCapError,
    StorageError,
    _now,
    _sha256_file,
)

OP_TIMEOUT_S = 600
LABEL = "smallbench.tierb-job"
BUILT_LABEL = "smallbench=tierb"


class BoundedDocker(Docker):
    """The image manager's docker wrapper with a timeout on every call."""

    def __init__(self, timeout: float = OP_TIMEOUT_S):
        self.timeout = timeout

    def _run(self, args: list[str]) -> subprocess.CompletedProcess:
        try:
            p = subprocess.run(
                ["docker", *args], capture_output=True, text=True, timeout=self.timeout
            )
        except subprocess.TimeoutExpired as e:
            raise DockerError(f"timeout after {self.timeout}s: docker {' '.join(args)}") from e
        if p.returncode != 0:
            raise DockerError(f"docker {' '.join(args)}: {p.stderr.strip()}")
        return p

    def inspect(self, ref: str) -> dict | None:
        p = subprocess.run(
            ["docker", "image", "inspect", ref, "--format", "{{json .}}"],
            capture_output=True,
            text=True,
            timeout=self.timeout,
        )
        return json.loads(p.stdout) if p.returncode == 0 else None

    def run_detached(self, image: str) -> str:
        p = self._run(
            [
                "run",
                "-d",
                "--network",
                "none",
                "--cpus",
                "2",
                "--cpu-shares",
                "256",
                "--label",
                f"{LABEL}=1",
                image,
                "sleep",
                "infinity",
            ]
        )
        return p.stdout.strip()

    def cp(self, src: str, dst: str) -> None:
        self._run(["cp", src, dst])

    def exec(self, cid: str, cmd: str) -> tuple[int, str]:
        try:
            p = subprocess.run(
                ["docker", "exec", cid, "bash", "-c", cmd],
                capture_output=True,
                text=True,
                timeout=self.timeout,
            )
        except subprocess.TimeoutExpired:
            raise DockerError(f"timeout after {self.timeout}s: docker exec") from None
        return p.returncode, p.stdout + p.stderr

    def rm_force(self, cid: str) -> None:
        self._run(["rm", "-f", cid])

    def commit(self, cid: str, name: str, workdir: str) -> str:
        p = self._run(
            [
                "commit",
                "--change",
                f"LABEL {BUILT_LABEL}",
                "--change",
                f"WORKDIR {workdir}",
                cid,
                name,
            ]
        )
        return p.stdout.strip()

    def save(self, name: str, dest: Path) -> None:
        saver = subprocess.Popen(["docker", "save", name], stdout=subprocess.PIPE)
        zstd = subprocess.Popen(["zstd", "-3", "-T0", "-o", str(dest)], stdin=saver.stdout)
        saver.stdout.close()
        try:
            zstd.communicate(timeout=self.timeout)
            saver.wait(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            for process in (zstd, saver):
                process.kill()
            raise DockerError(f"timeout after {self.timeout}s: docker save") from None
        if saver.returncode != 0 or zstd.returncode != 0:
            raise DockerError(f"docker save | zstd failed for {name}")

    def load(self, src: Path) -> str:
        zstd = subprocess.Popen(["zstd", "-dc", str(src)], stdout=subprocess.PIPE)
        loader = subprocess.Popen(
            ["docker", "load"], stdin=zstd.stdout, stdout=subprocess.PIPE, text=True
        )
        zstd.stdout.close()
        try:
            out, _ = loader.communicate(timeout=self.timeout)
            zstd.wait(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            for process in (loader, zstd):
                process.kill()
            raise DockerError(f"timeout after {self.timeout}s: docker load") from None
        if zstd.returncode != 0 or loader.returncode != 0:
            raise DockerError(f"zstd -dc | docker load failed for {src}")
        m = re.search(r"Loaded image: (\S+)", out)
        if not m:
            raise DockerError(f"docker load gave no image name: {out!r}")
        info = self.inspect(m.group(1))
        if info is None:
            raise DockerError(f"loaded image {m.group(1)} not inspectable")
        return info["Id"]


class TierbImageManager(ImageManager):
    """The shared manager, with its index kept in the job directory (D35).

    The main checkout's index is read (never written) so the admitted images are
    loaded from the shared archive; a missing archive entry is an error, never a pull.
    """

    def __init__(self, index_path: Path, main_index_path: Path | None = None, **kwargs):
        super().__init__(**kwargs)
        self.index_path = Path(index_path)
        self.main_index_path = (
            Path(main_index_path)
            if main_index_path
            else self.root / "data" / "bench" / "images" / "index.json"
        )

    @property
    def main_index(self) -> dict:
        try:
            return json.loads(self.main_index_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return {}

    def ensure(self, name: str, expected_id: str | None = None) -> dict:
        """Local image, else load its archive entry from the main index; never pull."""
        with self._lock():
            info = self.docker.inspect(name)
            if info is not None and (expected_id is None or info["Id"] == expected_id):
                if info["Size"] > self.limits["image_max_gb"] * 1e9:
                    self.docker.rmi(name)
                    raise DockerError(f"image {name} uncompressed > image_max_gb")
                return self._track(name, info)
            problems = self._storage_gate()
            if problems:
                raise StorageError("; ".join(problems))
            index = self.main_index
            entry = index.get(expected_id) if expected_id else None
            if entry is None:
                entry = next((e for e in index.values() if e["name"] == name), None)
            if entry is None or not entry.get("archive"):
                raise DockerError(f"image {name} is not local and has no archived entry")
            f = self.archive_dir / entry["archive"]["file"]
            if not f.exists() or _sha256_file(f) != entry["archive"]["sha256"]:
                raise DockerError(f"archive {f.name} is missing or does not match its SHA-256")
            loaded = self.docker.load(f)
            if loaded != entry["image_id"]:
                raise DockerError(f"loaded id {loaded} != recorded {entry['image_id']}")
            info = self.docker.inspect(name)
            if info is None:
                raise DockerError(f"loaded image {name} not inspectable")
            self._enforce_ssd_cap(keep={entry["image_id"]})
            return self._track(name, info)

    def _enforce_ssd_cap(self, incoming: float = 0, keep: set[str] | None = None) -> None:
        """The manager's eviction, over the main index read-only and the job index.

        The image just loaded is never evicted; the main index is never written.
        """
        cap = self.limits["docker_ssd_cap_gb"] * 1e9
        if self.docker.system_df_bytes() + incoming <= cap:
            return
        for cid in self.docker.stopped_labelled():
            self.docker.rm_container(cid)
            if self.docker.system_df_bytes() + incoming <= cap:
                return
        job = self.index
        entries = {**self.main_index, **job}
        protected = keep or set()
        local = [
            e
            for e in entries.values()
            if e["image_id"] not in protected and self.docker.inspect(e["image_id"]) is not None
        ]
        for e in sorted(local, key=lambda e: e.get("last_used", "")):
            try:
                self.docker.rmi(e["image_id"])
            except DockerError:
                continue
            if e["image_id"] in job and not e.get("archive"):
                job.pop(e["image_id"], None)
                self._save_index(job)
            if self.docker.system_df_bytes() + incoming <= cap:
                return
        raise SsdCapError("ssd-cap")

    def track(self, name: str, info: dict, head: str) -> dict:
        entry = {
            "name": name,
            "image_id": info["Id"],
            "size_bytes": info["Size"],
            "registry_digest": None,
            "head": head,
            "generated": _now(),
            "last_used": _now(),
            "archive": None,
        }
        index = self.index
        index[info["Id"]] = entry
        self._save_index(index)
        return entry

    def forget_on_disk(self, image_id: str) -> None:
        """Free the SSD after the archive save; the index entry keeps the record."""
        self.docker.rmi(image_id)
        entry = self.index.get(image_id, {})
        entry["removed_from_ssd"] = True
        index = self.index
        index[image_id] = entry
        self._save_index(index)


def history_reset(repo: str) -> str:
    ident = "-c user.name=smallbench -c user.email=smallbench@example.invalid"
    return (
        f"set -e; cd {repo};"
        f"git {ident} checkout -q --orphan tierb-root;"
        f"git {ident} add -A;"
        f"git {ident} commit -q -m base;"
        "for ref in $(git for-each-ref --format='%(refname)' refs/); do "
        '[ "$ref" = refs/heads/tierb-root ] || git update-ref -d "$ref"; done;'
        "rm -f .git/ORIG_HEAD;"
        "git reflog expire --expire=now --all;"
        "git gc --prune=now -q;"
        "find . -type d -name __pycache__ -prune -exec rm -rf {} +;"
        "git rev-parse HEAD"
    )


def build_tierb(
    mgr: TierbImageManager,
    *,
    base_image: str,
    name: str,
    repo_dir: str,
    file: str,
    content: str,
    timeout: float = OP_TIMEOUT_S,
) -> dict:
    """Build one Tier B image from an admitted image; return its index entry and head."""
    cid = mgr.docker.run_detached(base_image)
    try:
        with tempfile.NamedTemporaryFile("w", suffix=Path(file).suffix, delete=False) as f:
            f.write(content)
            temp = Path(f.name)
        try:
            mgr.docker.cp(str(temp), f"{cid}:{repo_dir}/{file}")
        finally:
            temp.unlink(missing_ok=True)
        rc, out = mgr.docker.exec(cid, history_reset(repo_dir))
        if rc != 0:
            raise DockerError(f"history reset failed: {out.strip()[-1000:]}")
        head = out.strip().splitlines()[-1]
        image_id = mgr.docker.commit(cid, name, repo_dir)
    finally:
        mgr.docker.rm_force(cid)
    info = mgr.docker.inspect(image_id or name)
    if info is None:
        raise DockerError(f"built image {name} not inspectable")
    entry = mgr.track(name, info, head)
    entry["head"] = head
    return entry
