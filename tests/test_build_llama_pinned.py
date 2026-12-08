"""scripts/build-llama-pinned.sh tests (--dry-run only; nothing is cloned or built)."""

from __future__ import annotations

import os
import re
import subprocess

import pytest

from conftest import REPO

BUILD = REPO / "scripts/build-llama-pinned.sh"
STEP0 = REPO / "scripts/build-llama.sh"
TAG = "b99999999"


@pytest.fixture
def ref(tmp_path):
    """A fake reference clone with an origin; also serves as the third_party root override."""
    repo = tmp_path / "llama.cpp"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(
        ["git", "-C", str(repo), "remote", "add", "origin", "https://example.invalid/llama.cpp"],
        check=True,
    )
    return repo


def dry(tmp_path, ref, *args):
    env = {**os.environ, "SMALLPC_LLAMA_TP": str(tmp_path), "SMALLPC_LLAMA_REF": str(ref)}
    return subprocess.run(
        [str(BUILD), *args, "--dry-run"], capture_output=True, text=True, env=env, timeout=30
    )


def script_list(script, name):
    text = script.read_text()
    match = re.search(rf"{name}=\((.*?)\)", text, re.S)
    assert match, f"{name} not found in {script}"
    return match.group(1).split()


def test_cmake_flags_and_targets_are_step0s():
    assert script_list(BUILD, "CMAKE_FLAGS") == script_list(STEP0, "CMAKE_FLAGS")
    assert script_list(BUILD, "TARGETS") == script_list(STEP0, "TARGETS")


def test_dry_run_prints_the_clone_checkout_build_and_paths(tmp_path, ref):
    r = dry(tmp_path, ref, TAG)
    assert r.returncode == 0, r.stderr
    out = r.stdout
    target = f"{tmp_path}/llama.cpp-{TAG}"
    assert "+ git clone --reference" in out and "--dissociate" in out
    assert "https://example.invalid/llama.cpp" in out
    assert f"checkout --detach refs/tags/{TAG}" in out
    for flag in script_list(STEP0, "CMAKE_FLAGS"):
        assert flag in out, flag
    assert "--target llama-server llama-bench llama-cli -j 6" in out
    assert target in out
    assert f"data/env/step2/build-info-{TAG}.json" in out
    assert not (REPO / f"data/env/step2/build-info-{TAG}.json").exists()


def test_dry_run_scout_names_its_own_tree_and_info(tmp_path, ref):
    r = dry(tmp_path, ref, "b13000", "--scout")
    assert r.returncode == 0, r.stderr
    assert f"{tmp_path}/llama.cpp-scout-b13000" in r.stdout
    assert "data/env/step2/build-info-scout-b13000.json" in r.stdout


def test_dry_run_writes_nothing_to_the_reference_or_step0_info(tmp_path, ref):
    before = sorted(p.name for p in ref.iterdir())
    r = dry(tmp_path, ref, TAG)
    assert r.returncode == 0, r.stderr
    assert sorted(p.name for p in ref.iterdir()) == before
    assert not re.search(r"data/env/build-info\.json", r.stdout)
    exact_ref = re.escape(str(ref)) + r"(?![-\w])"
    for line in r.stdout.splitlines():
        if re.search(exact_ref, line):
            assert line.startswith("+ git clone") and "--reference" in line, line


def test_malformed_tag_is_refused(tmp_path, ref):
    r = dry(tmp_path, ref, "b12x")
    assert r.returncode != 0 and "must match ^b[0-9]+$" in r.stderr


def test_tag_below_b12969_is_refused(tmp_path, ref):
    r = dry(tmp_path, ref, "b12968")
    assert r.returncode != 0 and "at least b12969" in r.stderr


def test_existing_target_is_refused(tmp_path, ref):
    (tmp_path / f"llama.cpp-{TAG}").mkdir()
    r = dry(tmp_path, ref, TAG)
    assert r.returncode != 0 and "target already exists" in r.stderr
