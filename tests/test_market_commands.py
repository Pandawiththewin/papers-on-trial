"""The commands on whole-market cases, and proof that stock cases still print what they did."""

from functools import partial

import pytest

from pot import cli
from pot.cli import main
from pot.market.commands import planted_effect
from pot.market.planted import HONEST, PLANTED, write_market_case
from pot.market.spec import load_market_spec
from pot.synth.world import make_world

DAILY, MONTHLY = "cases/toy_turn_of_month", "cases/toy_stock_bond"
TOYS = {
    DAILY: "turn_of_month",
    "cases/toy_scaled_factor": "volatility",
    "cases/toy_trend": "trend",
    MONTHLY: "trend",
}

STOCK_BATTERY = [
    "lint: pass (no findings)",
    "truncation: pass (0 of 12 cuts failed, 0 cells changed)",
    "poison: pass (0 of 72 cut and column pairs failed, 0 cells changed, 1934 rows compared)",
    "each stock on its own: pass (0 of 6 runs failed, 0 cells changed)",
    "null world: skipped",
    "battery: pass",
]


def run(capsys, *args):
    code = main([str(arg) for arg in args])
    return code, capsys.readouterr().out.splitlines()


def test_the_stock_commands_print_what_they_always_did(capsys, monkeypatch):
    assert run(capsys, "run-synth", "cases/toy_momentum") == (0, ["months=228 mean_monthly=0.0091 t=6.20"])
    monkeypatch.setattr(cli, "make_world", partial(make_world, n_stocks=60, n_months=72))
    assert run(capsys, "battery", "cases/toy_momentum", "--skip-null-world") == (0, STOCK_BATTERY)


@pytest.mark.parametrize("case", TOYS)
def test_the_planted_effect_suits_the_case(case):
    assert planted_effect(load_market_spec(f"{case}/spec.yaml")) == TOYS[case]


@pytest.mark.parametrize("case", [DAILY, MONTHLY])
def test_run_synth_prints_the_stock_line_and_the_planted_effect(capsys, case):
    code, lines = run(capsys, "run-synth", case)
    assert code == 0
    assert lines[0].startswith("months=") and " mean_monthly=" in lines[0] and " t=" in lines[0]
    assert float(lines[0].split(" t=")[1]) > 3
    assert lines[1:] == [f"planted effect: {TOYS[case]}"]


def test_run_synth_uses_the_seed(capsys):
    assert run(capsys, "run-synth", MONTHLY) != run(capsys, "run-synth", MONTHLY, "--seed", 2)


@pytest.mark.parametrize("case", TOYS)
@pytest.mark.parametrize(
    "world, expected", [("lasting", "Still works"), ("fading", "Faded"), ("none", "Never worked")]
)
def test_judge_synth_prints_the_verdict(capsys, case, world, expected):
    code, lines = run(capsys, "judge-synth", case, "--world", world)
    assert code == 0
    assert lines[0].startswith(f"verdict: {expected}") and lines[0].endswith("(before costs)")
    assert lines[1].startswith("own years 1965-1975: months=132 mean_monthly=")
    assert lines[2].startswith("after publication, from 1977: months=588 mean_monthly=")


def test_judge_synth_prints_the_trading(capsys):
    _, lines = run(capsys, "judge-synth", DAILY)
    # Each month has one purchase and one sale of the whole position.
    assert lines[3].startswith("trading in the own years: position_changes=264 one_way_turnover=264.00 break_even_one_way_cost=0.")
    assert lines[4].startswith("trading in the gap: position_changes=24 one_way_turnover=24.00 break_even_one_way_cost=")
    assert lines[5].startswith("trading after publication: position_changes=1176 one_way_turnover=1176.00 break_even_one_way_cost=0.")
    assert lines[6] == "position changes after publication: 1176, at least 20 needed: pass"
    assert lines[7:] == ["planted effect: turn_of_month"]


def test_judge_synth_says_when_there_is_no_break_even_cost_or_too_few_changes(capsys, tmp_path):
    never = "def compute_weights(data):\n    return data.series('mkt') * 0 + 1\n"
    code, lines = run(capsys, "judge-synth", write_market_case(never, tmp_path), "--world", "none")
    assert code == 0
    assert lines[5] == "trading after publication: position_changes=0 one_way_turnover=0.00 break_even_one_way_cost=none"
    assert lines[6] == "position changes after publication: 0, at least 20 needed: FAIL"
    assert lines[7] == "planted effect: none"


@pytest.mark.parametrize("case", [DAILY, MONTHLY])
def test_battery_passes_the_toy_cases(capsys, case):
    code, lines = run(capsys, "battery", case, "--skip-null-world")
    assert code == 0
    assert [line.split(":")[0] for line in lines] == ["lint", "truncation", "poison", "frozen", "null market", "battery"]
    assert lines[-2:] == ["null market: skipped", "battery: pass"]


def test_battery_runs_the_null_market_unless_told_not_to(capsys):
    code, lines = run(capsys, "battery", MONTHLY)
    assert code == 0
    assert lines[-2].startswith("null market: pass (mean t ")


@pytest.mark.parametrize("bug", ["tomorrows_return", "back_fill"])
def test_battery_exits_non_zero_on_a_look_ahead_bug(capsys, tmp_path, bug):
    code, lines = run(capsys, "battery", write_market_case(PLANTED[bug], tmp_path), "--skip-null-world")
    assert code == 1
    assert lines[1].startswith("truncation: FAIL")  # lint alone would also catch the word itself
    assert lines[-1] == "battery: FAIL"


def test_battery_makes_up_the_predictors_and_events_a_case_declares(capsys, tmp_path):
    for name, source in HONEST.items():
        code, _ = run(capsys, "battery", write_market_case(source, tmp_path / name), "--skip-null-world")
        assert code == 0


def test_the_help_says_what_each_world_is_for_a_market_case(capsys):
    with pytest.raises(SystemExit):
        main(["judge-synth", "--help"])
    words = " ".join(capsys.readouterr().out.split())
    assert "Market cases" in words
    for effect in ("turn_of_month", "volatility", "trend"):
        assert effect in words
