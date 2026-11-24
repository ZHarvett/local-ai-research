"""T-110 S2: the D12 set manifests — write, verify, and the failure cases."""

from __future__ import annotations

import json

import pytest

from smallbench import sets
from smallbench.cli import main

CANDS = [
    {"id": "a__one-1", "repository": "a/one"},
    {"id": "a__one-2", "repository": "a/one"},
    {"id": "a__one-3", "repository": "a/one"},
    {"id": "b__two-1", "repository": "b/two"},
    {"id": "b__two-2", "repository": "b/two"},
    {"id": "c__three-1", "repository": "c/three"},
    {"id": "d__four-1", "repository": "d/four"},
    {"id": "e__five-1", "repository": "e/five"},
    {"id": "f__six-1", "repository": "f/six"},
    {"id": "g__seven-1", "repository": "g/seven"},
]
ASSIGN = {
    "a__one-1": "dev",
    "a__one-2": "dev",
    "a__one-3": "milestone",  # dev repository limit (2) reached
    "b__two-1": "milestone",
    "b__two-2": "milestone",
    "c__three-1": "milestone",
    "d__four-1": "dev",
}


def record(tid: str, verdict: str = "admitted", set_name: str | None = None) -> dict:
    repo = next(c["repository"] for c in CANDS if c["id"] == tid)
    return {
        "task": tid,
        "repository": repo,
        "verdict": verdict,
        "set": set_name,
        "image_id": f"sha256:{tid}",
        "licence": "MIT",
    }


@pytest.fixture
def bench(tmp_path):
    cpath = tmp_path / "candidates.json"
    cpath.write_text(json.dumps(CANDS))
    rpath = tmp_path / "records.jsonl"
    rows = [record(t, set_name=s) for t, s in ASSIGN.items()] + [record("e__five-1", "rejected")]
    rpath.write_text("".join(json.dumps(r) + "\n" for r in rows))
    return cpath, rpath, tmp_path / "sets"


def test_write_builds_the_three_manifests_in_candidate_order(bench):
    cpath, rpath, out = bench
    paths = sets.write_sets(cpath, rpath, out)
    dev = json.loads(paths["dev"].read_text())
    mile = json.loads(paths["milestone"].read_text())
    res = json.loads(paths["reserved"].read_text())
    assert [t["id"] for t in dev["tasks"]] == ["a__one-1", "a__one-2", "d__four-1"]
    assert [t["id"] for t in mile["tasks"]] == ["a__one-3", "b__two-1", "b__two-2", "c__three-1"]
    assert [t["id"] for t in res["tasks"]] == ["f__six-1", "g__seven-1"]  # never processed
    assert all(set(t) == {"id", "repository"} for t in res["tasks"])
    assert all(
        set(t) == {"id", "repository", "image_id", "licence"} for t in dev["tasks"] + mile["tasks"]
    )
    for m in (dev, mile, res):
        assert m["sha256"] == sets.list_sha256(m["tasks"])
    assert sets.verify([paths["dev"], paths["milestone"], paths["reserved"]], rpath, cpath) == []


def test_verify_rejects_a_tampered_sha256(bench):
    cpath, rpath, out = bench
    paths = sets.write_sets(cpath, rpath, out)
    data = json.loads(paths["dev"].read_text())
    data["sha256"] = "0" * 64
    paths["dev"].write_text(json.dumps(data))
    problems = sets.verify([paths["dev"]], rpath, cpath)
    assert any("sha256" in p for p in problems)


def test_verify_rejects_overlap_between_sets(bench):
    cpath, rpath, out = bench
    paths = sets.write_sets(cpath, rpath, out)
    mile = json.loads(paths["milestone"].read_text())
    mile["tasks"].append(dict(mile["tasks"][0], id="a__one-1"))
    mile["sha256"] = sets.list_sha256(mile["tasks"])
    paths["milestone"].write_text(json.dumps(mile))
    problems = sets.verify([paths["dev"], paths["milestone"]], rpath, cpath)
    assert any("in both" in p for p in problems)


def test_verify_rejects_repository_limit_breaks(bench):
    cpath, rpath, out = bench
    paths = sets.write_sets(cpath, rpath, out)
    dev = json.loads(paths["dev"].read_text())
    dev["tasks"].append(
        {"id": "a__one-3", "repository": "a/one", "image_id": "sha256:a__one-3", "licence": "MIT"}
    )
    dev["sha256"] = sets.list_sha256(dev["tasks"])
    paths["dev"].write_text(json.dumps(dev))
    problems = sets.verify([paths["dev"]], rpath, cpath)
    assert any("limit 2" in p for p in problems)


def test_verify_rejects_inconsistency_with_the_admission_records(bench):
    cpath, rpath, out = bench
    paths = sets.write_sets(cpath, rpath, out)
    dev = json.loads(paths["dev"].read_text())
    dev["tasks"][0]["image_id"] = "sha256:wrong"
    dev["sha256"] = sets.list_sha256(dev["tasks"])
    paths["dev"].write_text(json.dumps(dev))
    problems = sets.verify([paths["dev"]], rpath, cpath)
    assert any("image_id differs" in p for p in problems)
    # an admitted record missing from its manifest
    dev["tasks"] = dev["tasks"][1:]
    dev["sha256"] = sets.list_sha256(dev["tasks"])
    paths["dev"].write_text(json.dumps(dev))
    problems = sets.verify([paths["dev"]], rpath, cpath)
    assert any("missing from the manifest" in p for p in problems)


def test_verify_rejects_a_processed_reserved_task_and_bad_order(bench):
    cpath, rpath, out = bench
    paths = sets.write_sets(cpath, rpath, out)
    res = json.loads(paths["reserved"].read_text())
    res["tasks"][0]["id"] = "e__five-1"  # rejected, but processed
    res["sha256"] = sets.list_sha256(res["tasks"])
    paths["reserved"].write_text(json.dumps(res))
    assert any("was processed" in p for p in sets.verify([paths["reserved"]], rpath, cpath))
    mile = json.loads(paths["milestone"].read_text())
    mile["tasks"] = mile["tasks"][::-1]
    mile["sha256"] = sets.list_sha256(mile["tasks"])
    paths["milestone"].write_text(json.dumps(mile))
    assert any("candidate order" in p for p in sets.verify([paths["milestone"]], rpath, cpath))


def test_verify_rejects_malformed_tasks(bench):
    cpath, rpath, out = bench
    paths = sets.write_sets(cpath, rpath, out)
    res = json.loads(paths["reserved"].read_text())
    res["tasks"][0]["licence"] = "MIT"  # reserved holds id and repository only
    res["sha256"] = sets.list_sha256(res["tasks"])
    paths["reserved"].write_text(json.dumps(res))
    assert any("exactly" in p for p in sets.verify([paths["reserved"]], rpath, cpath))


def test_cli_write_and_verify(bench, capsys):
    cpath, rpath, out = bench
    assert (
        main(
            [
                "sets",
                "write",
                "--candidates",
                str(cpath),
                "--records",
                str(rpath),
                "--out",
                str(out),
            ]
        )
        == 0
    )
    assert "SETS dev=3 milestone=4 reserved=2" in capsys.readouterr().out
    files = [str(out / f"{k}.json") for k in ("dev", "milestone", "reserved")]
    assert (
        main(["sets", "verify", *files, "--records", str(rpath), "--candidates", str(cpath)]) == 0
    )
    data = json.loads((out / "dev.json").read_text())
    data["sha256"] = "0" * 64
    (out / "dev.json").write_text(json.dumps(data))
    assert (
        main(["sets", "verify", *files, "--records", str(rpath), "--candidates", str(cpath)]) == 1
    )
