"""Every timing rule worked out by hand, with the dates written out."""

from dataclasses import replace

import pandas as pd
import pytest
from test_fundamentals_link import MONTHS, company, link, security, simple

from pot.data.months import month_range
from pot.fundamentals.rules import load_fundamentals_rules
from pot.fundamentals.timing import by_announcement, fixed_lag, june_rule

RULES = load_fundamentals_rules()
ONE = link([simple(1, "A")], [company("g1", "A", 1967, 1976)])


def annual(ends, at, gvkey="g1"):
    return pd.DataFrame({"gvkey": gvkey, "datadate": pd.to_datetime(ends), "at": at}).astype({"at": float})


def quarterly(rows, gvkey="g1"):
    """rows: (quarter end, announcement date or None, value)"""
    ends, told, values = zip(*rows, strict=True)
    frame = pd.DataFrame({"gvkey": gvkey, "datadate": pd.to_datetime(list(ends)), "rdq": pd.to_datetime(list(told)), "atq": values})
    return frame.astype({"atq": float}).assign(fyearq=frame["datadate"].dt.year, fqtr=frame["datadate"].dt.quarter)


def runs(aligned, permno=1):
    """The column as {value: (first month, last month)}. Fails if a value comes back after a break."""
    column = aligned.values[permno].dropna()
    found = {}
    for value, months in column.groupby(column):
        assert list(months.index) == month_range(months.index[0], months.index[-1])
        found[value] = (months.index[0], months.index[-1])
    return found


# The June rule


def test_june_rule_december_year_end():
    # The year ending December 1970 ends in calendar year 1970: June 1971 to May 1972.
    table = annual(["1970-12-31", "1971-12-31"], [10, 11])
    assert runs(june_rule(table, ONE, "at")) == {10: (197106, 197205), 11: (197206, 197305)}


def test_june_rule_march_year_end():
    # The year ending March 1970 also ends in calendar year 1970, so it waits for June 1971 as well.
    assert runs(june_rule(annual(["1970-03-31"], [10]), ONE, "at")) == {10: (197106, 197205)}


def test_june_rule_uses_the_last_of_two_year_ends_in_one_calendar_year():
    table = annual(["1970-03-31", "1970-12-31"], [10, 11])
    assert runs(june_rule(table, ONE, "at")) == {11: (197106, 197205)}


def test_june_rule_oldest_use_is_28_months_after_a_january_year_end():
    only = annual(["1970-01-31"], [10])  # and no other accounts, so the link itself must last that long
    found = link([simple(1, "A")], [only.assign(cusip="A" * 8 + "0")])
    assert runs(june_rule(only, found, "at")) == {10: (197106, 197205)}


# The fixed lag


def test_fixed_lag_december_year_end():
    # December 1970 plus six months is June 1971. The next year replaces it in June 1972.
    table = annual(["1970-12-31", "1971-12-31"], [10, 11])
    assert runs(fixed_lag(table, ONE, "at", RULES)) == {10: (197106, 197205), 11: (197206, 197305)}


def test_fixed_lag_march_year_end():
    # March 1970 plus six months is September 1970; the greatest age, 17 months, is reached in August 1971.
    assert runs(fixed_lag(annual(["1970-03-31"], [10]), ONE, "at", RULES)) == {10: (197009, 197108)}


def test_fixed_lag_reads_the_lag_and_the_greatest_age_from_the_rules():
    rules = replace(RULES, fixed_lag_months=4, fixed_lag_max_age_months=5)
    assert runs(fixed_lag(annual(["1970-12-31"], [10]), ONE, "at", rules)) == {10: (197104, 197105)}


def test_fixed_lag_after_a_change_of_year_end():
    # December 1970 is usable from June 1971; the short year to March 1971 replaces it in September 1971.
    table = annual(["1970-12-31", "1971-03-31"], [10, 11])
    assert runs(fixed_lag(table, ONE, "at", RULES)) == {10: (197106, 197108), 11: (197109, 197208)}


def test_a_stock_whose_company_stops_reporting_loses_its_value():
    # The last accounts, December 1971, are dropped after May 1973 although the stock trades on.
    assert runs(fixed_lag(annual(["1971-12-31"], [10]), ONE, "at", RULES)) == {10: (197206, 197305)}


def test_the_newest_report_counts_even_when_the_item_is_blank_in_it():
    aligned = fixed_lag(annual(["1970-12-31", "1971-12-31"], [10, None]), ONE, "at", RULES)
    assert runs(aligned) == {10: (197106, 197205)}
    assert aligned.periods[1].notna().equals(aligned.values[1].notna())


# Quarters


def test_quarter_with_an_announcement_date():
    # The quarter to March 1971, announced on 20 April, is known at the end of April. The next, announced on 2 August, at the end of August.
    table = quarterly([("1971-03-31", "1971-04-20", 10), ("1971-06-30", "1971-08-02", 11)])
    assert runs(by_announcement(table, ONE, "atq", RULES)) == {10: (197104, 197107), 11: (197108, 197202)}


@pytest.mark.parametrize("day", ["1971-04-01", "1971-04-30"])
def test_the_day_within_the_announcement_month_does_not_matter(day):
    assert runs(by_announcement(quarterly([("1971-03-31", day, 10)]), ONE, "atq", RULES)) == {10: (197104, 197111)}


def test_the_announcement_lag_comes_from_the_rules():
    table = quarterly([("1971-03-31", "1971-04-20", 10), ("1971-06-30", None, 11)])
    found = runs(by_announcement(table, ONE, "atq", replace(RULES, announcement_lag_months=1)))
    assert found == {10: (197105, 197108), 11: (197109, 197202)}  # the fallback lag is not moved by it


def test_quarter_without_an_announcement_date_uses_its_own_lag():
    # March 1971 plus three months is June 1971; plus the greatest age, eight months, November 1971.
    table = quarterly([("1971-03-31", None, 10)])
    assert runs(by_announcement(table, ONE, "atq", RULES)) == {10: (197106, 197111)}


def test_a_late_announcement_never_brings_back_an_older_quarter():
    table = quarterly([("1971-03-31", "1971-09-10", 10), ("1971-06-30", "1971-07-20", 11)])
    assert runs(by_announcement(table, ONE, "atq", RULES)) == {11: (197107, 197202)}


def test_an_announcement_dated_before_the_quarter_ended_waits_for_the_quarter_to_end():
    table = quarterly([("1971-03-31", "1971-02-10", 10)])
    assert runs(by_announcement(table, ONE, "atq", RULES)) == {10: (197103, 197111)}


def test_a_quarter_announced_too_late_is_never_used():
    assert runs(by_announcement(quarterly([("1971-03-31", "1971-12-10", 10)]), ONE, "atq", RULES)) == {}


def test_one_quarter_with_two_rows_keeps_what_was_known_first():
    table = pd.concat([quarterly([("1971-03-31", "1971-07-10", 11)]), quarterly([("1971-03-31", "1971-04-20", 10)])])
    assert runs(by_announcement(table, ONE, "atq", RULES)) == {10: (197104, 197111)}


def test_one_quarter_with_two_labels_known_together_keeps_the_later_label():
    rows = [quarterly([("1971-03-31", "1971-04-20", value)]).assign(fyearq=year) for value, year in ((10, 1970), (11, 1971))]
    for order in (rows, rows[::-1]):
        assert runs(by_announcement(pd.concat(order), ONE, "atq", RULES)) == {11: (197104, 197111)}


# The link


def test_accounts_from_before_the_stock_was_listed_are_never_used():
    listed = link([simple(1, "A", "1971-02-10")], [company("g1", "A")])
    table = annual(["1970-12-31", "1971-12-31"], [10, 11])
    assert runs(june_rule(table, listed, "at")) == {11: (197206, 197305)}
    assert runs(fixed_lag(table, listed, "at", RULES)) == {11: (197206, 197305)}


def test_values_stop_with_the_stock():
    ended = link([simple(1, "A", "1969-01-15", "1971-09-10")], [company("g1", "A")])
    assert runs(fixed_lag(annual(["1970-12-31"], [10]), ended, "at", RULES)) == {10: (197106, 197109)}


def test_each_month_uses_the_company_linked_in_that_month():
    # The stock passes from company g_a to company g_b in March 1972.
    stock = security(1, ("1969-01-15", "1976-12-31"), ("A", "1969-01-15", "1972-03-09"), ("B", "1972-03-10", "1976-12-31"))
    both = link([stock], [company("g_a", "A"), company("g_b", "B")])
    table = pd.concat(
        [annual(["1970-12-31", "1971-12-31"], [10, 11], "g_a"), annual(["1971-12-31", "1972-12-31"], [20, 21], "g_b")]
    )
    # g_a stops counting after February 1972. g_b's 1971 accounts ended while the stock was still g_a's.
    assert runs(fixed_lag(table, both, "at", RULES)) == {10: (197106, 197202), 21: (197306, 197405)}


def test_accounts_from_before_the_first_month_asked_for_are_used():
    # December 1969 plus six months is June 1970, and the table starts in January 1970.
    older = link([simple(1, "A", "1960-01-15")], [company("g1", "A")])
    table = annual(["1968-12-31", "1969-12-31"], [9, 10])
    assert runs(fixed_lag(table, older, "at", RULES)) == {9: (197001, 197005), 10: (197006, 197105)}


# Shape


def test_both_tables_have_the_panel_shape_and_the_period_says_where_a_value_came_from():
    two = link([simple(1, "A"), simple(2, "B")], [company("g1", "A")])
    aligned = fixed_lag(annual(["1970-12-31"], [10]), two, "at", RULES)
    for wide in (aligned.values, aligned.periods):
        assert list(wide.index) == MONTHS and list(wide.columns) == [1, 2]
        assert (wide.index.name, wide.columns.name) == ("yyyymm", "permno")
        assert wide[2].isna().all()
    assert aligned.periods.loc[197106, 1] == pd.Timestamp("1970-12-31")
    assert pd.isna(aligned.periods.loc[197105, 1])
    assert (aligned.values.dtypes == float).all()


def test_an_unknown_item_is_named():
    with pytest.raises(KeyError, match="sales"):
        june_rule(annual(["1970-12-31"], [10]), ONE, "sales")


def test_no_accounts_at_all_gives_empty_tables_of_the_right_shape():
    aligned = june_rule(annual(["1970-12-31"], [10]).iloc[:0], ONE, "at")
    assert aligned.values.shape == aligned.periods.shape == (len(MONTHS), 1)
    assert aligned.values.isna().all(axis=None)
