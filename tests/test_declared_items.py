"""A case may declare accounting items the made-up accounts do not hold by themselves: every command then makes them."""

from functools import partial
from pathlib import Path

import pytest
import yaml

from pot import cli
from pot.battery import run as battery
from pot.battery.null_world import check_null_world, null_accounts
from pot.synth.world import make_world
from pot.trial.spec import AccountsSpec

TOY = Path("cases/toy_asset_growth")
MARGIN = """\
def compute_signal(data):
    sales = data.accounts("revt")
    before = data.accounts("revt", months_ago=12)
    margin = (sales - data.accounts("cogs")) / data.accounts("at")
    return margin + data.accounts("xsgaq").where(before > 0) / data.accounts("at")
"""
PEEK = """\
def compute_signal(data):
    return data.accounts("revt").bfill() - data.accounts("cogs") - data.accounts("xsgaq") - data.accounts("at")
"""


@pytest.fixture
def small_worlds(monkeypatch):
    monkeypatch.setattr(cli, "make_world", partial(make_world, n_stocks=60, n_months=72))
    monkeypatch.setattr(battery, "check_null_world", partial(check_null_world, n_stocks=60, n_months=120))


def margin_case(folder, source):
    """A made-up case with items of both tables that no list of the engine names."""
    raw = yaml.safe_load((TOY / "spec.yaml").read_text(encoding="utf-8"))
    raw["accounts"] = {"annual": {"timing": "june", "items": ["revt", "cogs", "at"]}, "quarterly": {"items": ["xsgaq"]}}
    (folder / "spec.yaml").write_text(yaml.safe_dump(raw), encoding="utf-8")
    (folder / "signal.py").write_text(source, encoding="utf-8")
    for name in ("targets.yaml", "decisions.md"):
        (folder / name).write_text((TOY / name).read_text(encoding="utf-8"), encoding="utf-8")
    return str(folder)


def test_the_full_battery_runs_for_a_case_with_other_items(capsys, small_worlds, tmp_path):
    assert cli.main(["check-case", margin_case(tmp_path, MARGIN)]) == 0
    assert "look-ahead battery: PASS (5 checks passed)" in capsys.readouterr().out.splitlines()


def test_a_look_ahead_in_such_an_item_is_found(capsys, small_worlds, tmp_path):
    assert cli.main(["battery", margin_case(tmp_path, PEEK), "--skip-null-world"]) == 1
    lines = capsys.readouterr().out.splitlines()
    assert [line.split(" (")[0] for line in lines[1:3]] == ["truncation: FAIL", "poison: FAIL"]
    assert "stopped" not in "".join(lines)


def test_the_other_commands_run_for_such_a_case(capsys, small_worlds, tmp_path):
    case = margin_case(tmp_path, MARGIN)
    assert cli.main(["run-synth", case]) == 0
    assert capsys.readouterr().out.startswith("months=")
    assert cli.main(["judge-synth", case]) == 0


def test_the_null_world_gets_the_declared_items():
    world = make_world(seed=1, n_stocks=20, n_months=48)
    declared = AccountsSpec("june", ("revt",), ("xsgaq",))
    plain, more = null_accounts(world, 1), null_accounts(world, 1, declared)
    assert "revt" in more.annual and "xsgaq" in more.quarterly and "revt" not in more.quarterly
    assert more.annual.drop(columns="revt").equals(plain.annual)
