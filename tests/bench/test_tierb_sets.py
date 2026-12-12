"""T-248: the Tier B set manifest (``tierb sets`` / ``tierb verify``) on fixtures."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from smallbench.sets import list_sha256
from smallbench.step2 import loader
from smallbench.step2.criteria import check_b9
from smallbench.tierb import sets as tierb_sets

CHECKS = "abcdefghi"


def _record(
    task: str,
    source: str,
    image: str,
    *,
    verdict: str = "admitted",
    repository: str = "org/repo",
    licence: str = "MIT",
) -> dict:
    return {
        "task": task,
        "source_task": source,
        "repository": repository,
        "verdict": verdict,
        "image_id": image,
        "licence": licence,
        "checks": {c: {"pass": True} for c in CHECKS},
    }


@pytest.fixture
def tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A minimal main checkout; REPO_ROOT is redirected so nothing real is touched."""
    monkeypatch.setattr(tierb_sets, "REPO_ROOT", tmp_path)
    (tmp_path / "data/bench/admission").mkdir(parents=True)
    (tmp_path / "data/bench/images").mkdir(parents=True)
    (tmp_path / "data/bench/sets").mkdir(parents=True)
    (tmp_path / "data/bench/tierb").mkdir(parents=True)
    return tmp_path


def _paths(root: Path) -> dict[str, Path]:
    return {
        "records": root / "data/bench/admission/tierb-records.jsonl",
        "sets": root / "data/bench/sets/tierb.json",
        "images": root / "data/bench/images/index.json",
        "tasks": root / "data/bench/tierb",
    }


def _write_records(path: Path, records: list[dict]) -> None:
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


def _write_tasks(root: Path, records: list[dict]) -> None:
    for r in records:
        directory = root / "data/bench/tierb" / r["task"]
        directory.mkdir(parents=True)
        for name in tierb_sets.TASK_FILES:
            (directory / name).write_text("x\n", encoding="utf-8")


def _write_index(path: Path, records: list[dict]) -> None:
    index = {r["image_id"]: {"name": f"img-{r['task']}"} for r in records}
    path.write_text(json.dumps(index), encoding="utf-8")


def _setup(root: Path, records: list[dict]) -> dict[str, Path]:
    p = _paths(root)
    _write_records(p["records"], records)
    _write_tasks(root, records)
    _write_index(p["images"], records)
    return p


def _verify(p: dict[str, Path]) -> list[str]:
    return tierb_sets.verify(p["sets"], p["records"], p["images"], p["tasks"])


def test_sets_then_verify_passes(tree: Path):
    records = [
        _record("src-000", "src", "sha256:one", repository="org/one"),
        _record("src2-001", "src2", "sha256:two", repository="org/two"),
    ]
    p = _setup(tree, records)

    manifest = tierb_sets.write(p["records"], p["sets"])

    assert manifest["records"] == tierb_sets.RECORDS_KEY
    assert manifest["records_file"] == tierb_sets.RECORDS_KEY
    assert [t["id"] for t in manifest["tasks"]] == ["src-000", "src2-001"]
    assert manifest["tasks"][0] == {
        "id": "src-000",
        "repository": "org/one",
        "image_id": "sha256:one",
        "licence": "MIT",
        "source_task": "src",
    }
    assert manifest["sha256"] == list_sha256(manifest["tasks"])
    assert _verify(p) == []


def test_sets_refuses_when_nothing_is_admitted(tree: Path):
    p = _setup(tree, [_record("src-000", "src", "sha256:one", verdict="rejected")])

    with pytest.raises(ValueError, match="no Tier B task is admitted"):
        tierb_sets.write(p["records"], p["sets"])
    assert not p["sets"].exists()


def test_verify_rejects_a_wrong_sha256(tree: Path):
    p = _setup(tree, [_record("src-000", "src", "sha256:one")])
    manifest = tierb_sets.write(p["records"], p["sets"])
    manifest["sha256"] = "0" * 64
    p["sets"].write_text(json.dumps(manifest), encoding="utf-8")

    assert any("sha256 does not match the tasks list" in x for x in _verify(p))


def test_verify_rejects_a_missing_key(tree: Path):
    p = _setup(tree, [_record("src-000", "src", "sha256:one")])
    manifest = tierb_sets.write(p["records"], p["sets"])
    del manifest["records_file"]
    p["sets"].write_text(json.dumps(manifest), encoding="utf-8")

    assert any("want exactly the keys" in x for x in _verify(p))


def test_verify_rejects_a_missing_records_key(tree: Path):
    p = _setup(tree, [_record("src-000", "src", "sha256:one")])
    manifest = tierb_sets.write(p["records"], p["sets"])
    del manifest["records"]
    p["sets"].write_text(json.dumps(manifest), encoding="utf-8")

    assert any("want exactly the keys" in x for x in _verify(p))


def test_a_set_written_by_sets_drives_load_campaign_task(tree: Path):
    hub = tree / "hub"
    (hub / "tests").mkdir(parents=True)
    (hub / "tests/config.json").write_text(json.dumps({"problem_statement": "bug"}))
    (hub / "task.toml").write_text("[verifier]\ntimeout_sec = 30\n")
    record = _record("src-000", "src", "sha256:one")
    record.update(image="tierimg", hub_dir=str(hub))
    p = _setup(tree, [record])

    tierb_sets.write(p["records"], p["sets"])

    task = loader.load_campaign_task("s2-tierb", "src-000", tree, hub=lambda *a: hub)
    assert task.id == "src-000"
    assert task.image == "tierimg"
    assert task.problem == "bug"


def test_verify_rejects_a_listed_task_whose_newest_record_is_a_rejection(tree: Path):
    p = _setup(tree, [_record("src-000", "src", "sha256:one")])
    tierb_sets.write(p["records"], p["sets"])
    _write_records(
        p["records"],
        [
            _record("src-000", "src", "sha256:one"),
            _record("src-000", "src", "sha256:one", verdict="rejected"),
        ],
    )

    assert "src-000: newest record is not an admission" in _verify(p)


def test_verify_rejects_a_missing_per_task_file(tree: Path):
    p = _setup(tree, [_record("src-000", "src", "sha256:one")])
    tierb_sets.write(p["records"], p["sets"])
    (p["tasks"] / "src-000" / "bug.patch").unlink()

    assert any("missing data/bench/tierb/src-000/bug.patch" in x for x in _verify(p))


def test_verify_rejects_an_image_missing_from_the_index(tree: Path):
    p = _setup(tree, [_record("src-000", "src", "sha256:one")])
    tierb_sets.write(p["records"], p["sets"])
    p["images"].write_text("{}", encoding="utf-8")

    assert any("is not in the image index" in x for x in _verify(p))


def test_verify_rejects_a_repeated_id(tree: Path):
    p = _setup(tree, [_record("src-000", "src", "sha256:one")])
    manifest = tierb_sets.write(p["records"], p["sets"])
    manifest["tasks"].append(dict(manifest["tasks"][0]))
    manifest["sha256"] = list_sha256(manifest["tasks"])
    p["sets"].write_text(json.dumps(manifest), encoding="utf-8")

    assert "src-000: listed more than once" in _verify(p)


def test_verify_rejects_an_admitted_task_missing_from_the_list(tree: Path):
    first = _record("src-000", "src", "sha256:one")
    p = _setup(tree, [first])
    tierb_sets.write(p["records"], p["sets"])
    second = _record("src2-001", "src2", "sha256:two")
    _write_tasks(tree, [second])
    _write_index(p["images"], [first, second])
    _write_records(p["records"], [first, second])

    assert "src2-001: admitted record is missing from the list" in _verify(p)


def test_criteria_reads_a_set_written_by_sets(tree: Path):
    p = _setup(tree, [_record("src-000", "src", "sha256:one")])
    tierb_sets.write(p["records"], p["sets"])
    (tree / "data/bench/sets/milestone.json").write_text(
        json.dumps({"tasks": [{"id": "tier-a", "repository": "org/a"}]}), encoding="utf-8"
    )
    (tree / "data/bench/admission/records.jsonl").write_text(
        json.dumps(
            {
                "task": "tier-a",
                "verdict": "admitted",
                "checks": {c: {"pass": True} for c in "abcdefg"},
            }
        )
        + "\n",
        encoding="utf-8",
    )

    passed, reason = check_b9("s2-measured", tree, tree)

    assert passed, reason
    assert "1 Tier A and 1 Tier B tasks admitted" in reason
