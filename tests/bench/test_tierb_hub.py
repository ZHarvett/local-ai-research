"""T-249: the per-task Tier B hub (``tierb hub`` / ``tierb hub --check``) on fixtures."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from smallbench.tierb import hub

TASK = "owner__repo-1-000"
SOURCE = "owner__repo-1"

SOURCE_TEST_SH = """#!/bin/bash
set -euo pipefail
if [ -d "$conda_root/envs/testbed/bin" ]; then
    export PATH="$conda_root/envs/testbed/bin:$PATH"
fi
REPO_DIR="$(resolve_repo_dir)"
cd "$REPO_DIR"
git checkout b185d66beb9055b567106e0b90d6d786c62e27b4 tests/a.py tests/b.py
cat > /tmp/test_patch.diff << '__HARBOR_TEST_PATCH__'
diff --git a/tests/a.py b/tests/a.py
__HARBOR_TEST_PATCH__
git apply /tmp/test_patch.diff || true
pytest --no-header -rA --tb=line --color=no -p no:cacheprovider tests/a.py tests/b.py -v || true
"""


@pytest.fixture
def root(tmp_path: Path) -> Path:
    task = tmp_path / "data/bench/tierb" / TASK
    task.mkdir(parents=True)
    (task / "statement.md").write_text("the Tier B statement\n", encoding="utf-8")
    (task / "fail_to_pass.json").write_text(json.dumps(["tests/a.py::t_fail"]), encoding="utf-8")
    (task / "pass_to_pass.json").write_text(
        json.dumps(["tests/a.py::t_pass", "tests/b.py::t_ok"]), encoding="utf-8"
    )
    (task / "source_task.txt").write_text(SOURCE + "\n", encoding="utf-8")
    (task / "fix.patch").write_text("--- a/x\n+++ b/x\n", encoding="utf-8")

    source = tmp_path / "data/bench/cache/hub" / SOURCE
    (source / "tests").mkdir(parents=True)
    (source / "environment").mkdir()
    (source / "solution").mkdir()
    (source / "tests/config.json").write_text(
        json.dumps(
            {
                "problem_statement": "the source statement",
                "FAIL_TO_PASS": ["tests/a.py::source_fail"],
                "PASS_TO_PASS": [],
                "test_patch": "source patch",
                "install_config": {"log_parser": "parse_log_pytest"},
            }
        ),
        encoding="utf-8",
    )
    (source / "tests/test.sh").write_text(SOURCE_TEST_SH, encoding="utf-8")
    (source / "tests/parser.py").write_text("# parser\n", encoding="utf-8")
    (source / "task.toml").write_text("[verifier]\ntimeout_sec = 30\n", encoding="utf-8")
    (source / "environment/Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
    (source / "instruction.md").write_text("source instructions\n", encoding="utf-8")
    (source / "solution/solve.sh").write_text("echo solve\n", encoding="utf-8")
    return tmp_path


def test_generated_config_carries_the_tierb_statement_and_lists(root: Path):
    dest, _ = hub.build(TASK, root)

    config = json.loads((dest / "tests/config.json").read_text(encoding="utf-8"))
    assert config["problem_statement"] == "the Tier B statement\n"
    assert config["FAIL_TO_PASS"] == ["tests/a.py::t_fail"]
    assert config["PASS_TO_PASS"] == ["tests/a.py::t_pass", "tests/b.py::t_ok"]
    assert config["install_config"]["log_parser"] == "parse_log_pytest"


def test_test_script_has_no_checkout_and_no_source_test_patch(root: Path):
    dest, _ = hub.build(TASK, root)

    script = (dest / "tests/test.sh").read_text(encoding="utf-8")
    assert "git checkout" not in script
    assert "test_patch" not in script
    assert "__HARBOR_TEST_PATCH__" not in script
    assert "tests/a.py" in script and "tests/b.py" in script
    assert "envs/$e/bin/pytest" in script
    assert "-q --tb=short -rA -p no:cacheprovider --continue-on-collection-errors" in script


def test_copied_files_equal_the_source_hub_and_nothing_else_is_copied(root: Path):
    dest, _ = hub.build(TASK, root)
    source = root / "data/bench/cache/hub" / SOURCE

    for name in ("tests/parser.py", "task.toml", "environment/Dockerfile"):
        assert (dest / name).read_bytes() == (source / name).read_bytes()
    assert not (dest / "instruction.md").exists()
    assert not (dest / "solution").exists()
    names = sorted(p.relative_to(dest).as_posix() for p in dest.rglob("*") if p.is_file())
    assert names == [
        "environment/Dockerfile",
        "task.toml",
        "tests/config.json",
        "tests/parser.py",
        "tests/test.sh",
    ]


def test_the_hash_is_stable_and_changes_with_the_statement(root: Path):
    _, first = hub.build(TASK, root)
    _, second = hub.build(TASK, root)
    assert first == second

    (root / "data/bench/tierb" / TASK / "statement.md").write_text("another\n", encoding="utf-8")
    _, third = hub.build(TASK, root)
    assert third != first


def test_build_refuses_a_missing_source_hub(root: Path):
    shutil.rmtree(root / "data/bench/cache/hub" / SOURCE)

    with pytest.raises(hub.HubError, match="not local"):
        hub.build(TASK, root)


def test_check_counts_both_rounds(root: Path, monkeypatch: pytest.MonkeyPatch):
    fake = type("T", (), {"image": "img", "image_id": "sha256:x", "eval_timeout": 30})()
    bug = {
        "fail_to_pass": {"tests/a.py::t_fail": "FAILED"},
        "pass_to_pass": {"tests/a.py::t_pass": "PASSED", "tests/b.py::t_ok": "PASSED"},
    }
    fixed = {
        "fail_to_pass": {"tests/a.py::t_fail": "PASSED"},
        "pass_to_pass": {"tests/a.py::t_pass": "PASSED", "tests/b.py::t_ok": "PASSED"},
    }
    seen: list[str | None] = []

    def evaluate(runner, image, h, patch, timeout):
        seen.append(patch)
        return bug

    monkeypatch.setattr(hub, "ensure_image", lambda *a: "img")
    monkeypatch.setattr(hub, "_evaluate", evaluate)
    monkeypatch.setattr(hub, "eval_patch", lambda *a: fixed)

    ok, line = hub.check(TASK, root, runner=object(), load=lambda *a: fake)

    assert ok
    assert line == "TIERB-HUB owner__repo-1-000 bug_fail=1/1 bug_pass=2/2 fix_pass=3/3 verdict=OK"
    assert seen == [None]


def test_check_fails_when_a_fail_to_pass_test_passes_with_the_bug(
    root: Path, monkeypatch: pytest.MonkeyPatch
):
    fake = type("T", (), {"image": "img", "image_id": "sha256:x", "eval_timeout": 30})()
    bug = {
        "fail_to_pass": {"tests/a.py::t_fail": "PASSED"},
        "pass_to_pass": {"tests/a.py::t_pass": "PASSED", "tests/b.py::t_ok": "PASSED"},
    }
    fixed = {
        "fail_to_pass": {"tests/a.py::t_fail": "PASSED"},
        "pass_to_pass": {"tests/a.py::t_pass": "PASSED", "tests/b.py::t_ok": "PASSED"},
    }
    monkeypatch.setattr(hub, "ensure_image", lambda *a: "img")
    monkeypatch.setattr(hub, "_evaluate", lambda *a: bug)
    monkeypatch.setattr(hub, "eval_patch", lambda *a: fixed)

    ok, line = hub.check(TASK, root, runner=object(), load=lambda *a: fake)

    assert not ok
    assert line.endswith("verdict=FAIL")
