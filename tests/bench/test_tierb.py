"""T-208 S4: Tier B generation — mutator, R31 checks, state, job limits and resume."""

from __future__ import annotations

import fcntl
import json
import os
import random
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from smallbench.tierb import checks, job, mutate

STATUS_RE = (
    r"^TIERB (NOT-STARTED|RUNNING|STOPPED|COMPLETE) processed=\d+ validated=\d+ "
    r"rejected=\d+ reason=[A-Za-z0-9_-]+$"
)
LIMITS = {
    "image_max_gb": 10,
    "docker_ssd_cap_gb": 40,
    "archive_cap_gb": 400,
    "archive_free_margin_gb": 20,
}
SRC = '''"""Mod."""


def add(a, b):
    """Add two numbers."""
    if a > 0:
        return a + b
    return a - b


class Scale:
    def apply(self, x, factor=2):
        y = x * factor
        return y
'''


# -- fixtures ----------------------------------------------------------------


def summary(statuses: dict[str, str]) -> str:
    lines = ["================== short test summary info =================="]
    lines += [f"{status} {name}" for name, status in statuses.items()]
    lines += ["================== 1 failed, 1 passed in 0.10s =================="]
    return "\n".join(lines) + "\n"


def write_main(
    tmp: Path,
    tasks: dict[str, list[dict]],
    records: list[dict] | None = None,
    images: dict[str, str] | None = None,
) -> Path:
    """A minimal main checkout with sets, admission records, images and hub tasks."""
    main = tmp / "main"
    (main / "data/bench/sets").mkdir(parents=True)
    for kind, rows in tasks.items():
        (main / f"data/bench/sets/{kind}.json").write_text(json.dumps({"tasks": rows}))
    (main / "data/bench/admission").mkdir(parents=True)
    lines = (
        records
        if records is not None
        else [
            {
                "task": row["id"],
                "repository": row["repository"],
                "verdict": "admitted",
                "set": kind,
                "licence": row["licence"],
                "checks": {"g": {"pass": True, "expected": f"base-{row['id']}", "head": ""}},
            }
            for kind, rows in tasks.items()
            for row in rows
        ]
    )
    (main / "data/bench/admission/records.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in lines)
    )
    (main / "data/bench/images").mkdir(parents=True)
    index = {
        row["image_id"]: {"name": f"img-{row['id']}"}
        for rows in tasks.values()
        for row in rows
        if images is None or row["id"] in images
    }
    (main / "data/bench/images/index.json").write_text(json.dumps(index))
    for rows in tasks.values():
        for row in rows:
            hub = main / "data/bench/cache/hub" / row["id"] / "tests"
            hub.mkdir(parents=True)
            (hub / "test.sh").write_text(
                'for root in /opt/conda; do [ -d "$root/envs/testbed/bin" ] && '
                'export PATH="$root/envs/testbed/bin:$PATH"; done\n'
                "pytest --no-header -rA -p no:cacheprovider tests/test_one.py -v || true\n"
            )
            (hub / "config.json").write_text(
                json.dumps({"patch": "--- a/pkg/mod.py\n+++ b/pkg/mod.py\n"})
            )
    return main


def repo_row(task: str, repo: str, licence: str = "MIT", image: str | None = None) -> dict:
    return {
        "id": task,
        "repository": repo,
        "image_id": image or f"sha256:{task}",
        "licence": licence,
    }


def make_tree(tmp: Path) -> Path:
    tree = tmp / "tree"
    (tree / "pkg").mkdir(parents=True, exist_ok=True)
    (tree / "tests").mkdir(exist_ok=True)
    (tree / "pkg/mod.py").write_text(SRC)
    (tree / "tests/test_one.py").write_text("import pkg.mod\n")
    if not (tree / ".git").exists():
        subprocess.run(["git", "init", "-q", str(tree)], check=True)
    return tree


class FakeRunner:
    """A container runner: pytest output and git results are scripted."""

    def __init__(
        self,
        suites: list[dict[str, str]],
        *,
        head: str = "head1",
        counts: str = "1",
        reflog: str = "",
        pycache: str = "0",
        fsck: str = "",
        sha_match: bool = False,
        scan_hits: list[str] | None = None,
        base_present: bool = False,
        version: str = "0.2.1-rc.5",
        tree: Path | None = None,
        fail_rc: dict[str, int] | None = None,
    ):
        self.suites = list(suites)
        self.head = head
        self.counts = counts
        self.reflog = reflog
        self.pycache = pycache
        self.fsck = fsck
        self.sha_match = sha_match
        self.scan_hits = scan_hits or []
        self.base_present = base_present
        self.version = version
        self.tree = tree
        self.fail_rc = fail_rc or {}
        self.calls: list[str] = []
        self.started: list[tuple[str, tuple]] = []
        self.copied: list[tuple[str, str]] = []
        self.stopped: list[str] = []

    def start(self, image, mounts=(), label="smallbench.tierb-job"):
        cid = f"c{len(self.started)}"
        self.started.append((image, mounts))
        return cid

    def exec(self, cid, cmd):
        self.calls.append(cmd)
        for marker, rc in self.fail_rc.items():
            if marker in cmd:
                return rc, ""
        if "pytest " in cmd and "timeout" in cmd:
            return 124 if not self.suites else 0, summary(self.suites.pop(0)) if self.suites else ""
        if "maxdepth 3" in cmd:
            return 0, "/testbed\n"
        if "rev-parse HEAD" in cmd:
            return 0, self.head + "\n"
        if "status --porcelain" in cmd:
            return 0, ""
        if "rev-list --all --count" in cmd:
            return 0, self.counts + "\n"
        if "cat-file -e" in cmd:
            return (0, "") if self.base_present else (1, "")
        if cmd.rstrip().endswith("reflog"):
            return 0, self.reflog
        if "stash list" in cmd:
            return 0, ""
        if "test ! -e" in cmd:
            return 0, ""
        if "fsck --unreachable" in cmd:
            return 0, self.fsck
        if "symbolic-ref --short HEAD" in cmd:
            return 0, "tierb-root\n"
        if "for-each-ref" in cmd:
            return 0, "refs/heads/tierb-root\n"
        if "name __pycache__" in cmd:
            return 0, self.pycache + "\n"
        if "sha256sum" in cmd:
            return (0 if self.sha_match else 1), ""
        if "smallbench-scan-blocks.py" in cmd:
            return (1 if self.scan_hits else 0), "".join(p + "\n" for p in self.scan_hits)
        if "bin.js --version" in cmd:
            return 0, self.version + "\n"
        return 0, ""

    def cp_to(self, cid, src, dst):
        self.copied.append((str(src), dst))

    def cp_from(self, cid, remote, dest):
        if self.tree is not None:
            shutil.copytree(self.tree, dest, dirs_exist_ok=True)

    def read_file(self, cid, remote):
        return ""

    def stop(self, cid):
        self.stopped.append(cid)


class FakeHeartbeat:
    def start(self):
        return self

    def stop(self):
        pass


class FakeDocker:
    def __init__(self):
        self.committed: list[tuple[str, str]] = []
        self.images = {}

    def run_detached(self, image):
        return "buildcid"

    def cp(self, src, dst):
        pass

    def exec(self, cid, cmd):
        return 0, "built-head\n"

    def commit(self, cid, name, workdir):
        self.committed.append((name, workdir))
        self.images["sha256:built"] = {"Id": "sha256:built", "Size": 1_000_000_000}
        return "sha256:built"

    def inspect(self, ref):
        return self.images.get(ref)

    def rm_force(self, cid):
        pass

    def save(self, name, dest):
        dest.write_bytes(b"zipped")

    def rmi(self, ref):
        self.images.pop(ref, None)


def make_mgr(tmp: Path, docker=None):
    from smallbench.images.tierb import TierbImageManager

    archive = tmp / "archive"
    archive.mkdir(exist_ok=True)
    return TierbImageManager(
        tmp / "job" / "index.json",
        docker=docker or FakeDocker(),
        root=tmp / "main",
        archive_dir=archive,
        limits=LIMITS,
        mounted=lambda: True,
        disk_free=lambda: 10**12,
    )


def prep_for(tmp: Path, repo: job.Repo, runner: FakeRunner) -> dict:
    tree = make_tree(tmp)
    return {
        "repo": repo,
        "image": repo.image,
        "repo_dir": "/testbed",
        "tree": tree,
        "paths": ["tests/test_one.py"],
        "env": "testbed",
        "prefix": [],
        "patch": "",
        "files": ["pkg/mod.py"],
        "passing": {"tests/test_one.py::test_ok", "tests/test_one.py::test_a"},
        "statuses": {
            "tests/test_one.py::test_ok": "PASSED",
            "tests/test_one.py::test_a": "PASSED",
        },
        "index": 0,
    }


def candidate(kind="operator_swap", line=5) -> mutate.Mutation:
    ms = list(mutate.candidates(SRC, "pkg/mod.py"))
    pick = next(m for m in ms if m.kind == kind)
    return pick


def built_entry(size: int = 1_000_000_000, archive=True) -> dict:
    return {
        "image_id": "sha256:built",
        "name": "smallbench/tierb:x",
        "size_bytes": size,
        "head": "head1",
        "archive": {"file": "x.tar.zst", "sha256": "abc", "bytes": 3} if archive else None,
    }


# -- the mutator -------------------------------------------------------------


def test_every_kind_mutates_and_the_fix_reverses_it():
    kinds = {m.kind for m in mutate.candidates(SRC, "pkg/mod.py")}
    assert {
        "operator_swap",
        "off_by_one",
        "removed_condition",
        "wrong_default",
        "removed_statement",
    } <= kinds
    for mutation in mutate.candidates(SRC, "pkg/mod.py"):
        compile(mutation.mutated, mutation.file, "exec")
        assert mutation.mutated != mutation.original
        assert mutation.patch.startswith("--- a/pkg/mod.py")
        assert mutation.fix_patch.startswith("--- a/pkg/mod.py")
        assert mutation.blocks
        # the reverse patch restores the original file
        restored = _apply_unified(mutation.fix_patch, mutation.mutated)
        assert restored == mutation.original


def _apply_unified(patch: str, before: str) -> str:
    """Apply a one-file unified diff produced by difflib (test helper)."""
    source = before.splitlines(keepends=True)
    out: list[str] = []
    pos = 0
    lines = patch.splitlines(keepends=True)
    i = 0
    while i < len(lines):
        line = lines[i]
        m = re.match(r"@@ -(\d+)(?:,\d+)? \+(\d+)(?:,\d+)? @@", line)
        if not m:
            i += 1
            continue
        start = int(m.group(1)) - 1
        out.extend(source[pos:start])
        pos = start
        i += 1
        while i < len(lines) and not lines[i].startswith("@@"):
            body = lines[i]
            if body.startswith(" "):
                out.append(source[pos])
                pos += 1
            elif body.startswith("-"):
                pos += 1
            elif body.startswith("+"):
                out.append(body[1:])
            i += 1
    out.extend(source[pos:])
    return "".join(out)


def test_docs_files_are_not_mutation_targets(tmp_path):
    tree = make_tree(tmp_path)
    (tree / "docs").mkdir()
    (tree / "docs/conf.py").write_text("x = 1\n")
    patch = "+++ b/docs/conf.py\n+++ b/pkg/mod.py\n"
    files = mutate.locator_files(tree, [], patch)
    assert files == ["pkg/mod.py"]


def test_hint_files_and_imports_order_the_targets(tmp_path):
    tree = make_tree(tmp_path)
    patch = "--- a/pkg/mod.py\n+++ b/pkg/mod.py\n@@ -1 +1 @@\n-x\n+y\n"
    files = mutate.locator_files(tree, ["tests/test_one.py"], patch)
    assert files[0] == "pkg/mod.py"


# -- R31 checks on a built image --------------------------------------------


def run_built(tmp_path, runner, expected_failing=None, expected_passing=None, entry=None):
    repo = job.Repo("r/r", "r__r-1", "sha256:i", "img", "base-1", "MIT", tmp_path)
    prep = prep_for(tmp_path, repo, runner)
    return job.check_built(
        prep,
        candidate(),
        entry or built_entry(),
        expected_failing or {"tests/test_one.py::test_a"},
        expected_passing or ["tests/test_one.py::test_ok"],
        "built",
        main=tmp_path / "main",
        root=tmp_path / "job",
        runner=runner,
        sleep=lambda s: None,
        busy=lambda: None,
    )


GOOD_BUG = {"tests/test_one.py::test_a": "FAILED", "tests/test_one.py::test_ok": "PASSED"}
GOOD_FIX = {"tests/test_one.py::test_a": "PASSED", "tests/test_one.py::test_ok": "PASSED"}


def test_r31_passes_a_good_candidate(tmp_path):
    result = run_built(tmp_path, FakeRunner([GOOD_BUG] * 3 + [GOOD_FIX] * 3))
    assert job._all_pass(result), result


def test_r31_a_rejects_when_the_bug_does_not_fail_the_tests(tmp_path):
    result = run_built(tmp_path, FakeRunner([GOOD_FIX] * 3 + [GOOD_FIX] * 3))
    assert not result["a"]["pass"]


def test_r31_b_rejects_when_the_fix_does_not_restore_the_tests(tmp_path):
    result = run_built(tmp_path, FakeRunner([GOOD_BUG] * 3 + [GOOD_BUG] * 3))
    assert not result["b"]["pass"]


def test_r31_c_rejects_unstable_reruns(tmp_path):
    other = {"tests/test_one.py::test_a": "FAILED", "tests/test_one.py::test_ok": "FAILED"}
    result = run_built(tmp_path, FakeRunner([GOOD_BUG, other, GOOD_BUG] + [GOOD_FIX] * 3))
    assert not result["c"]["pass"]


def test_r31_e_rejects_a_wrong_dsh_version(tmp_path):
    result = run_built(tmp_path, FakeRunner([GOOD_BUG] * 3 + [GOOD_FIX] * 3, version="9.9.9"))
    assert not result["e"]["pass"]


def test_r31_f_rejects_an_oversized_or_unarchived_image(tmp_path):
    suites = [GOOD_BUG] * 3 + [GOOD_FIX] * 3
    assert not run_built(tmp_path, FakeRunner(suites), entry=built_entry(size=11_000_000_000))["f"][
        "pass"
    ]
    assert not run_built(tmp_path, FakeRunner(suites), entry=built_entry(archive=False))["f"][
        "pass"
    ]


def test_r31_g_rejects_wrong_head_or_dirty_tree(tmp_path):
    runner = FakeRunner([GOOD_BUG] * 3 + [GOOD_FIX] * 3, head="other")
    assert not run_built(tmp_path, runner)["g"]["pass"]


@pytest.mark.parametrize(
    "why", ["branch", "tag", "remote-tracking-ref", "parent-commit", "base-object"]
)
def test_r31_h_rejects_a_reachable_original_commit(tmp_path, why):
    kwargs = {"base_present": True} if why == "base-object" else {"counts": "2"}
    runner = FakeRunner([GOOD_BUG] * 3 + [GOOD_FIX] * 3, **kwargs)
    result = run_built(tmp_path, runner)
    assert not job._all_pass(result["h"]), why


@pytest.mark.parametrize("key", ["reflog", "pycache"])
def test_r31_h_rejects_reflog_and_pycache(tmp_path, key):
    values = {"reflog": "abc HEAD@{0}: commit: base\n", "pycache": "1"}
    runner = FakeRunner([GOOD_BUG] * 3 + [GOOD_FIX] * 3, **{key: values[key]})
    result = run_built(tmp_path, runner)
    assert not job._all_pass(result["h"])


def test_r31_h_rejects_an_equal_copy_and_restored_blocks(tmp_path):
    runner = FakeRunner([GOOD_BUG] * 3 + [GOOD_FIX] * 3, sha_match=True)
    assert not run_built(tmp_path, runner)["h"]["equal-file"]["pass"]
    runner = FakeRunner([GOOD_BUG] * 3 + [GOOD_FIX] * 3, scan_hits=["/usr/lib/pkg/mod.py"])
    assert not run_built(tmp_path, runner)["h"]["restored-blocks"]["pass"]


def test_block_scan_finds_copies_in_site_packages_and_build(tmp_path):
    repo = tmp_path / "repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "pkg/mod.py").write_text("MUTATED\n")
    block = mutate.restored_blocks(SRC, 5, 9)[0]
    for copy in (repo / "site-packages/pkg/mod.py", repo / "build/lib/pkg/mod.py"):
        copy.parent.mkdir(parents=True)
        copy.write_text(SRC)
    (repo / "build/other.txt").write_text("nothing to see\n")
    tracked = {str(repo / "pkg/mod.py")}
    hits = checks.scan_blocks.scan_blocks([block], str(repo), tracked=tracked, root=str(tmp_path))
    assert hits
    assert all("site-packages" in hit or "build/lib" in hit for hit in hits)


# -- test commands and summaries --------------------------------------------


def test_test_paths_and_env_come_from_the_task_command():
    script = "pytest --no-header -rA -p no:cacheprovider tests/a.py tests/b.py -v || true\n"
    assert checks.test_paths(script) == ["tests/a.py", "tests/b.py"]
    assert checks.env_name("export PATH=/opt/conda/envs/pandas/bin:$PATH") == "pandas"
    assert checks.test_paths("no tests here") == []
    uv = "uv run pytest --no-header tests/x.py -v || true\n"
    assert checks.test_paths(uv) == ["tests/x.py"]
    assert checks.pytest_prefix(uv) == ["uv", "run"]


def test_suite_command_is_bounded_and_niced():
    cmd = checks.suite_cmd("/testbed", ["tests/a.py"], "testbed")
    assert "timeout 600" in cmd
    assert "nice -n 10" in cmd
    assert checks.SUITE_TIMEOUT_S == 600


def test_run_suite_reports_a_timeout():
    runner = FakeRunner([], fail_rc={"pytest ": 124})
    result = job.run_suite(runner, "c0", "/testbed", ["tests/a.py"], None)
    assert result["timeout"] is True


def test_summary_parsing_and_traceback_trimming():
    output = (
        "=================== FAILURES ===================\n"
        "pkg/mod.py:12: in add\n"  # a frame in the changed file: removed
        "E   AssertionError: wrong\n"
        "tests/test_one.py:3: in test_a\n"
        "================== short test summary info ===================\n"
        "FAILED tests/test_one.py::test_a - AssertionError: wrong\n"
        "PASSED tests/test_one.py::test_ok\n"
    )
    statuses = checks.parse_summary(output)
    assert statuses == {
        "tests/test_one.py::test_a": "FAILED",
        "tests/test_one.py::test_ok": "PASSED",
    }
    trimmed = checks.assertion_output(output, ["pkg/mod.py"])
    assert "pkg/mod.py:12" not in trimmed
    assert "tests/test_one.py:3" in trimmed
    assert "AssertionError: wrong" in trimmed


# -- GPU work and the waiting rule ------------------------------------------


def test_gpu_busy_sees_the_lock_the_flag_and_ignores_an_expired_flag(tmp_path):
    main = tmp_path / "main"
    (main / ".locks").mkdir(parents=True)
    lock = main / ".locks/gpu.lock"
    with lock.open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        assert job.gpu_busy(main, procs=lambda p: False) == "gpu-lock"
        fcntl.flock(held, fcntl.LOCK_UN)
    flag = main / "data/bench/cache/gpu-busy"
    flag.parent.mkdir(parents=True)
    flag.write_text("2999-01-01T00:00:00Z\n")
    assert job.gpu_busy(main, procs=lambda p: False) == "gpu-busy"
    flag.write_text("2000-01-01T00:00:00Z\n")
    assert job.gpu_busy(main, procs=lambda p: False) is None
    assert job.gpu_busy(main, procs=lambda p: p == "llama-server") == "llama-server"


def test_wait_for_idle_sleeps_until_everything_is_gone(tmp_path):
    main = tmp_path / "main"
    main.mkdir()
    reasons = iter(["gpu-lock", "gpu-busy", None])
    slept = []
    job.wait_for_idle(main, tmp_path, sleep=slept.append, busy=lambda: next(reasons))
    assert slept == [30, 30]


def test_job_uses_the_shared_locks_and_index_of_the_main_checkout(tmp_path):
    main = tmp_path / "main"
    main.mkdir()
    mgr = make_mgr(tmp_path)
    assert mgr.lock_path == main / ".locks/docker-images.lock"
    assert mgr.index_path == tmp_path / "job/index.json"
    mgr.lock_path.parent.mkdir(parents=True)
    with mgr.lock_path.open("a") as held:
        fcntl.flock(held, fcntl.LOCK_EX)
        with mgr.lock_path.open("a") as probe, pytest.raises(BlockingIOError):
            fcntl.flock(probe, fcntl.LOCK_EX | fcntl.LOCK_NB)


def test_main_checkout_is_found_from_a_code_copy(tmp_path):
    main = tmp_path / "main"
    (main / "code").mkdir(parents=True)
    subprocess.run(["git", "init", "-q", str(main)], check=True)
    cwd = os.getcwd()
    try:
        os.chdir(main / "code")
        assert job.main_checkout() == main
    finally:
        os.chdir(cwd)


def test_wait_for_idle_runs_before_every_suite(tmp_path, monkeypatch):
    calls = []
    runner = FakeRunner(
        [GOOD_BUG] * 3 + [GOOD_FIX] * 3 + [GOOD_BUG] * 3 + [GOOD_FIX] * 3, head="built-head"
    )
    original = runner.exec

    def exec_and_note(cid, cmd):
        if "pytest " in cmd:
            calls.append("suite")
        return original(cid, cmd)

    runner.exec = exec_and_note
    probes = iter(["gpu-lock", None, "gpu-lock", None, "gpu-lock", None])

    def busy():
        calls.append("probe")
        return next(probes, None)

    repo = job.Repo("r/r", "r__r-1", "sha256:i", "img", "base-1", "MIT", tmp_path)
    prep = prep_for(tmp_path, repo, runner)
    job.run_candidate(
        prep,
        candidate(),
        main=tmp_path / "main",
        root=tmp_path / "job2",
        runner=runner,
        mgr=make_mgr(tmp_path),
        sleep=lambda s: None,
        busy=busy,
    )
    # every suite is preceded by a probe
    assert calls.count("suite") >= 6
    for i, call in enumerate(calls):
        if call == "suite":
            assert "probe" in calls[:i]


# -- status ------------------------------------------------------------------


@pytest.mark.parametrize(
    ("state", "reason"),
    [
        ("RUNNING", "running"),
        ("STOPPED", "too-few"),
        ("STOPPED", "end-of-repos"),
        ("COMPLETE", "target"),
        ("COMPLETE", "candidate-limit"),
    ],
)
def test_status_line_format(tmp_path, state, reason):
    root = tmp_path / "job"
    job.write_status(root, state, 4, 2, 2, reason)
    (root / "heartbeat.txt").write_text(job.now_utc().isoformat())
    line = job.status(root)
    assert re.match(STATUS_RE, line), line
    assert line.startswith(f"TIERB {state} ")
    assert line.endswith(f"reason={reason}")


def test_status_lines(tmp_path):
    root = tmp_path / "job"
    root.mkdir()
    assert job.status(root) == "TIERB NOT-STARTED processed=0 validated=0 rejected=0 reason=none"
    job.write_status(root, "RUNNING", 3, 1, 2, "running")
    (root / "heartbeat.txt").write_text(job.now_utc().isoformat())
    assert re.match(STATUS_RE, job.status(root))
    assert job.status(root).startswith("TIERB RUNNING")
    (root / "pid.txt").write_text("999999")
    (root / "heartbeat.txt").write_text("2000-01-01T00:00:00+00:00")
    assert job.status(root).startswith("TIERB STOPPED")
    assert job.status(root).endswith("reason=stale")
    job.write_status(root, "COMPLETE", 20, 20, 0, "target")
    assert job.status(root) == "TIERB COMPLETE processed=20 validated=20 rejected=0 reason=target"
    (root / "status.txt").write_text("nonsense\n")
    assert job.status(root).endswith("reason=bad-status-file")


# -- repository selection ----------------------------------------------------


def test_seed_order_licence_dedup_and_newest_record(tmp_path):
    rows = {
        "dev": [
            repo_row("a-1", "a/a"),
            repo_row("b-1", "b/b", licence="GPL-3.0"),
        ],
        "milestone": [
            repo_row("a-2", "a/a"),
            repo_row("c-1", "c/c", licence="Apache-2.0"),
            repo_row("d-1", "d/d"),
        ],
    }
    records = [
        {
            "task": "a-1",
            "repository": "a/a",
            "verdict": "admitted",
            "set": "dev",
            "licence": "MIT",
            "checks": {"g": {"pass": True, "expected": "old", "head": ""}},
        },
        {
            "task": "a-2",
            "repository": "a/a",
            "verdict": "admitted",
            "set": "milestone",
            "licence": "MIT",
            "checks": {"g": {"pass": True, "expected": "old2", "head": ""}},
        },
        {
            "task": "d-1",
            "repository": "d/d",
            "verdict": "admitted",
            "set": "milestone",
            "licence": "MIT",
            "checks": {"g": {"pass": True, "expected": "d-old", "head": ""}},
        },
        {
            "task": "a-1",
            "repository": "a/a",
            "verdict": "admitted",
            "set": "dev",
            "licence": "MIT",
            "checks": {"g": {"pass": True, "expected": "new", "head": ""}},
        },
    ]
    main = write_main(tmp_path, rows, records=records, images={"a-1": True, "d-1": True})
    repos = job.load_repos(main)
    assert {r.task for r in repos} == {"a-1", "d-1"}
    assert next(r for r in repos if r.task == "a-1").base_commit == "new"
    expected = ["a-1", "d-1"]
    random.Random(job.SEED).shuffle(expected)
    assert [r.task for r in repos] == expected


# -- the job loop ------------------------------------------------------------


def fake_record(repo: job.Repo, label: str, index: int, status: str = "validated") -> dict:
    return {
        "candidate": label,
        "task": repo.task,
        "repository": repo.repository,
        "kind": "operator_swap",
        "file": "pkg/mod.py",
        "function": "add",
        "status": status,
        "reason": status,
        "time": "x",
    }


def one_repo() -> job.Repo:
    return job.Repo("a/a", "a__a-1", "sha256:a", "img-a", "base-a", "MIT", Path("/hub"))


def fake_run(tmp_path, monkeypatch, repo, *, limit=10, pre_records=None, status="validated"):
    root = tmp_path / "job"
    root.mkdir()
    if pre_records:
        root.joinpath("records.jsonl").write_text(
            "".join(json.dumps(r) + "\n" for r in pre_records)
        )
    prep = {"tree": tmp_path / "tree", "files": ["pkg/mod.py"]}

    def fake_prepare(*args, **kwargs):
        return prep

    def fake_candidates(tree, files):
        for i in range(limit):
            yield mutate.Mutation(
                kind="operator_swap",
                file="pkg/mod.py",
                function="add",
                line=i,
                original=SRC,
                mutated=SRC,
                patch="",
                blocks=(),
            )

    seen = []

    def fake_candidate(prep_, cand, **kwargs):
        seen.append(cand.line)
        return fake_record(repo, job.candidate_id(repo, cand.line), cand.line, status)

    monkeypatch.setattr(job, "prepare", fake_prepare)
    monkeypatch.setattr(mutate, "repo_candidates", fake_candidates)
    monkeypatch.setattr(job, "run_candidate", fake_candidate)
    job.run(
        root,
        main=tmp_path / "main",
        runner=object(),
        mgr=object(),
        repos=[repo],
        busy=lambda: None,
        sleep=lambda s: None,
        heartbeat=FakeHeartbeat(),
    )
    return root, seen


def test_repository_limit_is_two_validated(tmp_path, monkeypatch):
    root, seen = fake_run(tmp_path, monkeypatch, one_repo(), limit=10)
    assert len(seen) == job.PER_REPO_VALIDATED
    records = job.read_records(root)
    assert len(records) == 2
    assert all(r["status"] == "validated" for r in records)


def test_resume_skips_processed_candidates(tmp_path, monkeypatch):
    repo = one_repo()
    pre = [fake_record(repo, job.candidate_id(repo, 0), 0, status="rejected")]
    root, seen = fake_run(tmp_path, monkeypatch, repo, limit=4, pre_records=pre)
    assert 0 not in seen
    assert len(job.read_records(root)) == 1 + len(seen)


def test_candidate_limit_stops_with_too_few(tmp_path, monkeypatch):
    repo = one_repo()
    monkeypatch.setattr(job, "PER_REPO_ATTEMPTS", 200)
    root, seen = fake_run(tmp_path, monkeypatch, repo, limit=160, status="rejected")
    assert job.CANDIDATE_LIMIT == 160
    assert len(seen) == 160
    line = job.status(root)
    assert line.startswith("TIERB STOPPED")
    assert "reason=too-few" in line


def test_job_writes_only_inside_its_directory(tmp_path, monkeypatch):
    repo = one_repo()
    main = write_main(tmp_path, {"dev": [repo_row("a-1", "a/a")]})
    before = {p: p.read_bytes() for p in main.rglob("*") if p.is_file()}
    root = tmp_path / "job"
    root.mkdir()
    prep = {"tree": tmp_path / "tree", "files": ["pkg/mod.py"]}
    monkeypatch.setattr(job, "prepare", lambda *a, **k: prep)
    monkeypatch.setattr(
        mutate,
        "repo_candidates",
        lambda tree, files: iter(
            [mutate.Mutation("operator_swap", "pkg/mod.py", "add", 1, SRC, SRC, "", ())]
        ),
    )
    monkeypatch.setattr(
        job, "run_candidate", lambda p, c, **k: fake_record(repo, job.candidate_id(repo, 0), 0)
    )
    job.run(
        root,
        main=main,
        runner=object(),
        mgr=object(),
        repos=[repo],
        busy=lambda: None,
        sleep=lambda s: None,
        heartbeat=FakeHeartbeat(),
    )
    after = {p: p.read_bytes() for p in main.rglob("*") if p.is_file()}
    assert after == before
    assert (root / "status.txt").is_file()
    assert (root / "records.jsonl").is_file()
    assert (root / "pid.txt").is_file()


# -- E-043: baseline rule, sub-check reasons and the extended limit ----------


BASELINE_OK = {
    "tests/test_one.py::test_ok": "PASSED",
    "tests/test_one.py::test_a": "PASSED",
    "tests/test_one.py::test_old": "FAILED",
}
BUG_BREAKS_A = {
    "tests/test_one.py::test_a": "FAILED",
    "tests/test_one.py::test_ok": "PASSED",
    "tests/test_one.py::test_old": "FAILED",
}
FIX_RESTORES_A = {
    "tests/test_one.py::test_a": "PASSED",
    "tests/test_one.py::test_ok": "PASSED",
    "tests/test_one.py::test_old": "FAILED",
}


def prep_with_baseline(tmp_path, runner):
    repo = job.Repo("r/r", "r__r-1", "sha256:i", "img", "base-1", "MIT", tmp_path)
    prep = prep_for(tmp_path, repo, runner)
    prep["statuses"] = dict(BASELINE_OK)
    prep["passing"] = {"tests/test_one.py::test_ok", "tests/test_one.py::test_a"}
    return prep


def run_candidate_for_test(tmp_path, runner, prep):
    return job.run_candidate(
        prep,
        candidate(),
        main=tmp_path / "main",
        root=tmp_path / "job2",
        runner=runner,
        mgr=make_mgr(tmp_path),
        sleep=lambda s: None,
        busy=lambda: None,
    )


def test_baseline_failing_test_is_left_out_and_recorded(tmp_path):
    suites = [BUG_BREAKS_A] * 3 + [FIX_RESTORES_A] * 3
    suites += [BUG_BREAKS_A] * 3 + [FIX_RESTORES_A] * 3
    runner = FakeRunner(suites, head="built-head")
    record = run_candidate_for_test(tmp_path, runner, prep_with_baseline(tmp_path, runner))
    assert record["status"] == "validated"
    assert record["fail_to_pass"] == ["tests/test_one.py::test_a"]
    assert record["pass_to_pass"] == ["tests/test_one.py::test_ok"]
    assert record["baseline_failing"] == ["tests/test_one.py::test_old"]


def test_only_baseline_failing_breakage_is_no_failing_tests(tmp_path):
    repo = job.Repo("r/r", "r__r-1", "sha256:i", "img", "base-1", "MIT", tmp_path)
    bug = {"tests/test_one.py::test_ok": "PASSED", "tests/test_one.py::test_old": "FAILED"}
    runner = FakeRunner([bug] * 3, head="built-head")
    prep = prep_for(tmp_path, repo, runner)
    prep["statuses"] = bug
    prep["passing"] = {"tests/test_one.py::test_ok"}
    record = run_candidate_for_test(tmp_path, runner, prep)
    assert record["status"] == "rejected"
    assert record["reason"] == "no-failing-tests"
    assert record["baseline_failing"] == ["tests/test_one.py::test_old"]


@pytest.mark.parametrize(
    ("letter", "kwargs"),
    [("e", {"version": "9.9.9"}), ("h", {"counts": "2"})],
)
def test_r31_rejection_carries_its_sub_check_letter(tmp_path, letter, kwargs):
    suites = [BUG_BREAKS_A] * 3 + [FIX_RESTORES_A] * 3
    suites += [BUG_BREAKS_A] * 3 + [FIX_RESTORES_A] * 3
    runner = FakeRunner(suites, head="built-head", **kwargs)
    record = run_candidate_for_test(tmp_path, runner, prep_with_baseline(tmp_path, runner))
    assert record["status"] == "rejected"
    assert record["reason"] == "r31-failed-" + letter


def test_resume_after_60_continues_with_the_61st(tmp_path, monkeypatch):
    repo = one_repo()
    pre = [fake_record(repo, job.candidate_id(repo, i), i, status="rejected") for i in range(60)]
    monkeypatch.setattr(job, "PER_REPO_ATTEMPTS", 200)
    root, seen = fake_run(tmp_path, monkeypatch, repo, limit=70, pre_records=pre, status="rejected")
    assert seen == list(range(60, 70))


def test_complete_at_20_validated(tmp_path, monkeypatch):
    monkeypatch.setattr(job, "PER_REPO_VALIDATED", 100)
    monkeypatch.setattr(job, "PER_REPO_ATTEMPTS", 200)
    root, seen = fake_run(tmp_path, monkeypatch, one_repo(), limit=30, status="validated")
    assert len(seen) == 20
    assert job.status(root) == "TIERB COMPLETE processed=20 validated=20 rejected=0 reason=target"
