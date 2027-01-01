"""Every planted look-ahead bug and every signal that looks beyond the stock must be caught; the honest signals must not be."""

from concurrent.futures import ProcessPoolExecutor
from functools import cache
from multiprocessing import get_context
from pathlib import Path

import pytest

from pot.battery import null_world
from pot.battery.lint import lint_case
from pot.battery.planted import HONEST, PLANTED, PLANTED_CROSS, write_case
from pot.battery.poison import check_poison
from pot.battery.separate import check_separate
from pot.battery.truncation import check_truncation
from pot.synth.world import make_world
from pot.trial.runner import load_signal_function, run_case

TEMPLATE = "cases/toy_momentum"
SIZE = {"n_stocks": 60, "n_months": 72}
PANEL = make_world(seed=1, premium_sd=0.01, **SIZE)
CUTS = [196401, 196410, 196507, 196604, 196701, 196811]
CHECKS = ("truncation", "poison", "separate", "null_world", "lint")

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
    "full_sample_winsorise": {"truncation", "poison", "separate"},
    "interpolate": {"truncation", "lint"},
}
# A column position and the first column also move when a cut removes stocks that are not listed yet.
CROSS_CAUGHT_BY = {
    "one_return_turns_all": {"separate"},
    "one_return_blanks_month": {"separate"},
    "special_stock_number": {"separate", "lint"},
    "column_position": {"truncation", "separate", "lint"},
    "first_column_turns_all": {"truncation", "separate"},
    "cross_sectional_rank": {"separate", "lint"},
    "less_the_average": {"separate", "lint"},
}
ALL_PLANTED = {**PLANTED, **PLANTED_CROSS}


SOURCES = {"toy_momentum": Path(TEMPLATE, "signal.py").read_text(encoding="utf-8"), "honest": HONEST, **ALL_PLANTED}
small_world = cache(make_world)  # the same 30 worlds serve every signal


def failed_checks(name: str, folder) -> set[str]:
    """Run every check on one signal. Runs in a process of its own, several at a time."""
    case = write_case(SOURCES[name], TEMPLATE, folder)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(null_world, "make_world", small_world)
        reports = {
            "truncation": check_truncation(load_signal_function(case), PANEL, CUTS),
            "poison": check_poison(case, PANEL, CUTS),
            "separate": check_separate(load_signal_function(case), PANEL),
            "null_world": null_world.check_null_world(case, **SIZE),
            "lint": lint_case(case),
        }
    return {check for check in CHECKS if not reports[check].passed}


@pytest.fixture(scope="module")
def caught(tmp_path_factory):
    """For each signal, the set of checks that fail it."""
    folders = [tmp_path_factory.mktemp(name) for name in SOURCES]
    with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as pool:
        return dict(zip(SOURCES, pool.map(failed_checks, SOURCES, folders)))


def test_there_are_ten_bugs_and_seven_that_look_beyond_the_stock():
    assert (len(PLANTED), len(PLANTED_CROSS)) == (10, 7)
    assert set(CAUGHT_BY) == set(PLANTED)
    assert set(CROSS_CAUGHT_BY) == set(PLANTED_CROSS)


@pytest.mark.parametrize("bug", ALL_PLANTED)
def test_planted_bug_still_trades(bug, tmp_path):
    assert len(run_case(write_case(ALL_PLANTED[bug], TEMPLATE, tmp_path), PANEL)) > 50


@pytest.mark.parametrize("bug", PLANTED)
def test_planted_bug_is_caught_by_truncation_or_poison(caught, bug):
    assert caught[bug] & {"truncation", "poison"}


@pytest.mark.parametrize("bug", PLANTED_CROSS)
def test_looking_beyond_the_stock_is_caught_by_the_test_for_it(caught, bug):
    assert "separate" in caught[bug]


@pytest.mark.parametrize("bug", ALL_PLANTED)
def test_catch_matrix(caught, bug):
    assert caught[bug] == {**CAUGHT_BY, **CROSS_CAUGHT_BY}[bug]


@pytest.mark.parametrize("signal", ["toy_momentum", "honest"])
def test_honest_signals_are_caught_by_nothing(caught, signal):
    assert caught[signal] == set()
