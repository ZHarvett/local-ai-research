"""T-105: smallbench CLI skeleton, command discovery and the D10 arm configs."""

from __future__ import annotations

import importlib
import pkgutil
import tomllib
import types
from pathlib import Path

from smallbench import cli

ROOT = Path(__file__).resolve().parents[2]


def test_selfcheck(capsys):
    assert cli.main(["selfcheck"]) == 0
    assert capsys.readouterr().out == "smallbench ok\n"


def test_discovers_commands_from_files():
    # Every module in commands/ with a register() is reachable as a subcommand.
    parser = cli.build_parser()
    assert parser.parse_args(["selfcheck"]).command == "selfcheck"
    assert parser.parse_args(["ledger", "total"]).command == "ledger"


def test_discovery_is_dynamic_and_skips_modules_without_register(monkeypatch):
    real_iter = pkgutil.iter_modules
    real_import = importlib.import_module

    def fake_iter(path):
        yield from real_iter(path)
        yield pkgutil.ModuleInfo(None, "fake_with_register", False)
        yield pkgutil.ModuleInfo(None, "fake_without_register", False)

    def fake_register(subparsers):
        subparsers.add_parser("fakecmd")

    def fake_import(name):
        if name.endswith("fake_with_register"):
            return types.SimpleNamespace(register=fake_register)
        if name.endswith("fake_without_register"):
            return types.SimpleNamespace()
        return real_import(name)

    monkeypatch.setattr(cli.pkgutil, "iter_modules", fake_iter)
    monkeypatch.setattr(cli.importlib, "import_module", fake_import)
    parser = cli.build_parser()
    assert parser.parse_args(["fakecmd"]).command == "fakecmd"
    assert parser.parse_args(["selfcheck"]).command == "selfcheck"


def test_arms_are_exactly_s_and_t_pointing_at_existing_bench_configs():
    arms = tomllib.loads((ROOT / "configs/bench/arms.toml").read_text())["arms"]
    assert set(arms) == {"S", "T"}
    for arm in arms.values():
        path = ROOT / arm["server_config"]
        assert path.is_file()
        assert path.parent == ROOT / "configs/bench/server"
        assert arm["harness"] == "dsh"
        assert arm["harness_version"]


def test_tuned_copy_is_byte_identical():
    step0 = (ROOT / "configs/server/tuned-64k.toml").read_bytes()
    bench = (ROOT / "configs/bench/server/tuned-64k.toml").read_bytes()
    assert bench == step0


def test_stock_copy_matches_the_override_doc():
    step0_path = ROOT / "configs/server/stock-64k.toml"
    bench_path = ROOT / "configs/bench/server/stock-64k.toml"
    doc = (ROOT / "docs/bench/stock-override.md").read_text()
    if "setting_added: no" in doc:
        assert bench_path.read_bytes() == step0_path.read_bytes()
    else:
        # tomllib refuses duplicate keys, so a successful parse proves there are none.
        step0 = tomllib.loads(step0_path.read_text())
        bench = tomllib.loads(bench_path.read_text())
        assert bench == step0 | {"parallel": 1}
        assert set(bench) - set(step0) <= {"parallel"}
