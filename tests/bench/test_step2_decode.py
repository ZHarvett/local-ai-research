"""T-255 S1 (E-083): tolerant UTF-8 decoding of container subprocess output on the run path."""

from __future__ import annotations

import ast
import json
import os
import sys
from pathlib import Path

import pytest

from smallbench.admit.checks import ContainerRunner
from smallbench.run.eval import eval_patch
from smallbench.run.harbor import HarborTrial, _docker

REPO = Path(__file__).resolve().parents[2]

# The series run-path files named in docs/recon/step2/E-083-decode-audit.md. Calls the audit
# finds off the series run path in these files stay strict and are listed as exemptions.
RUN_PATH_FILES = (
    "src/smallbench/admit/checks.py",
    "src/smallbench/run/harbor.py",
    "src/smallbench/run/unit.py",
    "src/smallbench/step2/preflight.py",
    "src/smallbench/step2/run.py",
    "src/smallbench/step2/series.py",
    "src/smallbench/step2/server.py",
    "src/smallbench/step2/sessions.py",
    "src/smallbench/step2/watchdog.py",
)
OFF_PATH = {
    ("src/smallbench/admit/checks.py", ("ensure_hub",)),
    ("src/smallbench/run/unit.py", ("Server",)),
}
SUBPROCESS_FUNCS = {"run", "Popen", "call", "check_call", "check_output"}


def _text_mode_without_replace(node: ast.Call) -> bool:
    func = node.func
    name = (
        func.attr
        if isinstance(func, ast.Attribute)
        else func.id
        if isinstance(func, ast.Name)
        else None
    )
    if name not in SUBPROCESS_FUNCS:
        return False
    kws = {kw.arg: kw.value for kw in node.keywords if kw.arg}
    text_mode = (
        any(
            isinstance(kws.get(key), ast.Constant) and kws[key].value is True
            for key in ("text", "universal_newlines")
        )
        or "encoding" in kws
    )
    if not text_mode:
        return False
    errors = kws.get("errors")
    return not (isinstance(errors, ast.Constant) and errors.value == "replace")


def strict_text_calls(files: dict[str, str]) -> list[str]:
    """Strict text-mode subprocess calls in run-path files, minus the audit's off-path calls."""
    bad: list[str] = []

    def exempt(name: str, scope: tuple[str, ...]) -> bool:
        return any(name == rel and scope[: len(prefix)] == prefix for rel, prefix in OFF_PATH)

    def visit(node, scope: tuple[str, ...], name: str) -> None:
        for child in ast.iter_child_nodes(node):
            child_scope = scope
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                child_scope = (*scope, child.name)
            if (
                isinstance(child, ast.Call)
                and _text_mode_without_replace(child)
                and not exempt(name, child_scope)
            ):
                bad.append(f"{name}:{child.lineno}")
            visit(child, child_scope, name)

    for name, source in files.items():
        visit(ast.parse(source), (), name)
    return bad


def test_run_path_subprocess_calls_decode_tolerantly():
    files = {rel: (REPO / rel).read_text(encoding="utf-8") for rel in RUN_PATH_FILES}
    assert strict_text_calls(files) == []


FAKE_DOCKER = r"""
import os
import sys
from pathlib import Path

args = sys.argv[1:]
state = Path(os.environ["FAKE_DOCKER_STATE"])


def data(name):
    path = state / name
    return path.read_bytes() if path.exists() else b""


def code(name):
    path = state / name
    return int(path.read_text()) if path.exists() else 0


def emit(payload):
    sys.stdout.buffer.write(payload)
    sys.stdout.buffer.flush()


cmd = args[0] if args else ""
if cmd == "run":
    emit(b"cid-123\n")
elif cmd in ("rm", "ps"):
    if cmd == "ps":
        emit(data("ps.bin"))
elif cmd == "inspect":
    emit(data("inspect.bin"))
    sys.exit(code("inspect.rc"))
elif cmd == "cp":
    if "report.json" in args[1]:
        Path(args[2]).write_bytes(data("report.json"))
elif cmd == "exec":
    if args[2:3] == ["cat"]:
        remote = args[-1]
        if remote.endswith("events.jsonl"):
            emit(data("events.bin"))
        elif remote.endswith("debug.log"):
            emit(data("debug.bin"))
        else:
            emit(data("cat.bin"))
        sys.exit(code("cat.rc"))
    if "git" in args and "diff" in args:
        emit(data("patch.bin"))
    elif "bash" in args and "-c" in args:
        shell = args[-1]
        if shell in ("command -v python3", "command -v ionice"):
            emit(b"/usr/bin/ionice\n" if "ionice" in shell else b"/opt/conda/bin/python3\n")
        elif "mkdir" not in shell and not ("git" in shell and "apply" in shell):
            emit(data("output.bin"))
            sys.exit(code("output.rc"))
sys.exit(0)
"""


@pytest.fixture
def fake_docker(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    bindir = tmp_path / "bin"
    bindir.mkdir()
    script = bindir / "docker"
    script.write_text(f"#!{sys.executable}\n{FAKE_DOCKER}", encoding="utf-8")
    script.chmod(0o755)
    state = tmp_path / "docker-state"
    state.mkdir()
    monkeypatch.setenv("PATH", f"{bindir}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setenv("FAKE_DOCKER_STATE", str(state))
    return state


def put(state: Path, name: str, value) -> None:
    path = state / name
    if isinstance(value, int):
        path.write_text(str(value), encoding="utf-8")
    elif isinstance(value, bytes):
        path.write_bytes(value)
    else:
        path.write_text(value, encoding="utf-8")


@pytest.mark.parametrize(
    "raw",
    [
        b"eval output \xe0 invalid byte\n" + b'{"resolved": true}\n',
        b"eval output \xe2\x82 truncated\n" + b'{"resolved": true}\n',
    ],
)
def test_invalid_utf8_no_longer_raises_and_keeps_rc_and_json(
    fake_docker: Path, tmp_path: Path, raw: bytes
):
    put(fake_docker, "output.bin", raw)
    put(fake_docker, "output.rc", 3)
    runner = ContainerRunner()
    rc, out = runner.exec("cid-123", "run tests")
    assert rc == 3
    assert "\ufffd" in out
    assert json.loads(out.splitlines()[-1]) == {"resolved": True}
    report = {"resolved": True, "tests": [{"name": "t", "status": "passed"}]}
    put(fake_docker, "report.json", json.dumps(report).encode())
    hub = tmp_path / "hub"
    (hub / "tests").mkdir(parents=True)
    got = eval_patch(runner, "img", hub, "diff --git a/x b/x\n+1\n", 30)
    assert got == {**report, "eval_exit": 3}


@pytest.mark.parametrize("raw", ["plain ascii output\n", "café — 日本語\n"])
def test_valid_utf8_output_is_identical_to_strict_decoding(fake_docker: Path, raw: str):
    put(fake_docker, "output.bin", raw.encode("utf-8"))
    put(fake_docker, "output.rc", 4)
    rc, out = ContainerRunner().exec("cid-123", "run tests")
    assert rc == 4
    assert out == raw.encode("utf-8").decode("utf-8") == raw


@pytest.mark.parametrize(
    "raw",
    [b"events \xe0 invalid\n", b"events \xe2\x82 truncated\n"],
)
def test_harbor_trial_output_decodes_tolerantly(fake_docker: Path, tmp_path: Path, raw: bytes):
    put(fake_docker, "output.bin", raw)
    put(fake_docker, "output.rc", 0)
    put(fake_docker, "events.bin", raw)
    put(fake_docker, "debug.bin", b"debug \xe0 invalid\n")
    put(fake_docker, "patch.bin", b"diff --git a/f b/f\n+line \xe0 invalid\n")
    trial = HarborTrial(root=tmp_path)
    trial.attempt_dir = tmp_path / "attempt"
    trial.attempt_dir.mkdir()
    result = trial.run_dsh("cid-123", 1, "fix it", "config")
    assert result.exit_code == 0
    assert "\ufffd" in result.events
    assert "\ufffd" in result.debug
    assert "\ufffd" in result.patch


@pytest.mark.parametrize("raw", ["plain ascii\n", "café — 日本語\n"])
def test_harbor_trial_valid_utf8_is_identical_to_strict_decoding(
    fake_docker: Path, tmp_path: Path, raw: str
):
    put(fake_docker, "output.bin", raw.encode("utf-8"))
    put(fake_docker, "events.bin", raw.encode("utf-8"))
    put(fake_docker, "debug.bin", raw.encode("utf-8"))
    put(fake_docker, "patch.bin", raw.encode("utf-8"))
    trial = HarborTrial(root=tmp_path)
    trial.attempt_dir = tmp_path / "attempt"
    trial.attempt_dir.mkdir()
    result = trial.run_dsh("cid-123", 1, "fix it", "config")
    assert result.events == raw
    assert result.debug == raw
    assert result.patch == raw
    assert trial._read_out("cid-123", "/tmp/events.jsonl") == raw


def test_docker_helper_decodes_invalid_and_valid_utf8(fake_docker: Path):
    put(fake_docker, "inspect.bin", b"bad \xe0\n")
    assert "\ufffd" in _docker(["inspect", "cid-123"]).stdout
    raw = "café — 日本語\n"
    put(fake_docker, "inspect.bin", raw.encode("utf-8"))
    assert _docker(["inspect", "cid-123"]).stdout == raw
