from functools import cache

import pandas as pd
import pytest

from pot.data.months import add_months
from pot.fundamentals.contract import validate_annual, validate_history, validate_quarterly
from pot.fundamentals.filters import standard_annual, standard_history, standard_quarterly
from pot.synth.accounts import ANNUAL_ITEMS, CASES, QUARTERLY_ITEMS, company_id, make_accounts
from pot.synth.world import make_world
from pot.vault.scan import is_cusip

PANEL = make_world(seed=3, n_stocks=36, n_months=168)
PLAIN = make_accounts(PANEL, seed=3)


@cache  # the tests only read the tables
def made(*cases):
    return make_accounts(PANEL, seed=3, cases=cases)


def yyyymm(dates):
    return dates.dt.year * 100 + dates.dt.month


def of(table, permno):
    return table[table["gvkey"] == company_id(permno)]


def test_same_seed_gives_identical_tables_and_another_seed_does_not():
    again, other = make_accounts(PANEL, seed=3), make_accounts(PANEL, seed=4)
    for name in ("annual", "quarterly", "history"):
        pd.testing.assert_frame_equal(getattr(PLAIN, name), getattr(again, name))
    assert not PLAIN.annual["at"].equals(other.annual["at"])


def test_plain_tables_satisfy_the_contracts_and_the_filters_remove_nothing():
    validate_annual(PLAIN.annual, items=ANNUAL_ITEMS)
    validate_quarterly(PLAIN.quarterly, items=QUARTERLY_ITEMS)
    validate_history(PLAIN.history)
    assert len(standard_annual(PLAIN.annual)) == len(PLAIN.annual)
    assert len(standard_quarterly(PLAIN.quarterly)) == len(PLAIN.quarterly)
    assert len(standard_history(PLAIN.history)) == len(PLAIN.history)


def test_the_history_fits_the_panel_and_some_stocks_have_several_records():
    lives = PLAIN.history.groupby("permno").agg(first=("securitybegdt", "first"), last=("securityenddt", "first"))
    months = PANEL.groupby("permno")["yyyymm"].agg(["min", "max"])
    assert yyyymm(lives["first"]).equals(months["min"].rename("first").astype(yyyymm(lives["first"]).dtype))
    assert yyyymm(lives["last"]).equals(months["max"].rename("last").astype(yyyymm(lives["last"]).dtype))
    assert (PLAIN.history["permno"].value_counts() > 1).any()


def test_identifiers_have_real_shapes():
    codes = PLAIN.annual["cusip"].unique()
    assert len(codes) == 36 and all(is_cusip(code) for code in codes)
    assert (PLAIN.history["cusip"].str.len() == 8).all()


def test_accounts_begin_before_the_listing_and_the_fourth_quarter_equals_the_year():
    first = PLAIN.annual.groupby("gvkey")["datadate"].min()
    begins = PLAIN.history.drop_duplicates("permno").set_index("permno")["securitybegdt"]
    assert all(first[company_id(permno)] < begin for permno, begin in begins.items())
    both = PLAIN.annual.merge(PLAIN.quarterly, on=["gvkey", "datadate"])
    assert len(both) == len(PLAIN.annual)
    assert (both["at"] == both["atq"]).all() and (both["fqtr"] == 4).all() and (both["fyear"] == both["fyearq"]).all()
    wait = (PLAIN.quarterly["rdq"] - PLAIN.quarterly["datadate"]).dt.days
    assert wait.between(20, 75).all()


@pytest.mark.parametrize("case", CASES)
def test_each_case_changes_only_its_own_stocks(case):
    accounts = made(case)
    assert set(accounts.planted) == {case} and accounts.planted[case]
    touched = {company_id(permno) for permno in accounts.planted[case]}
    for name in ("annual", "quarterly"):
        ours, plain = getattr(accounts, name), getattr(PLAIN, name)
        rest = [table[table["gvkey"].isin({company_id(p) for p in PANEL["permno"]} - touched)].reset_index(drop=True) for table in (ours, plain)]
        pd.testing.assert_frame_equal(*rest)


def test_unknown_case_is_refused():
    with pytest.raises(ValueError, match="unknown"):
        made("surprise")


def test_all_cases_fit_in_one_world_on_different_stocks():
    planted = made(*CASES).planted
    special = [permno for case, permnos in planted.items() if case != "mixed_year_ends" for permno in permnos]
    assert len(special) == len(set(special))


def test_a_world_too_small_for_the_cases_is_refused():
    with pytest.raises(ValueError, match="stocks"):
        make_accounts(make_world(seed=1, n_stocks=5, n_months=180), seed=1, cases=CASES)


def test_identifier_change():
    accounts = made("identifier_change")
    (permno,) = accounts.planted["identifier_change"]
    old, new = accounts.history.loc[accounts.history["permno"] == permno, "cusip"]
    assert old != new and set(of(accounts.annual, permno)["cusip"].str[:8]) == {new}


def test_share_classes():
    accounts = made("share_classes")
    first, second = accounts.planted["share_classes"]
    records = accounts.history.drop_duplicates("permno").set_index("permno")
    assert records.loc[first, "permco"] == records.loc[second, "permco"]
    assert records.loc[first, "cusip"][:6] == records.loc[second, "cusip"][:6]
    assert records.loc[first, "cusip"] != records.loc[second, "cusip"]
    assert len(of(accounts.annual, first)) and not len(of(accounts.annual, second))


def test_identifier_reuse():
    accounts = made("identifier_reuse")
    first, second = accounts.planted["identifier_reuse"]
    records = accounts.history.set_index("permno")
    old = records.loc[first].iloc[0]
    new = accounts.history[accounts.history["permno"] == second].iloc[0]
    assert old["cusip"] == new["cusip"] and old["secinfoenddt"] < new["secinfostartdt"]


def test_no_match():
    accounts = made("no_match")
    (permno,) = accounts.planted["no_match"]
    assert not set(of(accounts.annual, permno)["cusip"].str[:8]) & set(accounts.history["cusip"])


def test_duplicate_rows_are_removed_by_the_filters():
    accounts = made("duplicate_rows")
    assert len(accounts.annual) > len(PLAIN.annual) and len(accounts.quarterly) > len(PLAIN.quarterly)
    pd.testing.assert_frame_equal(standard_annual(accounts.annual), PLAIN.annual)
    pd.testing.assert_frame_equal(standard_quarterly(accounts.quarterly), PLAIN.quarterly)


def test_restated_rows_come_second_and_are_removed_by_the_filters():
    accounts = made("restated")
    (permno,) = accounts.planted["restated"]
    rows = of(accounts.annual, permno)
    pairs = rows.pivot(index="datadate", columns="datafmt", values="at")
    assert (pairs["SUMM_STD"] > pairs["STD"]).all()
    assert (rows.groupby("datadate")["datafmt"].last() == "SUMM_STD").all()
    pd.testing.assert_frame_equal(standard_annual(accounts.annual), PLAIN.annual)


def test_year_ends():
    accounts = made("mixed_year_ends", "changed_year_end")
    assert set(accounts.annual["datadate"].dt.month) == {1, 3, 6, 9, 12}
    (permno,) = accounts.planted["changed_year_end"]
    rows = of(accounts.annual, permno)
    assert list(dict.fromkeys(rows["datadate"].dt.month)) == [12, 3]
    assert rows["fyear"].duplicated().sum() == 1  # the short year has the label of the year before it


def test_missing_announcement_dates():
    accounts = made("missing_announcement")
    (permno,) = accounts.planted["missing_announcement"]
    missing = accounts.quarterly["rdq"].isna()
    assert missing.sum() > 4 and set(accounts.quarterly.loc[missing, "gvkey"]) == {company_id(permno)}


def test_late_and_stopped_accounts():
    accounts = made("late_accounts", "stopped_accounts")
    lives = accounts.history.drop_duplicates("permno").set_index("permno")
    (late,), (stopped,) = accounts.planted["late_accounts"], accounts.planted["stopped_accounts"]
    begins, ends = int(yyyymm(lives["securitybegdt"])[late]), int(yyyymm(lives["securityenddt"])[stopped])
    assert yyyymm(of(accounts.annual, late)["datadate"]).min() >= add_months(begins, 36)
    assert yyyymm(of(accounts.annual, stopped)["datadate"]).max() <= add_months(ends, -36)


def test_successor_company():
    accounts = made("successor_company")
    (permno,) = accounts.planted["successor_company"]
    old, new = accounts.history.loc[accounts.history["permno"] == permno, "cusip"]
    owners = accounts.annual.drop_duplicates("gvkey").set_index(accounts.annual.drop_duplicates("gvkey")["cusip"].str[:8])["gvkey"]
    assert owners[old] != owners[new]
