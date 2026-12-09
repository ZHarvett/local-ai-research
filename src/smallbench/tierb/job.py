"""The Tier B generation job (T-208 S2, D25, D35).

`smallbench tierb run` works through the dev and milestone repositories in the
order of a shuffle with the public seed 20261208. For each repository it loads
the admitted image, lists the task's passing tests with the task's own pytest
command, tries one AST mutation at a time in functions those tests reach, keeps a
candidate when between 1 and 50 baseline-passing tests fail identically in 3
reruns and the
reference fix restores them, builds the image (single orphan commit, no other
ref, no unmutated copy), saves it to the archive and runs R31 on the built image.
It stops at 20 validated candidates or 160 processed (E-043).

All state is under the absolute job directory in the main checkout (gitignored,
D35). The job holds no kit lock, runs its tests in containers labelled
smallbench.tierb-job, bounds every test run and image operation to 10 minutes,
and sleeps whenever the GPU lock, an unexpired GPU-busy flag, llama-server, an
effortctl proxy or a series session is present.
"""

from __future__ import annotations

import contextlib
import json
import os
import random
import re
import shutil
import subprocess
import tempfile
import threading
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ..images.manager import DockerError, SsdCapError, StorageError
from ..images.tierb import LABEL, BoundedDocker, TierbImageManager, build_tierb
from . import checks, mutate

JOB_DIR = Path("/mnt/data/local-ai-research/data/bench/cache/tierb-job")
SEED = 20261208
TARGET_VALIDATED = 20
CANDIDATE_LIMIT = 160  # E-043: was 60
PER_REPO_VALIDATED = 2
PER_REPO_ATTEMPTS = 8
DSH_VERSION = "0.2.1-rc.5"
OP_TIMEOUT_S = 600
STALE_SECONDS = 600
GPU_PATTERNS = ("llama-server", "effortctl", "smallbench step2 series run")
PERMISSIVE = {
    "MIT",
    "BSD-2-Clause",
    "BSD-3-Clause",
    "Apache-2.0",
    "ISC",
    "Unlicense",
    "0BSD",
    "Zlib",
    "PSF-2.0",
}
STATUS_RE = re.compile(
    r"^TIERB (NOT-STARTED|RUNNING|STOPPED|COMPLETE) processed=(\d+) validated=(\d+) "
    r"rejected=(\d+) reason=(\S+)$"
)


class ContainerTimeout(Exception):
    """A container command hit the 10-minute limit."""


class StopJob(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def now_utc() -> datetime:
    return datetime.now(UTC)


def main_checkout() -> Path:
    """Rule 4: the parent of the absolute git-common-dir, from anywhere in the checkout."""
    p = subprocess.run(
        ["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
        capture_output=True,
        text=True,
        check=True,
    )
    return Path(p.stdout.strip()).parent


# -- state -------------------------------------------------------------------


def _write_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def status_line(state: str, processed: int, validated: int, rejected: int, reason: str) -> str:
    return (
        f"TIERB {state} processed={processed} validated={validated} "
        f"rejected={rejected} reason={reason}"
    )


def write_status(
    root: Path, state: str, processed: int, validated: int, rejected: int, reason: str
) -> str:
    line = status_line(state, processed, validated, rejected, reason)
    _write_atomic(root / "status.txt", line + "\n")
    return line


class Heartbeat:
    """Writes the current UTC time every 60 seconds, also while the job sleeps."""

    def __init__(self, path: Path, interval: float = 60.0):
        self.path = path
        self.interval = interval
        self._stop = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def beat(self) -> None:
        _write_atomic(self.path, now_utc().isoformat(timespec="seconds") + "\n")

    def _run(self) -> None:
        while not self._stop.wait(self.interval):
            self.beat()

    def start(self) -> Heartbeat:
        self.beat()
        self._thread.start()
        return self

    def stop(self) -> None:
        self._stop.set()


def heartbeat_age(root: Path, now: datetime | None = None) -> float | None:
    path = root / "heartbeat.txt"
    try:
        stamp = path.read_text(encoding="utf-8").strip()
    except OSError:
        return None
    try:
        seen = datetime.fromisoformat(stamp)
    except ValueError:
        return None
    if seen.tzinfo is None:
        seen = seen.replace(tzinfo=UTC)
    return ((now or now_utc()) - seen).total_seconds()


def _job_alive(pid_file: Path) -> bool:
    try:
        pid = int(pid_file.read_text(encoding="utf-8").strip())
    except (OSError, ValueError):
        return False
    try:
        os.kill(pid, 0)
        cmdline = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return False
    return b"smallbench" in cmdline and b"tierb" in cmdline


def status(root: Path = JOB_DIR, now: datetime | None = None) -> str:
    """The one status line; stale RUNNING is reported as STOPPED reason=stale."""
    path = root / "status.txt"
    try:
        line = path.read_text(encoding="utf-8").strip()
    except OSError:
        return status_line("NOT-STARTED", 0, 0, 0, "none")
    m = STATUS_RE.match(line)
    if not m:
        return status_line("STOPPED", 0, 0, 0, "bad-status-file")
    state, processed, validated, rejected, reason = m.groups()
    age = heartbeat_age(root, now)
    stale = age is None or age > STALE_SECONDS
    if state == "RUNNING" and stale and not _job_alive(root / "pid.txt"):
        return status_line("STOPPED", int(processed), int(validated), int(rejected), "stale")
    return line


def read_records(root: Path) -> list[dict]:
    path = root / "records.jsonl"
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def append_record(root: Path, record: dict) -> None:
    path = root / "records.jsonl"
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")
        f.flush()
        os.fsync(f.fileno())


def log(root: Path, message: str) -> None:
    stamp = now_utc().isoformat(timespec="seconds")
    line = f"{stamp} {message}"
    print(line, flush=True)
    root.mkdir(parents=True, exist_ok=True)
    with (root / "job.log").open("a", encoding="utf-8") as f:
        f.write(line + "\n")


# -- GPU work ----------------------------------------------------------------


def gpu_busy(main: Path, now: datetime | None = None, procs=None) -> str | None:
    """Why the job must sleep, or None. D35's lock, flag and process checks."""
    import fcntl

    lock = main / ".locks" / "gpu.lock"
    lock.parent.mkdir(parents=True, exist_ok=True)
    with lock.open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return "gpu-lock"
        finally:
            fcntl.flock(f, fcntl.LOCK_UN)
    flag = main / "data" / "bench" / "cache" / "gpu-busy"
    try:
        expiry = datetime.fromisoformat(
            flag.read_text(encoding="utf-8").strip().replace("Z", "+00:00")
        )
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=UTC)
        if expiry > (now or now_utc()):
            return "gpu-busy"
    except (OSError, ValueError):
        pass
    probe = procs or (
        lambda pattern: (
            subprocess.run(["pgrep", "-f", pattern], capture_output=True).returncode == 0
        )
    )
    for pattern in GPU_PATTERNS:
        if probe(pattern):
            return pattern
    return None


def wait_for_idle(main: Path, root: Path, sleep=time.sleep, busy=None) -> None:
    probe = busy or (lambda: gpu_busy(main))
    while reason := probe():
        log(root, f"asleep ({reason})")
        sleep(30)


# -- repositories ------------------------------------------------------------


@dataclass(frozen=True)
class Repo:
    repository: str
    task: str
    image_id: str
    image: str
    base_commit: str
    licence: str
    hub: Path


def latest_records(records: list[dict]) -> dict[str, dict]:
    """The newest record per task (append-only file order)."""
    return {r["task"]: r for r in records}


def load_repos(main: Path) -> list[Repo]:
    """Eligible repositories in the seed-20261208 order; one task each."""
    records = latest_records(
        [
            json.loads(line)
            for line in (main / "data/bench/admission/records.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if line
        ]
    )
    index = json.loads((main / "data/bench/images/index.json").read_text(encoding="utf-8"))
    repos: list[Repo] = []
    seen: set[str] = set()
    for name in ("dev", "milestone"):
        manifest = json.loads((main / f"data/bench/sets/{name}.json").read_text(encoding="utf-8"))
        for task in manifest["tasks"]:
            if task["repository"] in seen or task["licence"] not in PERMISSIVE:
                continue
            record = records.get(task["id"])
            image = index.get(task["image_id"], {}).get("name")
            hub = main / "data/bench/cache/hub" / task["id"]
            if record is None or not image or not (hub / "tests/test.sh").is_file():
                continue
            head = record.get("checks", {}).get("g", {})
            base = head.get("expected") or head.get("head")
            if not base:
                continue
            seen.add(task["repository"])
            repos.append(
                Repo(
                    repository=task["repository"],
                    task=task["id"],
                    image_id=task["image_id"],
                    image=image,
                    base_commit=base,
                    licence=task["licence"],
                    hub=hub,
                )
            )
    random.Random(SEED).shuffle(repos)
    return repos


# -- containers --------------------------------------------------------------


class Runner:
    """Docker containers for one job; tests replace it with a fake."""

    def __init__(self, docker: BoundedDocker, timeout: float = OP_TIMEOUT_S):
        self.docker = docker
        self.timeout = timeout

    def start(self, image: str, mounts=(), label: str = LABEL) -> str:
        args = [
            "run",
            "-d",
            "--network",
            "none",
            "--cpus",
            "2",
            "--cpu-shares",
            "256",
            "--label",
            f"{label}=1",
        ]
        for src, dst in mounts:
            args += ["-v", f"{src}:{dst}:ro"]
        args += [image, "sleep", "infinity"]
        return self.docker._run(args).stdout.strip()

    def exec(self, cid: str, cmd: str) -> tuple[int, str]:
        return self.docker.exec(cid, cmd)

    def cp_to(self, cid: str, src: Path, dst: str) -> None:
        self.docker.cp(str(src), f"{cid}:{dst}")

    def cp_from(self, cid: str, remote: str, dest: Path) -> None:
        self.docker.cp(f"{cid}:{remote}", str(dest))

    def read_file(self, cid: str, remote: str) -> str:
        with tempfile.TemporaryDirectory(prefix="smallbench-tierb-") as td:
            dest = Path(td) / "file"
            self.cp_from(cid, remote, dest)
            return dest.read_text(encoding="utf-8", errors="replace")

    def stop(self, cid: str) -> None:
        self.docker.rm_force(cid)


def _copy_text(runner: Runner, cid: str, dest: str, content: str) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False) as f:
        f.write(content)
        temp = Path(f.name)
    try:
        runner.cp_to(cid, temp, dest)
    finally:
        temp.unlink(missing_ok=True)


# -- one repository ----------------------------------------------------------


def prepare(
    repo: Repo,
    *,
    main: Path,
    root: Path,
    runner: Runner,
    mgr: TierbImageManager,
    sleep=time.sleep,
    busy=None,
) -> dict | None:
    """Load the image, verify the base commit, extract the tree, list passing tests."""
    wait_for_idle(main, root, sleep, busy)
    info = mgr.ensure(repo.image, repo.image_id)
    wait_for_idle(main, root, sleep, busy)
    cid = runner.start(info["name"])
    try:
        repo_dir = checks.find_repo_dir(runner, cid)
        head = runner.exec(cid, f"git -C {repo_dir} rev-parse HEAD")[1].strip()
        if head.splitlines()[-1:] != [repo.base_commit]:
            log(root, f"skip {repo.task}: HEAD {head!r} != base {repo.base_commit}")
            return None
        tree = root / "repos" / repo.task
        if tree.exists():
            shutil.rmtree(tree)
        tree.mkdir(parents=True)
        runner.cp_from(cid, f"{repo_dir}/.", tree)
    finally:
        runner.stop(cid)

    test_sh = (repo.hub / "tests" / "test.sh").read_text(encoding="utf-8")
    paths = [p for p in checks.test_paths(test_sh) if (tree / p).is_file()]
    if not paths:
        log(root, f"skip {repo.task}: no test files of the task's own command exist at base")
        return None
    env = checks.env_name(test_sh)
    prefix = checks.pytest_prefix(test_sh)

    wait_for_idle(main, root, sleep, busy)
    cid = runner.start(info["name"])
    try:
        result = run_suite(runner, cid, repo_dir, paths, env, prefix)
    finally:
        runner.stop(cid)
    if result["timeout"] or not result["passing"]:
        log(root, f"skip {repo.task}: baseline {result['error'] or 'no passing tests'}")
        return None

    patch = ""
    config = repo.hub / "tests" / "config.json"
    if config.is_file():
        with contextlib.suppress(json.JSONDecodeError):
            patch = json.loads(config.read_text(encoding="utf-8")).get("patch", "")
    files = mutate.locator_files(tree, paths, patch)
    if not files:
        files = sorted(
            str(p.relative_to(tree))
            for p in tree.rglob("*.py")
            if not mutate._is_test_path(str(p.relative_to(tree)))
        )[:200]
    if not files:
        log(root, f"skip {repo.task}: no mutation targets")
        return None
    return {
        "repo": repo,
        "image": info["name"],
        "repo_dir": repo_dir,
        "tree": tree,
        "paths": paths,
        "env": env,
        "prefix": prefix,
        "patch": patch,
        "files": files,
        "passing": result["passing"],
        "statuses": result["statuses"],
    }


def run_suite(
    runner: Runner,
    cid: str,
    repo_dir: str,
    paths: list[str],
    env: str | None,
    prefix: list[str] | None = None,
) -> dict:
    try:
        rc, out = runner.exec(cid, checks.suite_cmd(repo_dir, paths, env, prefix))
    except (ContainerTimeout, DockerError) as e:
        return {"timeout": True, "error": str(e), "statuses": {}, "passing": set(), "output": ""}
    statuses = checks.parse_summary(out)
    passing = {name for name, status in statuses.items() if status in checks.PASS_STATUSES}
    error = "" if statuses else ("pytest collection failed" if rc != 0 else "no test results")
    return {
        "timeout": rc == 124,
        "error": error,
        "statuses": statuses,
        "passing": passing,
        "output": out,
    }


# -- one candidate -----------------------------------------------------------


def candidate_id(repo: Repo, index: int) -> str:
    return f"{repo.task}-{index:03d}"


def _suite3(runner, cid, prep) -> list[dict] | None:
    runs = [
        run_suite(runner, cid, prep["repo_dir"], prep["paths"], prep["env"], prep.get("prefix"))
        for _ in range(3)
    ]
    if any(r["timeout"] for r in runs):
        return None
    return runs


def _identical(runs: list[dict]) -> bool:
    fingerprints = {json.dumps(r["statuses"], sort_keys=True) for r in runs}
    return len(fingerprints) == 1


def run_candidate(
    prep: dict,
    cand: mutate.Mutation,
    *,
    main: Path,
    root: Path,
    runner: Runner,
    mgr: TierbImageManager,
    sleep=time.sleep,
    busy=None,
) -> dict:
    """Validate, build, archive and check one candidate; return its record."""
    repo = prep["repo"]
    label = candidate_id(repo, prep["index"])
    baseline_passing = set(prep["passing"])
    baseline_failing = sorted(checks.failing(prep["statuses"]))
    reject = {
        "candidate": label,
        "task": repo.task,
        "repository": repo.repository,
        "kind": cand.kind,
        "file": cand.file,
        "function": cand.function,
        "baseline_failing": baseline_failing,
    }

    def rejected(reason: str) -> dict:
        return {**reject, "status": "rejected", "reason": reason, "time": now_utc().isoformat()}

    # 1. the bug breaks 1..50 tests, identically in 3 reruns
    wait_for_idle(main, root, sleep, busy)
    cid = runner.start(prep["image"])
    try:
        _copy_text(runner, cid, f"{prep['repo_dir']}/{cand.file}", cand.mutated)
        bug_runs = _suite3(runner, cid, prep)
    finally:
        runner.stop(cid)
    if bug_runs is None:
        return rejected("suite-timeout")
    if not _identical(bug_runs):
        return rejected("unstable-bug-runs")
    statuses = bug_runs[0]["statuses"]
    # E-043 (a): only a test passing at baseline can count as broken by the mutation.
    failing = checks.failing(statuses) & baseline_passing
    if not failing:
        return rejected("no-failing-tests")
    if len(failing) > 50:
        return rejected("too-many-failing-tests")

    # 2. the reference fix (the reverse patch) restores them
    wait_for_idle(main, root, sleep, busy)
    cid = runner.start(prep["image"])
    try:
        _copy_text(runner, cid, f"{prep['repo_dir']}/{cand.file}", cand.original)
        fix_runs = _suite3(runner, cid, prep)
    finally:
        runner.stop(cid)
    if fix_runs is None:
        return rejected("suite-timeout-fix")
    if not _identical(fix_runs):
        return rejected("unstable-fix-runs")
    fixed = fix_runs[0]["statuses"]
    broken_fix = [t for t in failing if fixed.get(t) not in checks.PASS_STATUSES]
    if broken_fix:
        return rejected("fix-does-not-restore-tests")
    passing_both = sorted(
        t
        for t, status in statuses.items()
        if status in checks.PASS_STATUSES
        and fixed.get(t) in checks.PASS_STATUSES
        and t in baseline_passing
    )

    # 3. build the image, save it once, then run R31 on it
    name = f"smallbench/tierb:{label}"
    wait_for_idle(main, root, sleep, busy)
    try:
        entry = build_tierb(
            mgr,
            base_image=prep["image"],
            name=name,
            repo_dir=prep["repo_dir"],
            file=cand.file,
            content=cand.mutated,
        )
    except DockerError as e:
        return rejected(f"build-failed: {e}")
    image_id = entry["image_id"]
    try:
        try:
            wait_for_idle(main, root, sleep, busy)
            entry["archive"] = mgr.save_archive(image_id)
            mgr._save_index({**mgr.index, image_id: entry})
        except DockerError as e:
            return rejected(f"archive-failed: {e}")

        checks_result = check_built(
            prep,
            cand,
            entry,
            failing,
            passing_both,
            name,
            main=main,
            root=root,
            runner=runner,
            sleep=sleep,
            busy=busy,
        )
    except DockerError as e:
        return rejected(f"checks-failed: {e}")
    finally:
        try:
            mgr.forget_on_disk(image_id)
        except DockerError as e:
            log(root, f"could not free SSD for {label}: {e}")

    failed_check = _first_failed_check(checks_result)
    if failed_check:
        return rejected(f"r31-failed-{failed_check}")

    failure_output = checks.assertion_output(bug_runs[0]["output"], [cand.file])
    record = {
        **reject,
        "status": "validated",
        "reason": "validated",
        "time": now_utc().isoformat(),
        "image": name,
        "image_id": image_id,
        "head": entry.get("head"),
        "base_commit": repo.base_commit,
        "licence": repo.licence,
        "archive": entry["archive"],
        "fail_to_pass": sorted(failing),
        "pass_to_pass": passing_both,
        "checks": checks_result,
    }
    write_candidate(root, label, cand, record, failure_output)
    return record


def _all_pass(value) -> bool:
    if isinstance(value, dict):
        if "pass" in value:
            return bool(value["pass"])
        return all(_all_pass(v) for v in value.values())
    return True


def _first_failed_check(result: dict) -> str | None:
    """The first failing R31 sub-check, in R31's letter order (E-043)."""
    for letter in ("a", "b", "c", "e", "f", "g", "h"):
        if letter in result and not _all_pass(result[letter]):
            return letter
    return next((key for key, value in result.items() if not _all_pass(value)), None)


def check_built(
    prep: dict,
    cand: mutate.Mutation,
    entry: dict,
    expected_failing: set[str],
    expected_passing: list[str],
    name: str,
    *,
    main: Path,
    root: Path,
    runner: Runner,
    sleep=time.sleep,
    busy=None,
) -> dict:
    """R31 (a) to (c) and (e) to (h) on the built image."""
    result: dict = {}
    wait_for_idle(main, root, sleep, busy)
    cid = runner.start(name)
    try:
        repo_dir = checks.find_repo_dir(runner, cid)
        bug_runs = _suite3(runner, cid, prep)
    finally:
        runner.stop(cid)
    if bug_runs is None:
        return {"a": {"pass": False, "reason": "suite-timeout"}}
    statuses = bug_runs[0]["statuses"]
    result["a"] = {
        "pass": bool(expected_failing)
        and all(statuses.get(t) in checks.FAIL_STATUSES for t in expected_failing)
        and _identical(bug_runs),
        "failing": len(expected_failing),
    }
    result["c"] = {"pass": _identical(bug_runs)}

    wait_for_idle(main, root, sleep, busy)
    cid = runner.start(name)
    try:
        _copy_text(runner, cid, f"{repo_dir}/{cand.file}", cand.original)
        fix_runs = _suite3(runner, cid, prep)
    finally:
        runner.stop(cid)
    if fix_runs is None:
        result["b"] = {"pass": False, "reason": "suite-timeout"}
    else:
        fixed = fix_runs[0]["statuses"]
        result["b"] = {
            "pass": _identical(fix_runs)
            and all(fixed.get(t) in checks.PASS_STATUSES for t in expected_failing)
            and all(fixed.get(t) in checks.PASS_STATUSES for t in expected_passing),
        }
        result["c"]["pass"] = result["c"]["pass"] and _identical(fix_runs)

    wait_for_idle(main, root, sleep, busy)
    cid = runner.start(name)
    try:
        result["g"] = checks.check_head(runner, cid, repo_dir, entry.get("head", ""))
        result["h"] = {
            **checks.check_history(runner, cid, repo_dir, prep["repo"].base_commit),
            **checks.check_copies(
                runner, cid, repo_dir, cand.original.encode("utf-8"), cand.blocks
            ),
        }
    finally:
        runner.stop(cid)

    wait_for_idle(main, root, sleep, busy)
    mounts = (
        (main / "third_party" / "node-runtime", "/opt/node-runtime"),
        (main / "third_party" / "node", "/opt/dsh"),
    )
    result["e2"] = checks.check_dsh(runner, name, mounts, DSH_VERSION)
    result["e"] = result.pop("e2")
    size_gb = entry["size_bytes"] / 1e9
    result["f"] = {
        "pass": size_gb <= 10 and bool(entry.get("archive")),
        "size_gb": round(size_gb, 2),
        "archive": entry.get("archive"),
    }
    return result


def write_candidate(
    root: Path, label: str, cand: mutate.Mutation, record: dict, output: str
) -> None:
    directory = root / "candidates" / label
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "candidate.json").write_text(json.dumps(record, indent=1) + "\n", encoding="utf-8")
    (directory / "bug.patch").write_text(cand.patch, encoding="utf-8")
    (directory / "fix.patch").write_text(cand.fix_patch, encoding="utf-8")
    (directory / "tests.json").write_text(
        json.dumps(
            {
                "fail_to_pass": record["fail_to_pass"],
                "pass_to_pass": record["pass_to_pass"],
            },
            indent=1,
        )
        + "\n",
        encoding="utf-8",
    )
    (directory / "output.txt").write_text(output, encoding="utf-8")


# -- the job -----------------------------------------------------------------


def run(
    root: Path = JOB_DIR,
    *,
    main: Path | None = None,
    runner: Runner | None = None,
    mgr: TierbImageManager | None = None,
    sleep=time.sleep,
    busy=None,
    heartbeat: Heartbeat | None = None,
    repos: list[Repo] | None = None,
) -> str:
    """Run (or resume) the job; return the final status line."""
    main = main or main_checkout()
    root.mkdir(parents=True, exist_ok=True)
    (root / "pid.txt").write_text(str(os.getpid()) + "\n", encoding="utf-8")
    hb = heartbeat or Heartbeat(root / "heartbeat.txt")
    hb.start()
    records = read_records(root)
    if (runner is None) != (mgr is None):
        raise ValueError("run() needs both a runner and an image manager, or neither")
    if runner is None:
        docker = BoundedDocker()
        runner = Runner(docker)
        mgr = TierbImageManager(root / "index.json", docker=docker, root=main)

    processed_ids = {r["candidate"] for r in records}
    validated = sum(1 for r in records if r["status"] == "validated")
    stop_reason = "end-of-repos"
    try:
        log(root, f"start {len(records)} records, {validated} validated")
        write_status(root, "RUNNING", len(records), validated, len(records) - validated, "running")
        repos = repos if repos is not None else load_repos(main)
        for repo in repos:
            if validated >= TARGET_VALIDATED or len(records) >= CANDIDATE_LIMIT:
                break
            mine = [r for r in records if r["repository"] == repo.repository]
            if (
                sum(1 for r in mine if r["status"] == "validated") >= PER_REPO_VALIDATED
                or len(mine) >= PER_REPO_ATTEMPTS
            ):
                continue
            prep = prepare(
                repo, main=main, root=root, runner=runner, mgr=mgr, sleep=sleep, busy=busy
            )
            if prep is None:
                continue
            attempts = len(mine)
            repo_validated = sum(1 for r in mine if r["status"] == "validated")
            try:
                for index, cand in enumerate(mutate.repo_candidates(prep["tree"], prep["files"])):
                    if attempts >= PER_REPO_ATTEMPTS or repo_validated >= PER_REPO_VALIDATED:
                        break
                    label = candidate_id(repo, index)
                    if label in processed_ids:
                        continue
                    if validated >= TARGET_VALIDATED or len(records) >= CANDIDATE_LIMIT:
                        break
                    attempts += 1
                    prep["index"] = index
                    try:
                        record = run_candidate(
                            prep,
                            cand,
                            main=main,
                            root=root,
                            runner=runner,
                            mgr=mgr,
                            sleep=sleep,
                            busy=busy,
                        )
                    except (SsdCapError, StorageError) as e:
                        raise StopJob(str(e) or type(e).__name__) from e
                    except Exception as e:  # one bad candidate must not kill the job
                        record = {
                            "candidate": label,
                            "task": repo.task,
                            "repository": repo.repository,
                            "kind": cand.kind,
                            "file": cand.file,
                            "function": cand.function,
                            "status": "rejected",
                            "reason": f"error: {type(e).__name__}: {e}",
                            "time": now_utc().isoformat(),
                        }
                    append_record(root, record)
                    if record["status"] != "validated":
                        directory = root / "candidates" / label
                        directory.mkdir(parents=True, exist_ok=True)
                        (directory / "candidate.json").write_text(
                            json.dumps(record, indent=1) + "\n", encoding="utf-8"
                        )
                    records.append(record)
                    processed_ids.add(label)
                    if record["status"] == "validated":
                        validated += 1
                        repo_validated += 1
                    log(root, f"{label} {record['status']} {record['reason']}")
                    write_status(
                        root,
                        "RUNNING",
                        len(records),
                        validated,
                        len(records) - validated,
                        "running",
                    )
            finally:
                shutil.rmtree(prep["tree"], ignore_errors=True)
    except StopJob as e:
        stop_reason = e.reason
    except Exception as e:
        log(root, f"stopped: {type(e).__name__}: {e}")
        stop_reason = "error"
    finally:
        hb.stop()
        processed = len(records)
        rejected = processed - validated
        if stop_reason == "end-of-repos":
            if validated >= TARGET_VALIDATED:
                stop_reason = "target"
            elif processed >= CANDIDATE_LIMIT:
                stop_reason = "candidate-limit" if validated >= 10 else "too-few"
        state = "COMPLETE" if stop_reason in ("target", "candidate-limit") else "STOPPED"
        line = write_status(root, state, processed, validated, rejected, stop_reason)
        log(root, line)
    return line
