"""Our own asset growth, by hand and end to end, and its comparison with a reference signal."""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from test_fundamentals_checks import CUTS, LINK, MADE, PANEL, VIEW
from test_fundamentals_link import company, link, security, simple
from test_fundamentals_timing import annual

from pot.data.months import month_range
from pot.fundamentals.checks import check_accounts_poison, check_accounts_truncation, check_availability
from pot.fundamentals.filters import standard_annual
from pot.fundamentals.link import build_link, company_periods
from pot.fundamentals.rules import load_fundamentals_rules
from pot.fundamentals.timing import fixed_lag
from pot.fundamentals.validate import asset_growth, compare_with_reference

RULES = load_fundamentals_rules()
ONE = link([simple(1, "A")], [company("g1", "A")])


# Asset growth


def test_asset_growth_by_hand():
    # Assets 100 (1970), 110 (1971), 99 (1972): growth is known from June 1972 and changes in June 1973.
    table = annual(["1970-12-31", "1971-12-31", "1972-12-31"], [100, 110, 99])
    growth = asset_growth(table, ONE, RULES)[1].dropna()
    assert list(growth.index) == month_range(197206, 197405)
    assert growth.loc[:197305].to_numpy() == pytest.approx(0.10)
    assert growth.loc[197306:].to_numpy() == pytest.approx(-0.10)


def test_growth_from_nothing_is_missing():
    table = annual(["1970-12-31", "1971-12-31"], [0, 110])
    assert asset_growth(table, ONE, RULES).isna().all(axis=None)


def test_growth_never_compares_two_companies():
    stock = security(1, ("1969-01-15", "1976-12-31"), ("A", "1969-01-15", "1972-12-31"), ("B", "1973-01-01", "1976-12-31"))
    both = link([stock], [company("g_a", "A"), company("g_b", "B")])
    table = pd.concat([
        annual(["1970-12-31", "1971-12-31"], [100, 110], "g_a"), annual(["1973-12-31", "1974-12-31"], [500, 600], "g_b"),
    ])  # fmt: skip
    growth = asset_growth(table, both, RULES)[1].dropna()
    assert list(growth.index) == month_range(197206, 197212) + month_range(197506, 197605)
    assert growth.loc[197506:].to_numpy() == pytest.approx(0.20)


# The comparison, on 4 stocks over 1975 to 1977


def own_signal():
    months = month_range(197501, 197712)
    return pd.DataFrame(0.10, index=pd.Index(months, name="yyyymm"), columns=pd.Index([1, 2, 3, 4], name="permno"))


def reference_from(wide):
    return wide.stack().dropna().rename("reference").reset_index()


def test_an_identical_reference_passes_and_the_first_year_is_not_used():
    report = compare_with_reference(own_signal(), reference_from(own_signal()), RULES)
    assert report.passed
    assert (report.reference_months, report.common_months, report.agreeing_months, report.own_only_months) == (96, 96, 96, 0)
    assert (report.coverage, report.agreement) == (1.0, 1.0)
    assert list(report.by_year.index) == [1976, 1977]


def test_shares_by_hand():
    own, reference = own_signal(), own_signal()
    own.loc[197601:197606, 1] = np.nan  # 6 of the reference's 96 are missing from ours
    reference.loc[197701:197703, 2] = np.nan  # 3 of ours are missing from the reference, which has 93
    reference.loc[197701:197709, 3] = 0.11  # 9 disagree
    report = compare_with_reference(own, reference_from(reference), RULES)
    assert (report.reference_months, report.common_months, report.own_only_months) == (93, 87, 3)
    assert report.coverage == pytest.approx(87 / 93)
    assert report.agreement == pytest.approx(78 / 87)
    assert report.by_year.loc[1976, "coverage"] == pytest.approx(42 / 48)
    assert report.by_year.loc[1977, "agreement"] == pytest.approx(36 / 45)
    assert report.coverage_ok and not report.agreement_ok and not report.passed


def test_stocks_and_months_we_do_not_have_count_against_coverage():
    own = own_signal()
    more = reference_from(own.assign(**{"5": 0.1}).set_axis([1, 2, 3, 4, 5], axis=1).rename_axis(columns="permno"))
    later = pd.DataFrame({"yyyymm": [197801], "permno": [1], "reference": [0.1]})
    report = compare_with_reference(own, pd.concat([more, later]), RULES)
    assert (report.reference_months, report.common_months) == (121, 96)


@pytest.mark.parametrize(("reference", "agrees"), [(0.100009, True), (0.10002, False), (-0.1, False)])
def test_the_tolerance_is_a_share_of_the_reference(reference, agrees):
    report = compare_with_reference(own_signal(), reference_from(own_signal() * 0 + reference), RULES)
    assert report.agreement == float(agrees)


def test_nothing_in_common_fails():
    own = own_signal()
    report = compare_with_reference(own * np.nan, reference_from(own), RULES)
    assert (report.coverage, report.agreement, report.passed) == (0.0, 0.0, False)


def test_a_reference_without_usable_rows_or_with_repeated_rows_is_an_error():
    reference = reference_from(own_signal())
    with pytest.raises(ValueError, match="no reference values after"):
        compare_with_reference(own_signal(), reference[reference["yyyymm"] < 197600], RULES)
    with pytest.raises(ValueError, match="96 repeated") as info:
        compare_with_reference(own_signal(), pd.concat([reference, reference[reference["yyyymm"] > 197600]]), RULES)
    assert "0.1" not in str(info.value)
    with pytest.raises(ValueError, match="missing columns"):
        compare_with_reference(own_signal(), reference.drop(columns="permno"), RULES)


@pytest.mark.parametrize(
    ("removed", "altered", "coverage_ok", "agreement_ok"),
    [(0.05, 0.02, True, True), (0.15, 0.02, False, True), (0.05, 0.05, True, False)],
)
def test_a_known_share_of_rows_removed_and_altered_is_found_again(removed, altered, coverage_ok, agreement_ok):
    rng = np.random.default_rng(0)
    months = pd.Index(month_range(197601, 198512), name="yyyymm")
    truth = pd.DataFrame(rng.normal(0.1, 0.2, (120, 100)), index=months, columns=pd.RangeIndex(100, name="permno"))
    cells = rng.permutation(truth.size)
    ours, reference = truth.to_numpy().ravel().copy(), truth.to_numpy().ravel().copy()
    ours[cells[: round(removed * truth.size)]] = np.nan
    reference[cells[-round(altered * truth.size) :]] += 0.5
    ours, reference = (pd.DataFrame(v.reshape(truth.shape), index=truth.index, columns=truth.columns) for v in (ours, reference))
    report = compare_with_reference(ours, reference_from(reference), RULES)
    assert report.coverage == pytest.approx(1 - removed)
    assert report.agreement == pytest.approx(1 - altered / (1 - removed))
    assert (report.coverage_ok, report.agreement_ok) == (coverage_ok, agreement_ok)


# End to end: made-up world, accounts, filters, link, timing, asset growth


def growth_from_raw(table):
    return asset_growth(standard_annual(table), LINK, RULES)


def test_asset_growth_in_a_made_up_world_passes_every_check():
    growth = growth_from_raw(MADE.annual)
    assert growth.shape == VIEW.wide("mthret").shape and growth.columns.equals(VIEW.wide("mthret").columns)
    assert growth.notna().sum().sum() > 2_000
    assets = fixed_lag(standard_annual(MADE.annual), LINK, "at", RULES)
    assert check_availability(assets, MADE.annual, "at", "fixed_lag", LINK, MADE.history, RULES).passed
    assert check_accounts_truncation(growth_from_raw, MADE.annual, "fixed_lag", CUTS, RULES).passed
    assert check_accounts_poison(growth_from_raw, MADE.annual, "fixed_lag", CUTS, RULES, items=("at",)).passed


def test_awkward_cases_flow_through_to_the_values():
    assets = fixed_lag(standard_annual(MADE.annual), LINK, "at", RULES).values
    companies = LINK.wide()
    planted = MADE.planted
    lives = PANEL.groupby("permno")["yyyymm"].agg(["min", "max"])
    (changed,), (unmatched,) = planted["identifier_change"], planted["no_match"]
    first_class, second_class = planted["share_classes"]
    old_owner, new_owner = planted["identifier_reuse"]
    (successor,), (stopped,), (late,) = planted["successor_company"], planted["stopped_accounts"], planted["late_accounts"]

    assert companies[changed].loc[lives.loc[changed, "min"] : lives.loc[changed, "max"]].notna().all()
    assert assets[unmatched].isna().all() and assets[second_class].isna().all() and assets[first_class].notna().any()
    assert companies[old_owner].nunique() == companies[new_owner].nunique() == 1
    assert companies[old_owner].dropna().iloc[0] != companies[new_owner].dropna().iloc[0]
    assert companies[successor].nunique() == 2 and assets[successor].notna().any()
    last_value, first_value = assets[stopped].last_valid_index(), assets[late].first_valid_index()
    assert last_value < lives.loc[stopped, "max"] - 300  # at least three years before the stock ends
    assert first_value >= lives.loc[late, "min"] + 500  # at least five years after it starts


def test_a_wrong_link_fails_the_comparison():
    """The reference is right; our link is made from a history whose identifiers are handed to the wrong stocks."""
    rules = replace(RULES, validation_after_year=1965)
    reference = reference_from(growth_from_raw(MADE.annual))
    assert compare_with_reference(growth_from_raw(MADE.annual), reference, rules).passed
    shuffled = MADE.history.assign(cusip=MADE.history["cusip"].to_numpy()[::-1])
    table = standard_annual(MADE.annual)
    wrong = build_link(shuffled, company_periods(table), LINK.months, LINK.permnos, rules)
    report = compare_with_reference(asset_growth(table, wrong, rules), reference, rules)
    assert not report.agreement_ok and report.agreement < 0.2
