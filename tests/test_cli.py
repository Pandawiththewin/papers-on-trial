from functools import partial

import pytest

from pot import cli
from pot.battery.planted import PLANTED, write_case
from pot.cli import main
from pot.synth.world import make_world


def test_run_synth_prints_a_summary(capsys):
    code = main(["run-synth", "cases/toy_momentum", "--seed", "1"])
    out = capsys.readouterr().out
    assert code == 0
    assert out.startswith("months=")
    assert "mean_monthly=" in out and " t=" in out


@pytest.mark.parametrize(
    "world,expected",
    [("lasting", "verdict: Still works"), ("fading", "verdict: Faded (before costs)"), ("none", "verdict: Never worked (before costs)")],
)
def test_judge_synth_prints_the_verdict(capsys, world, expected):
    code = main(["judge-synth", "cases/toy_momentum", "--world", world])
    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    assert lines[0].startswith(expected)
    assert lines[1].startswith("own years 1965-1975: months=132")
    assert lines[2].startswith("after publication, from 1977: months=432")


@pytest.fixture
def small_world(monkeypatch):
    monkeypatch.setattr(cli, "make_world", partial(make_world, n_stocks=60, n_months=72))


def test_battery_passes_the_toy_case(capsys, small_world):
    code = main(["battery", "cases/toy_momentum", "--skip-null-world"])
    lines = capsys.readouterr().out.splitlines()
    assert code == 0
    assert [line.split(":")[0] for line in lines] == ["lint", "truncation", "poison", "each stock on its own", "null world", "battery"]
    assert lines[-1] == "battery: pass"


def test_battery_exits_non_zero_on_failure(capsys, tmp_path, small_world):
    code = main(["battery", str(write_case(PLANTED["next_month_return"], "cases/toy_momentum", tmp_path)), "--skip-null-world"])
    assert code == 1
    assert capsys.readouterr().out.splitlines()[-1] == "battery: FAIL"
