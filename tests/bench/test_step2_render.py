"""T-209 S5: render-check's dotted diff and its altered-copy behaviour."""

from __future__ import annotations

import json

from smallbench.step2 import render_check


def test_diff_paths_reports_nested_and_list_keys():
    a = {"x": 1, "n": {"k": 2}, "l": [{"v": 1}, {"v": 2}], "extra": True}
    b = {"x": 1, "n": {"k": 3}, "l": [{"v": 1}, {"v": 9}], "missing": True}
    assert render_check.diff_paths(a, b) == [
        "extra",
        "l[1].v",
        "missing",
        "n.k",
    ]


def test_diff_paths_treats_types_as_differences():
    assert render_check.diff_paths({"v": True}, {"v": 1}) == ["v"]


def test_render_check_on_an_altered_copy_reports_the_altered_key(tmp_path, monkeypatch, capsys):
    committed = tmp_path / "milestone.json"
    committed.write_text(json.dumps({"campaign": "milestone", "n": 43, "generated_utc": "a"}))
    rendered = tmp_path / "rendered/milestone.json"

    def fake_render(root=None):
        rendered.parent.mkdir(parents=True, exist_ok=True)
        rendered.write_text(json.dumps({"campaign": "milestone", "n": 44, "generated_utc": "b"}))
        return rendered.parent, rendered

    monkeypatch.setattr(render_check, "render_into_temp", fake_render)
    ignore = tmp_path / "ignore.txt"
    ignore.write_text("generated_utc\n")
    assert render_check.check(committed=committed, ignore=ignore) == 1
    assert "RENDER-CHECK different n" in capsys.readouterr().out


def test_render_check_identical_when_only_ignored_keys_differ(tmp_path, monkeypatch, capsys):
    committed = tmp_path / "milestone.json"
    committed.write_text(json.dumps({"campaign": "milestone", "n": 43, "generated_utc": "a"}))
    rendered = tmp_path / "rendered/milestone.json"

    def fake_render(root=None):
        rendered.parent.mkdir(parents=True, exist_ok=True)
        rendered.write_text(json.dumps({"campaign": "milestone", "n": 43, "generated_utc": "b"}))
        return rendered.parent, rendered

    monkeypatch.setattr(render_check, "render_into_temp", fake_render)
    ignore = tmp_path / "ignore.txt"
    ignore.write_text("generated_utc\n")
    assert render_check.check(committed=committed, ignore=ignore) == 0
    assert capsys.readouterr().out.strip() == "RENDER-CHECK identical ignored=1"


def test_the_committed_report_still_renders(capsys):
    assert render_check.check() == 0
    assert capsys.readouterr().out.startswith("RENDER-CHECK identical ignored=")
