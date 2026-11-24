"""R8 evaluation in a fresh container after the harness has exited (T-108 S1).

The mechanism is T-107's eval_run (the T-106 S6 re-run mechanism): the source's own
tests/test.sh, tests/parser.py and tests/config.json in a fresh `docker run` container of
the task image. Instead of the reference solve.sh, the agent's patch (git diff HEAD from
the agent container) is applied with git apply. The parser's resolved rule is R8's.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

from smallbench.admit.checks import ContainerRunner
from smallbench.images.manager import DockerError


def eval_patch(
    runner: ContainerRunner,
    image: str,
    hub_dir: Path,
    patch: str,
    timeout_sec: int,
) -> dict:
    """One fresh evaluation container with the agent patch applied; the report dict.

    A container that fails to start raises DockerError (an R17 infrastructure error).
    A patch that does not apply, or a missing report, is not resolved (R8 is strict).
    """
    cid = runner.start(image)
    try:
        runner.exec(cid, "mkdir -p /tests /logs/verifier")
        runner.cp_to(cid, hub_dir / "tests" / "test.sh", "/tmp/eval-test.sh")
        runner.cp_to(cid, hub_dir / "tests" / "parser.py", "/tests/parser.py")
        runner.cp_to(cid, hub_dir / "tests" / "config.json", "/tests/config.json")
        with tempfile.TemporaryDirectory(prefix="smallbench-eval-") as td:
            pf = Path(td) / "agent.patch"
            pf.write_text(patch, encoding="utf-8")
            runner.cp_to(cid, pf, "/tmp/agent.patch")
        rc, out = runner.exec(cid, "git -C /testbed apply --whitespace=nowarn /tmp/agent.patch")
        if rc != 0:
            return {"error": f"git apply exit {rc}", "output": out[-2000:]}
        rc, _ = runner.exec(cid, "command -v ionice")
        prefix = "ionice -c 3 " if rc == 0 else ""
        rc, out = runner.exec(
            cid, f"{prefix}nice -n 10 timeout {timeout_sec} bash /tmp/eval-test.sh"
        )
        try:
            report = json.loads(runner.read_file(cid, "/logs/verifier/report.json"))
        except (DockerError, json.JSONDecodeError) as e:
            return {"error": f"no report.json: {e}", "eval_exit": rc, "output": out[-2000:]}
        report["eval_exit"] = rc
        return report
    finally:
        runner.stop(cid)
