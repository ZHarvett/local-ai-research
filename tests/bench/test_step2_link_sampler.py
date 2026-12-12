"""T-242: the series link sampler records real samples (E-058, no GPU)."""

from __future__ import annotations

import os
import subprocess
from datetime import UTC, datetime
from pathlib import Path

from smallbench.run import unit
from smallbench.step2 import sessions

WHEN = datetime(2026, 12, 12, 10, 0, 0, tzinfo=UTC)


def fake_nvidia_smi(tmp_path: Path, body: str) -> Path:
    directory = tmp_path / "bin"
    directory.mkdir()
    script = directory / "nvidia-smi"
    script.write_text("#!/bin/sh\n" + body + "\n", encoding="utf-8")
    script.chmod(0o755)
    return directory


def sampler(tmp_path: Path, **kwargs) -> sessions.LinkSampler:
    return sessions.LinkSampler(
        tmp_path / "link.csv", query=sessions.link_query, clock=lambda: WHEN, **kwargs
    )


def test_sampler_records_samples_that_parse_and_count(tmp_path, monkeypatch):
    directory = fake_nvidia_smi(tmp_path, "echo '4, 8, 77.99 W, P1'")
    monkeypatch.setenv("PATH", f"{directory}:{os.environ['PATH']}")
    sampler(tmp_path).sample()
    samples = sessions.read_link_samples(tmp_path / "link.csv")
    assert len(samples) == 1
    assert samples[0]["raw"] == "4, 8, 77.99 W, P1"
    assert samples[0]["counted"] is True


def test_empty_query_writes_an_error_line_and_counts_nothing(tmp_path, monkeypatch):
    directory = fake_nvidia_smi(tmp_path, "true")
    monkeypatch.setenv("PATH", f"{directory}:{os.environ['PATH']}")
    log = []
    sampler(tmp_path, log=log.append).sample()
    assert sessions.read_link_samples(tmp_path / "link.csv") == []
    assert log == ["ERROR link query failed: empty payload"]
    assert sessions.LINK_ERROR in (tmp_path / "link.csv").read_text(encoding="utf-8")


def test_failing_query_writes_the_reason_and_counts_nothing(tmp_path, monkeypatch):
    directory = fake_nvidia_smi(tmp_path, "echo 'no devices' >&2; exit 9")
    monkeypatch.setenv("PATH", f"{directory}:{os.environ['PATH']}")
    log = []
    sampler(tmp_path, log=log.append).sample()
    assert sessions.read_link_samples(tmp_path / "link.csv") == []
    assert log == ["ERROR link query failed: RuntimeError: no devices"]


def test_missing_nvidia_smi_logs_the_oserror(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))
    log = []
    sampler(tmp_path, log=log.append).sample()
    assert sessions.read_link_samples(tmp_path / "link.csv") == []
    assert len(log) == 1 and "FileNotFoundError" in log[0]


def test_query_output_is_recorded_not_executed(tmp_path):
    """E-058's cause: sample() fed the query's output back to the shell, so every line was empty."""
    sampler = sessions.LinkSampler(
        tmp_path / "link.csv", query=lambda: "4, 8, 77.99 W, P1", clock=lambda: WHEN
    )
    sampler.sample()
    samples = sessions.read_link_samples(tmp_path / "link.csv")
    assert [s["raw"] for s in samples] == ["4, 8, 77.99 W, P1"]


def test_series_and_per_run_samplers_use_the_same_argv(monkeypatch):
    seen = []

    class Result:
        returncode = 0
        stdout = "4, 8, 50.00 W, P1\n"
        stderr = ""

    def fake_run(argv, **kwargs):
        seen.append(list(argv))
        return Result()

    monkeypatch.setattr(subprocess, "run", fake_run)
    sessions.link_query()
    unit._nvidia_link_query()
    assert seen[0] == seen[1]
