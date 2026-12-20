"""T-208 S4: Tier B images — history reset, bounded docker calls, job-local index."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from smallbench.images import tierb
from smallbench.images.tierb import (
    BUILT_LABEL,
    OP_TIMEOUT_S,
    BoundedDocker,
    TierbImageManager,
    build_tierb,
    history_reset,
)

LIMITS = {
    "image_max_gb": 10,
    "docker_ssd_cap_gb": 40,
    "archive_cap_gb": 400,
    "archive_free_margin_gb": 20,
}
CONTENT = "def add(a, b):\n    return a - b\n"


class FakeDocker:
    def __init__(self, exec_rc: int = 0, exec_out: str = "new-head\n", size: int = 10**9):
        self.exec_rc = exec_rc
        self.exec_out = exec_out
        self.size = size
        self.commands: list[str] = []
        self.copies: list[tuple[bytes, str]] = []
        self.commit_args: list[tuple[str, str]] = []
        self.removed: list[str] = []
        self.images = {
            "base:latest": {
                "Id": "sha256:base",
                "Size": size,
                "RepoDigests": ["base:latest@sha256:digest"],
            },
        }

    def run_detached(self, image):
        self.commands.append(f"run {image}")
        return "cid"

    def cp(self, src, dst):
        self.copies.append((Path(src).read_bytes(), dst))

    def exec(self, cid, cmd):
        self.commands.append(cmd)
        return self.exec_rc, self.exec_out

    def commit(self, cid, name, workdir):
        self.commit_args.append((name, workdir))
        self.images["sha256:built"] = {"Id": "sha256:built", "Size": self.size}
        return "sha256:built"

    def inspect(self, ref):
        if ref in self.images:
            return self.images[ref]
        return next((image for image in self.images.values() if image.get("Id") == ref), None)

    def rm_force(self, cid):
        self.removed.append(cid)

    def save(self, name, dest):
        dest.write_bytes(b"zipped")

    def load(self, src):
        self.loaded = getattr(self, "loaded", [])
        self.loaded.append(Path(src))
        self.images["img:latest"] = {
            "Id": "sha256:base",
            "Size": 10**9,
            "RepoDigests": ["img:latest@sha256:digest"],
        }
        return "sha256:base"

    def pull(self, name):
        self.pulled = getattr(self, "pulled", [])
        self.pulled.append(name)

    def system_df_bytes(self):
        return sum(image["Size"] for image in self.images.values())

    def stopped_labelled(self):
        return []

    def rmi(self, ref):
        for key, image in list(self.images.items()):
            if key == ref or image.get("Id") == ref:
                del self.images[key]


def mgr_for(tmp_path: Path, docker=None) -> TierbImageManager:
    archive = tmp_path / "archive"
    archive.mkdir(exist_ok=True)

    def storage_gate(*, stat=None, disk_free=None) -> list[str]:
        return []

    return TierbImageManager(
        tmp_path / "job/index.json",
        docker=docker or FakeDocker(),
        root=tmp_path / "main",
        archive_dir=archive,
        limits=LIMITS,
        mounted=lambda: True,
        disk_free=lambda: 10**12,
        storage_gate=storage_gate,
    )


def test_build_tierb_applies_the_bug_and_resets_history(tmp_path):
    docker = FakeDocker()
    mgr = mgr_for(tmp_path, docker)
    entry = build_tierb(
        mgr,
        base_image="base:latest",
        name="smallbench/tierb:x",
        repo_dir="/testbed",
        file="pkg/mod.py",
        content=CONTENT,
    )
    assert entry["image_id"] == "sha256:built"
    assert entry["head"] == "new-head"
    assert docker.copies and docker.copies[0][0] == CONTENT.encode()
    assert docker.copies[0][1] == "cid:/testbed/pkg/mod.py"
    assert docker.commit_args == [("smallbench/tierb:x", "/testbed")]
    assert "cid" in docker.removed
    script = docker.commands[-1]
    for step in (
        "checkout -q --orphan",
        "update-ref -d",
        "reflog expire --expire=now --all",
        "gc --prune=now",
        "name __pycache__",
        "rm -f .git/ORIG_HEAD",
    ):
        assert step in script
    index = json.loads((tmp_path / "job/index.json").read_text())
    assert index["sha256:built"]["name"] == "smallbench/tierb:x"
    assert not (tmp_path / "main/data/bench/images/index.json").exists()


def test_build_tierb_removes_the_container_when_history_reset_fails(tmp_path):
    docker = FakeDocker(exec_rc=1, exec_out="fatal")
    with pytest.raises(tierb.DockerError):
        build_tierb(
            mgr_for(tmp_path, docker),
            base_image="base:latest",
            name="smallbench/tierb:x",
            repo_dir="/testbed",
            file="pkg/mod.py",
            content=CONTENT,
        )
    assert docker.removed == ["cid"]
    assert not (tmp_path / "job/index.json").exists()


def test_archive_is_saved_and_recorded_in_the_job_index(tmp_path):
    docker = FakeDocker()
    mgr = mgr_for(tmp_path, docker)
    entry = build_tierb(
        mgr,
        base_image="base:latest",
        name="smallbench/tierb:x",
        repo_dir="/testbed",
        file="pkg/mod.py",
        content=CONTENT,
    )
    archive = mgr.save_archive(entry["image_id"])
    assert (tmp_path / "archive" / archive["file"]).read_bytes() == b"zipped"
    index = json.loads((tmp_path / "job/index.json").read_text())
    assert index["sha256:built"]["archive"] == archive


def test_forget_on_disk_keeps_the_index_entry(tmp_path):
    docker = FakeDocker()
    mgr = mgr_for(tmp_path, docker)
    entry = build_tierb(
        mgr,
        base_image="base:latest",
        name="smallbench/tierb:x",
        repo_dir="/testbed",
        file="pkg/mod.py",
        content=CONTENT,
    )
    mgr.forget_on_disk(entry["image_id"])
    index = json.loads((tmp_path / "job/index.json").read_text())
    assert index["sha256:built"]["removed_from_ssd"] is True


def test_manager_lock_is_the_main_checkouts_shared_lock(tmp_path):
    mgr = mgr_for(tmp_path)
    assert mgr.lock_path == tmp_path / "main/.locks/docker-images.lock"


def test_docker_commands_are_bounded_and_labelled(tmp_path, monkeypatch):
    calls = []

    def fake_run(args, **kwargs):
        calls.append((args, kwargs))
        return subprocess.CompletedProcess(args, 0, "sha256:new\n", "")

    monkeypatch.setattr(subprocess, "run", fake_run)
    docker = BoundedDocker()
    docker.run_detached("base:latest")
    docker.commit("cid", "smallbench/tierb:x", "/testbed")
    docker.exec("cid", "true")
    for _args, kwargs in calls:
        assert kwargs["timeout"] == OP_TIMEOUT_S == 600
    run_args = calls[0][0]
    assert "--network" in run_args and "none" in run_args
    assert "--cpus" in run_args and "2" in run_args
    assert "--label" in run_args and "smallbench.tierb-job=1" in run_args
    commit_args = calls[1][0]
    assert BUILT_LABEL in " ".join(commit_args)
    assert "WORKDIR /testbed" in commit_args


def test_docker_timeout_raises_a_docker_error(monkeypatch):
    def timeout(args, **kwargs):
        raise subprocess.TimeoutExpired(args, kwargs.get("timeout"))

    monkeypatch.setattr(subprocess, "run", timeout)
    with pytest.raises(tierb.DockerError, match="timeout"):
        BoundedDocker()._run(["ps"])


def test_ensure_loads_the_shared_archive_and_never_pulls(tmp_path):
    archive = tmp_path / "archive"
    archive.mkdir()
    data = b"zipped"
    (archive / "img.tar.zst").write_bytes(data)
    main_index = tmp_path / "main/data/bench/images/index.json"
    main_index.parent.mkdir(parents=True)
    main_index.write_text(
        json.dumps(
            {
                "sha256:base": {
                    "name": "img:latest",
                    "image_id": "sha256:base",
                    "archive": {
                        "file": "img.tar.zst",
                        "sha256": hashlib.sha256(data).hexdigest(),
                        "bytes": len(data),
                    },
                }
            }
        )
    )
    before = main_index.read_bytes()
    docker = FakeDocker()
    mgr = mgr_for(tmp_path, docker)
    entry = mgr.ensure("img:latest", "sha256:base")
    assert entry["image_id"] == "sha256:base"
    assert docker.loaded == [archive / "img.tar.zst"]
    assert not getattr(docker, "pulled", [])
    assert json.loads((tmp_path / "job/index.json").read_text())["sha256:base"]["name"]
    assert main_index.read_bytes() == before  # the main index was only read


def test_ensure_refuses_a_missing_or_corrupt_archive_instead_of_pulling(tmp_path):
    main_index = tmp_path / "main/data/bench/images/index.json"
    main_index.parent.mkdir(parents=True)
    main_index.write_text(
        json.dumps(
            {
                "sha256:base": {
                    "name": "img:latest",
                    "image_id": "sha256:base",
                    "archive": {"file": "gone.tar.zst", "sha256": "x", "bytes": 1},
                }
            }
        )
    )
    docker = FakeDocker()
    with pytest.raises(tierb.DockerError, match="does not match|missing"):
        mgr_for(tmp_path, docker).ensure("img:latest", "sha256:base")
    assert not getattr(docker, "pulled", [])
    main_index.write_text(
        json.dumps(
            {"sha256:base": {"name": "img:latest", "image_id": "sha256:base", "archive": None}}
        )
    )
    with pytest.raises(tierb.DockerError, match="no archived entry"):
        mgr_for(tmp_path, docker).ensure("img:latest", "sha256:base")
    assert not getattr(docker, "pulled", [])


def test_ssd_cap_evicts_main_index_images_without_writing_that_index(tmp_path):
    docker = FakeDocker()
    for name in ("old", "new"):
        docker.images[name] = {
            "Id": f"sha256:{name}",
            "Size": 1_000_000_000,
            "RepoDigests": [f"{name}@sha256:d"],
        }
    mgr = mgr_for(tmp_path, docker)
    mgr.limits = {**LIMITS, "docker_ssd_cap_gb": 1.5}
    main_index = tmp_path / "main/data/bench/images/index.json"
    main_index.parent.mkdir(parents=True)
    main_index.write_text(
        json.dumps(
            {
                f"sha256:{name}": {
                    "name": name,
                    "image_id": f"sha256:{name}",
                    "last_used": stamp,
                    "archive": {"file": f"{name}.tar.zst", "sha256": "x", "bytes": 1},
                }
                for name, stamp in (("old", "2026-01-01"), ("new", "2026-06-01"))
            }
        )
    )
    before = main_index.read_bytes()
    mgr._enforce_ssd_cap()
    assert "old" not in docker.images
    assert main_index.read_bytes() == before
    keeper = FakeDocker()
    keeper.images = {
        "keep": {"Id": "sha256:keep", "Size": 2_000_000_000, "RepoDigests": ["keep@sha256:d"]}
    }
    mgr2 = mgr_for(tmp_path, keeper)
    mgr2.limits = {**LIMITS, "docker_ssd_cap_gb": 1}
    with pytest.raises(tierb.SsdCapError):
        mgr2._enforce_ssd_cap(keep={"sha256:keep"})


def test_history_reset_names_the_single_commit_and_cleanup():
    script = history_reset("/testbed")
    assert "refs/heads/tierb-root" in script
    assert "commit -q -m base" in script
