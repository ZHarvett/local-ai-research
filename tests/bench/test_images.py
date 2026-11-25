"""T-107 S4: image manager — retries, SSD cap, archive guards, D16 load checks, status."""

from __future__ import annotations

import hashlib
import json
import re

import pytest

from smallbench.images import ArchiveError, DockerError, ImageManager, SsdCapError
from smallbench.images.manager import PULL_RETRY_DELAYS_S, StorageError

IMG = "swerebench/test:latest"
ID = "sha256:aaaa"
DIGEST = "sha256:dddd"


def image_info(name=IMG, image_id=ID, size=1_000_000_000):
    return {"Id": image_id, "Size": size, "RepoDigests": [f"{name}@{DIGEST}"], "RepoTags": [name]}


class FakeDocker:
    def __init__(self, images=None, pull_failures=0, load_id=ID):
        self.images = dict(images or {})
        self.pull_failures = pull_failures
        self.load_id = load_id
        self.pulled = []
        self.removed = []
        self.saved = []
        self.loaded = []
        self.containers = {}
        self.df = None  # override system_df_bytes

    def pull(self, name):
        self.pulled.append(name)
        if self.pull_failures > 0:
            self.pull_failures -= 1
            raise DockerError("pull failed")
        self.images[name] = image_info(name)

    def inspect(self, ref):
        if ref in self.images:
            return self.images[ref]
        return next((i for i in self.images.values() if i["Id"] == ref), None)

    def rmi(self, ref):
        info = self.inspect(ref)
        if info is None:
            raise DockerError(f"no such image {ref}")
        self.removed.append(info["Id"])
        self.images = {n: i for n, i in self.images.items() if i["Id"] != info["Id"]}

    def system_df_bytes(self):
        if self.df is not None:
            return self.df
        return sum(i["Size"] for i in self.images.values())

    def stopped_labelled(self):
        return [c for c, v in self.containers.items() if v == "smallbench"]

    def rm_container(self, cid):
        del self.containers[cid]

    def save(self, name, dest):
        self.saved.append((name, dest))
        dest.write_bytes(b"fake-archive-content")

    def load(self, src):
        self.loaded.append(src)
        self.images[IMG] = image_info(image_id=self.load_id)
        return self.load_id


@pytest.fixture
def mgr(tmp_path):
    archive = tmp_path / "archive"
    archive.mkdir()
    sleeps = []
    m = ImageManager(
        FakeDocker(),
        root=tmp_path,
        archive_dir=archive,
        limits={
            "docker_ssd_cap_gb": 40,
            "archive_cap_gb": 400,
            "archive_free_margin_gb": 20,
            "image_max_gb": 10,
        },
        sleep=sleeps.append,
        mounted=lambda: True,
        disk_free=lambda: 500e9,
        storage_gate=lambda: [],
    )
    m.sleeps = sleeps
    return m


def test_pull_retries_then_success(mgr):
    mgr.docker.pull_failures = 3
    entry = mgr.ensure(IMG)
    assert entry["image_id"] == ID
    assert len(mgr.docker.pulled) == 4
    assert mgr.sleeps == PULL_RETRY_DELAYS_S == [60, 300, 900]


def test_pull_failure_after_retries(mgr):
    mgr.docker.pull_failures = 4
    with pytest.raises(DockerError):
        mgr.ensure(IMG)
    assert len(mgr.docker.pulled) == 4


def test_oversize_image_rejected(mgr):
    mgr.docker.images[IMG] = image_info(size=11e9)
    with pytest.raises(DockerError, match="image_max_gb"):
        mgr.ensure(IMG)
    assert mgr.docker.removed == [ID]  # not kept on the SSD


def test_ssd_cap_evicts_lru_tracked_image(mgr):
    mgr.limits["docker_ssd_cap_gb"] = 10
    old = image_info("old:latest", "sha256:old", 5e9)
    new = image_info("new:latest", "sha256:new", 5e9)
    mgr.docker.images = {"old:latest": old, "new:latest": new}
    index = {
        "sha256:old": {
            "name": "old:latest",
            "image_id": "sha256:old",
            "size_bytes": 5e9,
            "registry_digest": DIGEST,
            "last_used": "2026-01-01T00:00:00+00:00",
            "archive": None,
        },
        "sha256:new": {
            "name": "new:latest",
            "image_id": "sha256:new",
            "size_bytes": 5e9,
            "registry_digest": DIGEST,
            "last_used": "2026-11-01T00:00:00+00:00",
            "archive": None,
        },
    }
    mgr._save_index(index)
    mgr.ensure(IMG)  # +1 GB -> 11 GB > 10 GB cap -> evict the LRU (old)
    assert "sha256:old" in mgr.docker.removed
    assert "sha256:new" not in mgr.docker.removed
    assert "sha256:old" not in mgr.index


def test_unlabelled_image_never_removed(mgr):
    mgr.limits["docker_ssd_cap_gb"] = 1
    mgr.docker.images = {"untracked:latest": image_info("untracked:latest", "sha256:u", 5e9)}
    with pytest.raises(SsdCapError, match="ssd-cap"):
        mgr.ensure(IMG)
    assert "sha256:u" not in mgr.docker.removed
    assert "untracked:latest" in mgr.docker.images
    assert ID in mgr.docker.removed  # the new image is rolled back


def test_stopped_labelled_container_evicted_first(mgr):
    mgr.limits["docker_ssd_cap_gb"] = 1
    mgr.docker.df = 1.5e9
    mgr.docker.containers = {"c1": "smallbench"}

    def rm(cid):
        del mgr.docker.containers[cid]
        mgr.docker.df = 0.5e9

    mgr.docker.rm_container = rm
    mgr.ensure(IMG)
    assert mgr.docker.containers == {}


def test_archive_save_once_and_index(mgr):
    mgr.ensure(IMG)
    a1 = mgr.save_archive(ID)
    a2 = mgr.save_archive(ID)
    assert a1 == a2
    assert len(mgr.docker.saved) == 1
    f = mgr.archive_dir / f"{ID}.tar.zst"
    assert a1["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
    assert a1["bytes"] == f.stat().st_size
    assert mgr.index[ID]["archive"]["file"] == f.name


def test_archive_free_margin(mgr):
    mgr.ensure(IMG)
    est = mgr.index[ID]["size_bytes"]
    mgr._disk_free = lambda: est + mgr.limits["archive_free_margin_gb"] * 1e9 - 1
    with pytest.raises(ArchiveError, match="free-margin"):
        mgr.save_archive(ID)
    assert not list(mgr.archive_dir.glob("*.tar.zst"))


def test_archive_cap(mgr):
    mgr.ensure(IMG)
    mgr.limits["archive_cap_gb"] = 0.0001  # below the image's uncompressed size
    with pytest.raises(ArchiveError, match="archive-cap"):
        mgr.save_archive(ID)


def test_no_archive_write_when_not_mounted(mgr):
    mgr.ensure(IMG)
    mgr._mounted = lambda: False
    with pytest.raises(ArchiveError, match="not-mounted"):
        mgr.save_archive(ID)
    assert mgr.docker.saved == []
    assert not list(mgr.archive_dir.glob("*.tar.zst"))


def _archived(mgr):
    mgr.ensure(IMG)
    mgr.save_archive(ID)
    mgr.docker.images = {}  # image no longer local
    mgr.docker.pulled = []


def test_load_from_archive_verifies_sha_and_id(mgr):
    _archived(mgr)
    entry = mgr.ensure(IMG, expected_id=ID)
    assert entry["image_id"] == ID
    assert mgr.docker.pulled == []  # loaded, not pulled
    assert len(mgr.docker.loaded) == 1


def test_corrupt_archive_deleted_and_repulled(mgr):
    _archived(mgr)
    f = mgr.archive_dir / f"{ID}.tar.zst"
    f.write_bytes(b"corrupted")
    entry = mgr.ensure(IMG, expected_id=ID)
    assert entry["image_id"] == ID
    assert len(mgr.docker.pulled) == 1  # re-pulled
    assert (
        entry["archive"] is None
        or entry["archive"]["sha256"] != hashlib.sha256(b"corrupted").hexdigest()
    )


def test_wrong_loaded_id_deleted_and_repulled(mgr):
    _archived(mgr)
    mgr.docker.load_id = "sha256:wrong"
    entry = mgr.ensure(IMG, expected_id=ID)
    assert len(mgr.docker.pulled) == 1
    assert entry["image_id"] == ID  # the pull must match the recorded id


def test_load_from_archive_enforces_ssd_cap(mgr):
    # F-1: a load puts the image on the SSD, so it must enforce the cap too.
    mgr.limits["docker_ssd_cap_gb"] = 1.5
    _archived(mgr)  # IMG archived, no local images
    old = image_info("old:latest", "sha256:old", 1e9)
    mgr.docker.images["old:latest"] = old
    mgr._save_index(
        {
            **mgr.index,
            "sha256:old": {
                "name": "old:latest",
                "image_id": "sha256:old",
                "size_bytes": 1e9,
                "registry_digest": DIGEST,
                "last_used": "2026-01-01T00:00:00+00:00",
                "archive": {"file": "sha256:old.tar.zst", "sha256": "x", "bytes": 1},
            },
        }
    )
    entry = mgr.ensure(IMG, expected_id=ID)  # load IMG -> 2 GB > 1.5 GB -> evict LRU old
    assert entry["image_id"] == ID
    assert mgr.docker.pulled == []  # loaded, not pulled
    assert "sha256:old" in mgr.docker.removed  # the LRU image is evicted
    assert ID not in mgr.docker.removed  # the loaded image stays
    assert "sha256:old" in mgr.index  # evicted archived entry preserved, not orphaned
    assert mgr.index["sha256:old"]["archive"] is not None


def test_load_from_archive_ssd_cap_stop(mgr):
    # F-1: if the cap cannot be kept, the load stops with ssd-cap and rolls back.
    mgr.limits["docker_ssd_cap_gb"] = 1
    _archived(mgr)
    mgr.docker.images = {"untracked:latest": image_info("untracked:latest", "sha256:u", 5e9)}
    with pytest.raises(SsdCapError, match="ssd-cap"):
        mgr.ensure(IMG, expected_id=ID)
    assert "sha256:u" not in mgr.docker.removed  # unlabelled never touched
    assert ID in mgr.docker.removed  # the loaded image is rolled back
    assert mgr.index[ID]["archive"] is not None  # the archive record survives


def test_pull_id_mismatch_rejected(mgr):
    # no archive entry: the pull path must match the recorded id
    with pytest.raises(DockerError, match="recorded"):
        mgr.ensure(IMG, expected_id="sha256:other")
    assert ID in mgr.docker.removed


def test_status_line_format(mgr):
    mgr.ensure(IMG)
    mgr.save_archive(ID)
    line = mgr.status()
    assert re.fullmatch(r"IMAGES ssd_gb=[0-9.]+ archive_gb=[0-9.]+ archived=[0-9]+", line)
    assert line.endswith("archived=1")


def test_index_persisted_as_json(mgr):
    mgr.ensure(IMG)
    data = json.loads(mgr.index_path.read_text())
    assert data[ID]["registry_digest"] == DIGEST
    assert data[ID]["name"] == IMG


# -- E-022 rule 4: the storage gate before every pull and load --------------


def test_storage_gate_blocks_pull(mgr):
    mgr._storage_gate = lambda: ["root fs free 1.0 GB < 10 GB"]
    with pytest.raises(StorageError, match="root fs"):
        mgr.ensure(IMG)
    assert mgr.docker.pulled == []
    assert mgr.docker.loaded == []


def test_storage_gate_blocks_archive_load(mgr):
    _archived(mgr)  # archived with the passing gate
    mgr._storage_gate = lambda: ["/mnt/data free 5.0 GB < 20 GB"]
    with pytest.raises(StorageError, match="/mnt/data"):
        mgr.ensure(IMG, expected_id=ID)
    assert mgr.docker.loaded == []
    assert mgr.docker.pulled == []


def test_storage_gate_blocks_repull_after_corrupt_archive(mgr):
    _archived(mgr)
    (mgr.archive_dir / f"{ID}.tar.zst").write_bytes(b"corrupted")
    mgr._storage_gate = lambda: ["containerd store not on the /mnt/data device"]
    with pytest.raises(StorageError, match="containerd"):
        mgr.ensure(IMG, expected_id=ID)
    assert mgr.docker.pulled == []  # the delete-and-repull path is gated too


def test_local_image_hit_does_not_need_the_gate(mgr):
    mgr.ensure(IMG)  # pulled with the passing gate
    mgr._storage_gate = lambda: ["root fs free 1.0 GB < 10 GB"]
    entry = mgr.ensure(IMG)  # local hit: no pull or load happens (rule 4 wording)
    assert entry["image_id"] == ID
    assert len(mgr.docker.pulled) == 1
