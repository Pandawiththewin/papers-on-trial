"""Every planted look-ahead bug must be caught; the honest signals must not be."""

from functools import cache
from pathlib import Path

import pytest

from pot.battery import null_world
from pot.battery.lint import lint_case
from pot.battery.planted import HONEST, PLANTED, write_case
from pot.battery.poison import check_poison
from pot.battery.truncation import check_truncation
from pot.synth.world import make_world
from pot.trial.runner import load_signal_function, run_case

TEMPLATE = "cases/toy_momentum"
SIZE = {"n_stocks": 60, "n_months": 72}
PANEL = make_world(seed=1, premium_sd=0.01, **SIZE)
CUTS = [196401, 196410, 196507, 196604, 196701, 196811]
CHECKS = ("truncation", "poison", "null_world", "lint")

# Which checks catch which bug. If a change to a check or to the synthetic world moves an entry, look at why.
CAUGHT_BY = {
    "next_month_return": {"truncation", "null_world", "lint"},
    "forward_window": {"truncation", "poison", "null_world", "lint"},
    "full_sample_mean": {"truncation", "poison", "null_world"},
    "full_sample_std": {"truncation", "poison"},
    "back_fill": {"truncation", "lint"},
    "centred_window": {"truncation", "poison", "null_world", "lint"},
    "last_price": {"truncation", "poison", "null_world", "lint"},
    "survivors_only": {"truncation", "lint"},
    "full_sample_winsorise": {"truncation", "poison"},
    "interpolate": {"truncation", "lint"},
}


@pytest.fixture(scope="module")
def caught(tmp_path_factory):
    """For each signal, the set of checks that fail it."""
    sources = {"toy_momentum": Path(TEMPLATE, "signal.py").read_text(encoding="utf-8"), "honest": HONEST, **PLANTED}
    matrix = {}
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(null_world, "make_world", cache(make_world))  # the same 30 worlds serve every signal
        for name, source in sources.items():
            case = write_case(source, TEMPLATE, tmp_path_factory.mktemp(name))
            reports = {
                "truncation": check_truncation(load_signal_function(case), PANEL, CUTS),
                "poison": check_poison(case, PANEL, CUTS),
                "null_world": null_world.check_null_world(case, **SIZE),
                "lint": lint_case(case),
            }
            matrix[name] = {check for check in CHECKS if not reports[check].passed}
    return matrix


def test_there_are_ten_bugs():
    assert len(PLANTED) == 10
    assert set(CAUGHT_BY) == set(PLANTED)


@pytest.mark.parametrize("bug", PLANTED)
def test_planted_bug_still_trades(bug, tmp_path):
    assert len(run_case(write_case(PLANTED[bug], TEMPLATE, tmp_path), PANEL)) > 50


@pytest.mark.parametrize("bug", PLANTED)
def test_planted_bug_is_caught_by_truncation_or_poison(caught, bug):
    assert caught[bug] & {"truncation", "poison"}


@pytest.mark.parametrize("bug", PLANTED)
def test_catch_matrix(caught, bug):
    assert caught[bug] == CAUGHT_BY[bug]


@pytest.mark.parametrize("signal", ["toy_momentum", "honest"])
def test_honest_signals_are_caught_by_nothing(caught, signal):
    assert caught[signal] == set()
