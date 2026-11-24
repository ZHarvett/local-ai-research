"""T-105: the R16 GPU ledger — append, start/end, open-start reservation, total."""

from __future__ import annotations

import json
import re

import pytest

from smallbench import ledger
from smallbench.cli import main


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines()]


def test_add_appends_one_complete_line(tmp_path):
    p = tmp_path / "ledger.jsonl"
    ledger.add("spike", 90.5, "camp", path=p)
    (row,) = lines(p)
    assert row["kind"] == "add"
    assert row["what"] == "spike"
    assert row["campaign"] == "camp"
    assert row["seconds"] == 90.5
    assert row["time"]
    assert row["executor_model"] == ledger.EXECUTOR_MODEL_FILE.read_text().strip()


def test_start_and_end(tmp_path):
    p = tmp_path / "ledger.jsonl"
    sid = ledger.start("run", 50.0, path=p)
    assert sid
    ledger.end(sid, 120.0, path=p)
    start_row, end_row = lines(p)
    assert start_row["kind"] == "start"
    assert start_row["id"] == sid
    assert start_row["reserve_minutes"] == 50.0
    assert end_row["kind"] == "end"
    assert end_row["id"] == sid
    assert end_row["seconds"] == 120.0
    assert ledger.total_seconds(path=p) == 120.0


def test_open_start_counts_as_its_reservation(tmp_path):
    p = tmp_path / "ledger.jsonl"
    ledger.start("run", 50.0, path=p)
    assert ledger.total_seconds(path=p) == 50.0 * 60.0


def test_total_mixes_adds_closed_and_open_starts(tmp_path):
    p = tmp_path / "ledger.jsonl"
    ledger.add("spike", 90.0, path=p)
    closed = ledger.start("a", 50.0, path=p)
    ledger.end(closed, 120.0, path=p)
    ledger.start("b", 10.0, path=p)  # open: 600 s reservation
    assert ledger.total_seconds(path=p) == 90.0 + 120.0 + 600.0


def test_total_missing_file_is_zero(tmp_path):
    assert ledger.total_seconds(path=tmp_path / "missing.jsonl") == 0.0


def test_total_empty_file_is_zero(tmp_path):
    p = tmp_path / "ledger.jsonl"
    p.touch()
    assert ledger.total_seconds(path=p) == 0.0


def test_end_unknown_id_raises(tmp_path):
    p = tmp_path / "ledger.jsonl"
    ledger.add("spike", 1.0, path=p)
    with pytest.raises(ValueError):
        ledger.end("no-such-id", path=p)


def test_cli_total_prints_one_gpu_hours_line(capsys):
    # Reads the repo ledger (empty at T-105); assert the format, not the value.
    assert main(["ledger", "total"]) == 0
    assert re.fullmatch(r"GPU_HOURS [0-9]+\.[0-9]{2}\n", capsys.readouterr().out)
