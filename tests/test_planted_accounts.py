"""Every planted mistake with company accounts must be caught; the toy cases must not be."""

from concurrent.futures import ProcessPoolExecutor
from multiprocessing import get_context
from pathlib import Path

import pandas as pd
import pytest
from test_battery_accounts import GROWTH, PANEL, SOURCE, YIELD

from pot.battery.lint import lint_case
from pot.battery.null_world import check_null_world
from pot.battery.planted import PLANTED_ANNUAL, PLANTED_QUARTERLY, write_case
from pot.battery.poison import check_poison
from pot.battery.run import default_cuts
from pot.battery.separate import check_separate
from pot.battery.truncation import check_truncation
from pot.data.accounts import panel_accounts
from pot.trial.runner import load_signal_function, run_case
from pot.trial.spec import load_spec

CUTS = default_cuts(PANEL, every_calendar_month=True)
PLANTED = {name: (source, GROWTH) for name, source in PLANTED_ANNUAL.items()}
PLANTED |= {name: (source, YIELD) for name, source in PLANTED_QUARTERLY.items()}
TOYS = {Path(case).name: (Path(case, "signal.py").read_text(encoding="utf-8"), case) for case in (GROWTH, YIELD)}

# Which checks catch which bug. If a change to a check or to the synthetic world moves an entry, look at why.
# The null world catches none: accounts say nothing about returns there, whether they come early or not.
CAUGHT_BY = {
    "accounts_one_month_early": {"truncation", "poison", "lint"},
    "one_month_early_and_filled": {"truncation", "poison", "lint"},
    "next_years_accounts": {"truncation", "poison", "lint"},
    "accounts_back_filled": {"truncation", "poison", "lint"},
    "full_sample_item_mean": {"truncation", "poison"},
    "scaled_by_the_average": {"separate", "lint"},
    "ranked_across_stocks": {"separate", "lint"},
    "private_accounts": {"lint"},  # the values are honest, so only the way they are reached is wrong
    "growth_across_companies": {"lint"},  # no look-ahead and no other stock, but the wrong company
    "income_one_month_early": {"truncation", "poison", "lint"},
}


def failed_checks(name: str, folder) -> set[str]:
    """Run every check on one signal. Runs in a process of its own, several at a time."""
    case = write_case(*{**TOYS, **PLANTED}[name], folder)
    spec, signal = load_spec(case / "spec.yaml"), load_signal_function(case)
    reports = {
        "truncation": check_truncation(signal, PANEL, CUTS, spec=spec, accounts=SOURCE),
        "poison": check_poison(case, PANEL, CUTS, accounts=SOURCE),
        "separate": check_separate(signal, PANEL, accounts=panel_accounts(spec, SOURCE, PANEL)),
        "null_world": check_null_world(case, n_stocks=60, n_months=120),
        "lint": lint_case(case),
    }
    return {check for check, report in reports.items() if not report.passed}


@pytest.fixture(scope="module")
def caught(tmp_path_factory):
    """For each signal, the set of checks that fail it."""
    names = [*TOYS, *PLANTED]
    folders = [tmp_path_factory.mktemp(name) for name in names]
    with ProcessPoolExecutor(4, mp_context=get_context("spawn")) as pool:
        return dict(zip(names, pool.map(failed_checks, names, folders)))


def test_there_are_ten_mistakes():
    assert set(CAUGHT_BY) == set(PLANTED) and len(PLANTED) == 10


@pytest.mark.parametrize("bug", PLANTED)
def test_planted_bug_still_trades(bug, tmp_path):
    assert len(run_case(write_case(*PLANTED[bug], tmp_path), PANEL, SOURCE)) > 50


@pytest.mark.parametrize("bug", PLANTED)
def test_catch_matrix(caught, bug):
    assert caught[bug] == CAUGHT_BY[bug]


def test_a_shift_by_hand_compares_two_companies_after_a_change_of_owner():
    """Over 24 months: the made-up owners change in January, so a new one has no usable accounts for the first 17."""
    accounts = panel_accounts(load_spec(Path(GROWTH, "spec.yaml")), SOURCE, PANEL)
    now = accounts.value("at")
    shifted, honest = now.shift(24).where(now.notna()), accounts.value("at", 24).where(now.notna())
    owners = accounts.companies.apply(lambda column: column.dropna().nunique())
    wrong = (shifted.notna() & honest.isna()).any()
    assert wrong.any() and (owners[wrong] == 2).all()
    pd.testing.assert_frame_equal(shifted.loc[:, ~wrong], honest.loc[:, ~wrong])


@pytest.mark.parametrize("case", TOYS)
def test_the_toy_cases_are_caught_by_nothing(caught, case):
    assert caught[case] == set()
