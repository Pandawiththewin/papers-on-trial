"""The look-ahead battery on cases that use company accounts."""

from functools import partial
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from accounts_example import PANEL as SMALL
from accounts_example import SOURCE as SMALL_SOURCE
from accounts_example import spec_with

from pot.battery import run as battery
from pot.battery.accounts import known_by, poisoned_after
from pot.battery.null_world import check_null_world, null_accounts
from pot.battery.planted import PLANTED_ANNUAL, write_case
from pot.battery.poison import check_poison
from pot.battery.separate import check_separate
from pot.battery.truncation import check_truncation
from pot.data import accounts as engine
from pot.data.view import PanelView
from pot.data.accounts import panel_accounts, prepare_accounts
from pot.fundamentals import timing
from pot.fundamentals.rules import load_fundamentals_rules
from pot.synth.accounts import CASES, make_accounts
from pot.synth.world import make_world
from pot.trial.runner import load_signal_function
from pot.trial.spec import load_spec

GROWTH, YIELD = "cases/toy_asset_growth", "cases/toy_earnings_yield"
RULES = load_fundamentals_rules()


def source_for(panel, cases=()):
    made = make_accounts(panel, seed=3, cases=cases)
    return prepare_accounts(made.annual, made.quarterly, made.history, panel, RULES, tiers=(1,))


PANEL = make_world(seed=12, n_stocks=60, n_months=156)
SOURCE = source_for(PANEL, CASES)  # every awkward case
LONG = make_world(seed=5, n_stocks=40, n_months=228)
DECEMBER = source_for(LONG)  # every fiscal year ends in December


# What is known at a cut, on the example worked out by hand


def dates(table):
    return sorted(zip(table["gvkey"], table["datadate"].dt.strftime("%Y-%m")))


@pytest.mark.parametrize(
    ("timing", "cut", "last"),
    [
        # June rule: years ending in 1971 are known from June 1972. Fixed lag: six months after the year end.
        ("june", 197205, {"g_a": "1970-06", "g_b": "1970-12", "g_c": None, "g_d": None}),
        ("june", 197206, {"g_a": "1971-06", "g_b": "1971-12", "g_c": "1971-12", "g_d": "1971-03"}),
        ("fixed_lag", 197205, {"g_a": "1971-06", "g_b": "1970-12", "g_c": None, "g_d": "1971-03"}),
        ("fixed_lag", 197209, {"g_a": "1971-06", "g_b": "1971-12", "g_c": "1971-12", "g_d": "1972-03"}),
    ],
)
def test_annual_records_known_by_a_cut(timing, cut, last):
    known = known_by(SMALL_SOURCE, spec_with(timing, ["at"]), cut).annual
    newest = known.groupby("gvkey")["datadate"].max().dt.strftime("%Y-%m")
    assert newest.to_dict() == {company: end for company, end in last.items() if end}


def test_quarters_known_by_a_cut_go_by_the_announcement():
    spec = spec_with(quarterly=["ibq"])
    assert dates(known_by(SMALL_SOURCE, spec, 197109).quarterly) == [("g_a", "1971-03")]
    assert dates(known_by(SMALL_SOURCE, spec, 197110).quarterly) == [("g_a", "1971-03"), ("g_a", "1971-06")]


def test_poison_changes_the_later_values_of_one_item_only():
    spec = spec_with("june", ["at"], ["ibq"])
    bad = poisoned_after(SMALL_SOURCE, spec, 197205, "at")
    pd.testing.assert_frame_equal(bad.quarterly, SMALL_SOURCE.quarterly)
    pd.testing.assert_frame_equal(bad.annual.drop(columns="at"), SMALL_SOURCE.annual.drop(columns="at"))
    changed = bad.annual["at"] != SMALL_SOURCE.annual["at"]
    assert dates(bad.annual[~changed]) == dates(known_by(SMALL_SOURCE, spec, 197205).annual)
    assert changed.sum() == 8  # company a 1971 and 1972, b 1971, c both its years, d all three


# The toy cases


@pytest.mark.parametrize("case", [GROWTH, YIELD])
def test_the_toy_cases_pass_every_check(monkeypatch, case):
    monkeypatch.setattr(battery, "check_null_world", partial(check_null_world, n_stocks=60, n_months=120))
    report = battery.run_battery(case, PANEL, accounts=SOURCE)
    assert [check.status for check in report.checks] == ["pass"] * 5, report.lines()
    assert " of 48 cut and column pairs" in report.lines()[2]  # 12 cuts, three monthly columns and one item


def test_the_toy_signals_by_hand():
    at = panel_accounts(spec_with("june", ["at"]), SMALL_SOURCE, SMALL)
    growth = load_signal_function(GROWTH)(PanelView(SMALL, at))
    # Stock 1: 110 over 100 from June 1972 is growth known since June 1971, so January to May 1972 show it.
    assert growth.loc[197201:197205, 1].to_numpy() == pytest.approx(0.10)
    assert growth.loc[197206:197305, 1].to_numpy() == pytest.approx(0.10)  # 121 over 110
    assert growth.loc[197306:, 1].to_numpy() == pytest.approx(150 / 121 - 1)
    assert growth.loc[197201:197202, 2].to_numpy() == pytest.approx(0.10)  # 220 over 200
    assert growth.notna().sum().to_dict() == {1: 24, 2: 2, 3: 0, 4: 0}

    ibq = panel_accounts(spec_with(quarterly=["ibq"]), SMALL_SOURCE, SMALL)
    earnings = load_signal_function(YIELD)(PanelView(SMALL, ibq))
    row = SMALL[(SMALL["permno"] == 1) & (SMALL["yyyymm"] == 197110)].iloc[0]
    assert earnings.loc[197110, 1] == pytest.approx(11 / (row["mthprc"] * row["shrout"] / 1000))


def test_a_case_that_declares_accounts_needs_them():
    with pytest.raises(ValueError, match="declares accounts"):
        battery.run_battery(GROWTH, PANEL, null_world=False)


# The checks look at the engine's timing as well as at the paper's code


def test_an_engine_that_is_one_month_early_is_caught(monkeypatch):
    spec, cuts = load_spec(Path(GROWTH, "spec.yaml")), battery.default_cuts(PANEL, every_calendar_month=True)

    def early(annual, link, item):
        may = annual["datadate"].dt.year * 12 + 16  # a month number: May of the next year
        return timing.align_periods(annual, link, item, may, may + 11)

    signal = load_signal_function(GROWTH)
    assert check_truncation(signal, PANEL, cuts, spec=spec, accounts=SOURCE).passed
    monkeypatch.setattr(engine, "june_rule", early)
    report = check_truncation(signal, PANEL, cuts, spec=spec, accounts=SOURCE)
    assert report.cuts_failed == 1 and report.cells_changed > 10  # the cut in May
    assert check_poison(GROWTH, PANEL, cuts, accounts=SOURCE).failures == 1


def test_each_half_gets_its_own_accounts():
    accounts = panel_accounts(load_spec(Path(GROWTH, "spec.yaml")), SOURCE, PANEL)
    signal = load_signal_function(GROWTH)
    report = check_separate(signal, PANEL, accounts=accounts)
    assert report.passed and report.runs == 6 and report.values_compared > 10_000

    class Stuck(engine.CaseAccounts):
        """Accounts that stay with the stock numbers while the histories move."""

        def moved(self, names):
            return engine.CaseAccounts(self.items, self.companies).moved({name: name for name in names})

    assert check_separate(signal, PANEL, accounts=Stuck(accounts.items, accounts.companies)).runs_failed == 6


def test_a_signal_that_edits_the_accounts_leaves_them_alone():
    accounts = panel_accounts(load_spec(Path(GROWTH, "spec.yaml")), SOURCE, PANEL)
    before = accounts.value("at")

    def edits(data):
        data._accounts.items["at"].values.iloc[:, :] = 1.0
        return data.accounts("at")

    check_separate(edits, PANEL, accounts=accounts)
    pd.testing.assert_frame_equal(accounts.value("at"), before)


# Cuts in every calendar month


@pytest.mark.parametrize("n_months", [13, 14, 20, 72, 156, 240, 600])
def test_cuts_in_every_calendar_month(n_months):
    panel = make_world(seed=5, n_stocks=8, n_months=n_months + 24)
    months = sorted(panel["yyyymm"].unique())[24:]
    cuts = battery.default_cuts(panel[panel["yyyymm"].isin(months)], every_calendar_month=True)
    assert sorted(cut % 100 for cut in cuts) == list(range(1, 13))
    assert cuts == sorted(cuts)
    assert months[0] <= cuts[0] and cuts[-1] <= months[-2]


def test_moved_cuts_stay_close_to_the_even_spread():
    plain = battery.default_cuts(LONG)
    moved = battery.default_cuts(LONG, every_calendar_month=True)
    steps = [12 * (new // 100 - old // 100) + new % 100 - old % 100 for old, new in zip(plain, moved, strict=True)]
    assert max(map(abs, steps[:-1])) <= 6 and abs(steps[-1]) < 12
    assert max(cut for cut in moved if cut % 100 == 5) >= LONG["yyyymm"].max() - 100  # May is a late cut


def test_a_panel_of_a_year_or_less_cannot_have_cuts_in_every_calendar_month():
    with pytest.raises(ValueError, match="13 months"):
        battery.default_cuts(PANEL[PANEL["yyyymm"] <= 196312], every_calendar_month=True)


@pytest.mark.parametrize("bug", ["accounts_one_month_early", "one_month_early_and_filled"])
def test_evenly_spread_cuts_miss_a_one_month_look_ahead(tmp_path, bug):
    case = write_case(PLANTED_ANNUAL[bug], GROWTH, tmp_path)
    plain = battery.default_cuts(LONG)
    assert 5 not in {cut % 100 for cut in plain}
    missed = battery.run_battery(case, LONG, plain, null_world=False, accounts=DECEMBER)
    found = battery.run_battery(case, LONG, null_world=False, accounts=DECEMBER)
    # A plain shift(-1) leaves the last row of every cut blank, so truncation sees it at any cut. Filled, it does not.
    assert [check.status for check in missed.checks][1:3] == ["pass" if bug.endswith("filled") else "FAIL", "pass"]
    assert [check.status for check in found.checks][1:3] == ["FAIL", "FAIL"]


# The null world


def test_the_null_world_has_no_link_between_accounts_and_later_returns():
    """The correlation of this month's earnings yield with next month's return, averaged over worlds."""
    spec, signal = load_spec(Path(YIELD, "spec.yaml")), load_signal_function(YIELD)
    found = []
    for seed in range(1, 11):
        world = make_world(seed=seed, n_stocks=60, n_months=120)
        view = PanelView(world, panel_accounts(spec, null_accounts(world, seed), world))
        later = view.wide("mthret").shift(-1)
        later = later.sub(later.mean(axis=1), axis=0)
        found.append(signal(view).stack().corr(later.stack()))
    assert abs(np.mean(found)) < 3 * 0.014 / np.sqrt(10)  # about 5,000 values a world


def test_every_null_world_gets_accounts_of_its_own():
    first, again, second = (null_accounts(PANEL, seed).annual["at"] for seed in (1, 1, 2))
    assert first.equals(again) and not first.equals(second)


def test_a_cut_view_gets_no_later_links(monkeypatch):
    seen = []
    honest = engine.june_rule
    monkeypatch.setattr(engine, "june_rule", lambda annual, link, item: seen.append(link) or honest(annual, link, item))
    panel_accounts(spec_with("june", ["at"]), SMALL_SOURCE, SMALL[SMALL["yyyymm"] <= 197205])
    assert seen[0].table["yyyymm"].max() == 197205 and seen[0].months[-1] == 197205
