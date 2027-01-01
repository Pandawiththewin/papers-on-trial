"""What a case sees of the accounts, month by month, worked out by hand.

Total assets in the example, by fiscal year end:
  company a (stock 1)          June 1969 100, June 1970 110, June 1971 121, June 1972 150
  company b (stock 2, until February 1972)   December 1969 200, 1970 220, 1971 240
  company c (stock 2, from March 1972)       December 1971 500, 1972 600
  no company (stock 3)
  company d (stock 4, listed September 1971) March 1971 50, March 1972 60, March 1973 66
"""

from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from accounts_example import ANNUAL, HISTORY, PANEL, QUARTERLY, RULES, SOURCE, TOY, example_view, spec_with

from pot.api import last_december
from pot.data.accounts import case_accounts, panel_accounts, prepare_accounts
from pot.data.contract import ContractError
from pot.data.months import month_range
from pot.data.view import PanelView

ALL_MONTHS = month_range(197101, 197312)


def check_table(table, expected):
    """expected: {stock: [(first month, last month, value), ...]}; every other month must be blank."""
    wanted = pd.DataFrame(np.nan, index=pd.Index(ALL_MONTHS, name="yyyymm"), columns=pd.Index([1, 2, 3, 4], name="permno"))
    for permno, spans in expected.items():
        for first, last, value in spans:
            wanted.loc[first:last, permno] = value
    pd.testing.assert_frame_equal(table, wanted)


def test_the_june_rule_month_by_month():
    view = example_view(spec_with("june", ["at"]))
    # A year ending in calendar year y-1 counts from June of y through May of y+1.
    # Stock 1: June 1969 until May 1971, June 1970 from June 1971, June 1971 from June 1972, June 1972 from June 1973.
    # Stock 2: company b's 1969 until May 1971, its 1970 from June 1971 until the stock leaves it after February 1972.
    #   Company c's 1971 ended while the stock was still b's, so nothing until c's 1972 counts, from June 1973.
    # Stock 4: March 1971 is before its listing. March 1972 counts from June 1973.
    check_table(view.accounts("at"), {
        1: [(197101, 197105, 100), (197106, 197205, 110), (197206, 197305, 121), (197306, 197312, 150)],
        2: [(197101, 197105, 200), (197106, 197202, 220), (197306, 197312, 600)],
        4: [(197306, 197312, 60)],
    })  # fmt: skip
    # Twelve months earlier. Stock 2: in January and February 1972 the value of a year before was also company b's. From
    # March 1972 to February 1973 the stock was b's a year before and is c's now: blank, although b had values then.
    # From March 1973 the stock was c's in both months, but c had no usable value yet.
    check_table(view.accounts("at", months_ago=12), {
        1: [(197201, 197205, 100), (197206, 197305, 110), (197306, 197312, 121)],
        2: [(197201, 197202, 200)],
    })  # fmt: skip


def test_the_fixed_lag_month_by_month():
    view = example_view(spec_with("fixed_lag", ["at"]))
    # Stock 1: a June year counts from December of the same year. June 1972 is 17 months old in November 1973, then too old.
    # Stock 2: December years count from June, as above. Stock 4: March 1972 counts from September 1972.
    check_table(view.accounts("at"), {
        1: [(197101, 197111, 110), (197112, 197211, 121), (197212, 197311, 150)],
        2: [(197101, 197105, 200), (197106, 197202, 220), (197306, 197312, 600)],
        4: [(197209, 197308, 60), (197309, 197312, 66)],
    })  # fmt: skip
    check_table(view.accounts("at", months_ago=12), {
        1: [(197201, 197211, 110), (197212, 197311, 121), (197312, 197312, 150)],
        2: [(197201, 197202, 200)],
        4: [(197309, 197312, 60)],
    })  # fmt: skip


def test_a_quarter_with_a_late_announcement():
    view = example_view(spec_with(quarterly=["ibq"]))
    # March 1971, told in April: April to September. June 1971, told late, in October: October only, because
    # September 1971 is told in November. That one is used up to its greatest age, eight months: May 1972.
    check_table(view.accounts("ibq"), {1: [(197104, 197109, 10), (197110, 197110, 11), (197111, 197205, 12)]})
    check_table(view.accounts("ibq", 3), {1: [(197107, 197112, 10), (197201, 197201, 11), (197202, 197208, 12)]})


def test_both_parts_can_be_used_together():
    view = example_view(spec_with("fixed_lag", ["at"], ["ibq"]))
    assert view.accounts("at").loc[197104, 1] == 110
    assert view.accounts("ibq").loc[197104, 1] == 10


# What paper code can and cannot ask for


def test_an_undeclared_item_is_named_and_nothing_else():
    view = example_view(spec_with("june", ["at"]))
    for item in ("ibq", "gvkey", "datadate"):
        with pytest.raises(KeyError) as info:
            view.accounts(item)
        assert info.value.args == (item,)
    with pytest.raises(KeyError):
        view.wide("at")


def test_a_view_without_accounts_says_so():
    with pytest.raises(ValueError, match="no accounts"):
        PanelView(PANEL).accounts("at")


@pytest.mark.parametrize("months_ago", [-1, 1.0, True, "1"])
def test_months_ago_must_be_a_whole_number_not_below_zero(months_ago):
    with pytest.raises(ValueError, match="months_ago"):
        example_view(spec_with("june", ["at"])).accounts("at", months_ago)


def test_paper_code_gets_a_copy():
    view = example_view(spec_with("june", ["at"]))
    for months_ago in (0, 12):
        before = view.accounts("at", months_ago)
        mine = view.accounts("at", months_ago)
        mine.iloc[:, :] = 7.0
        pd.testing.assert_frame_equal(view.accounts("at", months_ago), before)


def test_a_view_refuses_accounts_of_other_months_or_stocks():
    spec = spec_with("june", ["at"])
    for months, stocks in ((ALL_MONTHS[:-1], [1, 2, 3, 4]), (ALL_MONTHS, [1, 2, 3])):
        with pytest.raises(ValueError, match="same months and stocks"):
            PanelView(PANEL, case_accounts(spec, SOURCE, months, stocks))


# Preparing


def test_the_tables_follow_the_months_and_stocks_asked_for():
    spec = spec_with("june", ["at"])
    whole = case_accounts(spec, SOURCE, ALL_MONTHS, [1, 2, 3, 4])
    part = case_accounts(spec, SOURCE, ALL_MONTHS[6:20], [2, 4])
    pd.testing.assert_frame_equal(part.value("at"), whole.value("at").loc[ALL_MONTHS[6:20], [2, 4]])
    assert part.items["at"].periods.loc[197107, 2] == pd.Timestamp("1970-12-31")


def test_months_or_stocks_the_source_does_not_have_are_an_error():
    spec = spec_with("june", ["at"])
    for months, stocks in ((ALL_MONTHS + [197401], [1]), (ALL_MONTHS, [1, 98765])):
        with pytest.raises(ValueError, match="were not prepared") as info:
            case_accounts(spec, SOURCE, months, stocks)
        assert "98765" not in str(info.value)


def test_the_standard_filters_are_applied():
    extra = pd.concat([ANNUAL, ANNUAL.assign(at=9e9, indfmt="FS")], ignore_index=True)
    extra_quarters = pd.concat([QUARTERLY, QUARTERLY.assign(ibq=9e9, curcdq="CAD")], ignore_index=True)
    source = prepare_accounts(extra, extra_quarters, HISTORY, PANEL, RULES, tiers=(1,))
    pd.testing.assert_frame_equal(source.annual, SOURCE.annual)
    pd.testing.assert_frame_equal(source.quarterly, SOURCE.quarterly)


def test_the_tiers_reach_the_link():
    # Stock 3 has the issuer part of company d only.
    history = HISTORY.assign(cusip=HISTORY["cusip"].replace({"X" * 8: "DDDDDD99", "D" * 8: "Y" * 8}))
    found = {tiers: prepare_accounts(ANNUAL, QUARTERLY, history, PANEL, RULES, tiers).link.wide()[3] for tiers in ((1,), (1, 2))}
    assert found[(1,)].isna().all() and (found[(1, 2)] == "g_d").any()


def test_quarterly_accounts_may_be_missing_until_a_case_needs_them():
    source = prepare_accounts(ANNUAL, None, HISTORY, PANEL, RULES, tiers=(1,))
    assert panel_accounts(spec_with("june", ["at"]), source, PANEL).value("at").loc[197101, 1] == 100
    with pytest.raises(ValueError, match="quarterly accounts"):
        panel_accounts(spec_with(quarterly=["ibq"]), source, PANEL)


def test_an_item_the_table_lacks_or_that_is_no_number_is_named_without_data():
    with pytest.raises(ContractError, match="ceq"):
        panel_accounts(spec_with("june", ["ceq"]), SOURCE, PANEL)
    wordy = replace(SOURCE, annual=SOURCE.annual.assign(notes="secret"))
    with pytest.raises(ContractError, match="notes") as info:
        panel_accounts(spec_with("june", ["notes"]), wordy, PANEL)
    assert "secret" not in str(info.value)


def test_a_case_that_declares_nothing_gets_nothing_and_one_that_does_needs_the_source():
    assert panel_accounts(TOY, SOURCE, PANEL) is None
    with pytest.raises(ValueError, match="declares accounts"):
        panel_accounts(spec_with("june", ["at"]), None, PANEL)


def test_moving_accounts_to_other_stock_numbers():
    accounts = case_accounts(spec_with("june", ["at"]), SOURCE, ALL_MONTHS, [1, 2, 3, 4])
    moved = accounts.moved({1: 4, 2: 1, 4: 2})
    assert list(moved.value("at").columns) == [1, 2, 4]
    for months_ago in (0, 12):
        for old, new in {1: 4, 2: 1, 4: 2}.items():
            was, now = accounts.value("at", months_ago)[old], moved.value("at", months_ago)[new]
            pd.testing.assert_series_equal(was, now, check_names=False)


# last_december


def test_last_december_by_hand():
    # Stock 1 has the number of the month as its value. Stock 2 starts in July 1970: its first December is 1970,
    # first used in June 1971. Stock 3 has no value in December 1970, and nothing older may stand in for it.
    months = pd.Index(month_range(196901, 197207), name="yyyymm")
    table = pd.DataFrame({1: months, 2: months, 3: months}, index=months, dtype=float).rename_axis(columns="permno")
    table.loc[:197006, 2] = np.nan
    table.loc[197012, 3] = np.nan
    wanted = table * np.nan
    wanted.loc[197006:197105] = 196912.0  # June 1970 to May 1971: December 1969
    wanted.loc[197106:197205] = 197012.0
    wanted.loc[197206:197207] = 197112.0
    wanted.loc[:197105, 2] = np.nan
    wanted.loc[197106:197205, 3] = np.nan
    pd.testing.assert_frame_equal(last_december(table), wanted)
