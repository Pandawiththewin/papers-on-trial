"""The look-ahead checks: each counter by hand, then a pinned matrix of planted bugs."""

from dataclasses import replace

import pandas as pd
import pytest
from test_fundamentals_link import company, link, simple
from test_fundamentals_timing import quarterly

from pot.data.months import add_months
from pot.data.view import PanelView
from pot.fundamentals.checks import check_accounts_poison, check_accounts_truncation, check_availability
from pot.fundamentals.filters import standard_annual, standard_quarterly
from pot.fundamentals.link import build_link, company_periods
from pot.fundamentals.planted import PLANTED
from pot.fundamentals.rules import load_fundamentals_rules
from pot.fundamentals.timing import by_announcement, fixed_lag, june_rule
from pot.synth.accounts import CASES, make_accounts
from pot.synth.world import make_world

RULES = load_fundamentals_rules()

# One stock, listed from January 1969 to September 1974, and one company.
STOCK = simple(1, "A", "1969-01-15", "1974-09-20")
ONE = link([STOCK], [company("g1", "A")])


def raw(*rows):
    """rows: (year end, datafmt, value)"""
    ends, formats, values = zip(*rows, strict=True)
    return pd.DataFrame({"gvkey": "g1", "datadate": pd.to_datetime(list(ends)), "datafmt": formats, "at": values}).astype({"at": float})


ACCOUNTS = raw(("1970-12-31", "STD", 10), ("1970-12-31", "SUMM_STD", 12), ("1971-12-31", "STD", 11))
STANDARD = ACCOUNTS[ACCOUNTS["datafmt"] == "STD"]


def availability(aligned, rule="fixed_lag", table=ACCOUNTS, item="at"):
    return check_availability(aligned, table, item, rule, ONE, STOCK, RULES)


def with_cell(aligned, month, value, period):
    values, periods = aligned.values.copy(), aligned.periods.copy()
    values.loc[month, 1], periods.loc[month, 1] = value, pd.Timestamp(period)
    return replace(aligned, values=values, periods=periods)


def counts(report):
    return (report.outside_dates, report.not_in_accounts, report.too_early, report.too_old)


def test_honest_tables_pass_and_the_cells_are_counted():
    report = availability(fixed_lag(STANDARD, ONE, "at", RULES))
    assert report.passed and report.cells_checked == 24  # June 1971 to May 1973
    assert availability(june_rule(STANDARD, ONE, "at"), "june").passed


@pytest.mark.parametrize(
    ("month", "value", "period", "expected"),
    [
        (197105, 10, "1970-12-31", (0, 0, 1, 0)),  # one month before June 1971
        (197306, 11, "1971-12-31", (0, 0, 0, 1)),  # 18 months old
        (197106, 12, "1970-12-31", (0, 0, 1, 0)),  # the restated value exists only from June 1972
        (197106, 99, "1970-12-31", (0, 1, 0, 0)),  # no such value in the accounts
        (197106, 10, "1969-12-31", (0, 1, 0, 0)),  # the right value under the wrong period
        (197410, 11, "1971-12-31", (1, 0, 0, 0)),  # the stock ended in September 1974
        (197106, 10, "1968-12-31", (1, 0, 0, 0)),  # accounts from before the listing
    ],
)
def test_one_wrong_cell_is_counted_once_under_the_right_name(month, value, period, expected):
    report = availability(with_cell(fixed_lag(STANDARD, ONE, "at", RULES), month, value, period))
    assert counts(report) == expected and not report.passed


def test_a_value_without_a_period_is_a_failure():
    aligned = with_cell(fixed_lag(STANDARD, ONE, "at", RULES), 197201, 10, None)
    assert counts(availability(aligned)) == (0, 1, 0, 0)


def test_the_june_rule_is_checked_by_its_own_dates():
    march = raw(("1970-03-31", "STD", 10))
    # September 1970 is right under the fixed lag and nine months early under the June rule.
    lagged = fixed_lag(march, ONE, "at", RULES)
    assert availability(lagged, "fixed_lag", march).passed
    report = availability(lagged, "june", march)
    assert counts(report) == (0, 0, 9, 0)  # September 1970 to May 1971 are early; June to August 1971 are fine


def test_announcements_are_checked_by_their_own_dates():
    quarters = quarterly([("1971-03-31", "1971-04-20", 10), ("1971-06-30", None, 11)]).assign(datafmt="STD")
    aligned = by_announcement(quarters, ONE, "atq", RULES)
    assert availability(aligned, "announcement", quarters, "atq").passed
    assert counts(availability(with_cell(aligned, 197103, 10, "1971-03-31"), "announcement", quarters, "atq")) == (0, 0, 1, 0)
    assert counts(availability(with_cell(aligned, 197108, 11, "1971-06-30"), "announcement", quarters, "atq")) == (0, 0, 1, 0)


def test_no_value_at_all_is_an_error_not_a_pass():
    with pytest.raises(ValueError, match="no values"):
        availability(fixed_lag(STANDARD.iloc[:0], ONE, "at", RULES))


def test_unknown_rule_is_refused():
    with pytest.raises(ValueError, match="rule"):
        availability(fixed_lag(STANDARD, ONE, "at", RULES), "july")


def honest_build(table):
    return fixed_lag(table[table["datafmt"] == "STD"], ONE, "at", RULES)


@pytest.mark.parametrize("check", [check_accounts_truncation, check_accounts_poison])
def test_cuts_that_prove_nothing_are_errors(check):
    items = {"items": ("at",)} if check is check_accounts_poison else {}
    with pytest.raises(ValueError, match="no cut"):
        check(honest_build, ACCOUNTS, "fixed_lag", [], RULES, **items)
    with pytest.raises(ValueError, match="remove"):
        check(honest_build, ACCOUNTS, "fixed_lag", [197106, 197306], RULES, **items)
    with pytest.raises(ValueError, match="no values"):
        check(honest_build, ACCOUNTS, "fixed_lag", [197101], RULES, **items)


def test_the_cut_itself_may_be_used():
    # December 1971 is usable from June 1972: a cut at May removes it, a cut at June does not.
    def peek(table):
        aligned = honest_build(table)
        return replace(aligned, values=aligned.values.shift(-1), periods=aligned.periods.shift(-1))

    assert check_accounts_truncation(honest_build, ACCOUNTS, "fixed_lag", [197106, 197205], RULES).passed
    report = check_accounts_truncation(peek, ACCOUNTS, "fixed_lag", [197205], RULES)
    assert (report.cuts_failed, report.cells_changed) == (1, 2)  # one value and its period


# The planted bugs, in a world with every awkward case

PANEL = make_world(seed=3, n_stocks=36, n_months=156)
MADE = make_accounts(PANEL, seed=3, cases=CASES)
VIEW = PanelView(PANEL)
PERIODS = company_periods(standard_annual(MADE.annual), standard_quarterly(MADE.quarterly))
LINK = build_link(MADE.history, PERIODS, VIEW.months, VIEW.wide("mthret").columns, RULES)
CUTS = VIEW.months[48:-19:3]  # a changed fiscal year hides a report for three months, so do not step further than that

HONEST = {
    "june": ("june", MADE.annual, "at", lambda table: june_rule(standard_annual(table), LINK, "at")),
    "fixed_lag": ("fixed_lag", MADE.annual, "at", lambda table: fixed_lag(standard_annual(table), LINK, "at", RULES)),
    "announcement": ("announcement", MADE.quarterly, "atq", lambda table: by_announcement(standard_quarterly(table), LINK, "atq", RULES)),
}
TABLES = {"june": (MADE.annual, "at"), "fixed_lag": (MADE.annual, "at"), "announcement": (MADE.quarterly, "atq")}
BUGS = {
    name: (rule, *TABLES[rule], lambda table, bug=bug: bug(table, LINK, MADE.history, RULES)) for name, (rule, bug) in PLANTED.items()
}
# Which checks catch which bug. If a change moves an entry, look at why.
CAUGHT_BY = {
    "joins_on_fiscal_year": {"availability", "truncation", "poison"},
    "period_end_as_availability": {"availability", "truncation", "poison"},
    "restated_row_too_early": {"availability", "truncation", "poison"},
    "no_greatest_age": {"availability"},
    "link_outside_dates": {"availability"},
    "last_row_per_fiscal_year": {"truncation"},
    "ignores_the_announcement": {"availability", "truncation", "poison"},
    "missing_announcement_as_known": {"availability", "truncation", "poison"},
}


def failed_checks(rule, table, item, build):
    reports = {
        "availability": check_availability(build(table), table, item, rule, LINK, MADE.history, RULES),
        "truncation": check_accounts_truncation(build, table, rule, CUTS, RULES),
        "poison": check_accounts_poison(build, table, rule, CUTS, RULES, items=(item,)),
    }
    return {name for name, report in reports.items() if not report.passed}


@pytest.mark.parametrize("name", HONEST)
def test_honest_rules_are_caught_by_nothing(name):
    assert failed_checks(*HONEST[name]) == set()


def test_every_planted_bug_is_in_the_matrix():
    assert set(CAUGHT_BY) == set(PLANTED)


@pytest.mark.parametrize("name", PLANTED)
def test_catch_matrix(name):
    assert failed_checks(*BUGS[name]) == CAUGHT_BY[name]


@pytest.mark.parametrize(
    ("name", "counter"),
    [("joins_on_fiscal_year", "too_early"), ("period_end_as_availability", "too_early"), ("restated_row_too_early", "too_early"),
     ("no_greatest_age", "too_old"), ("link_outside_dates", "outside_dates"), ("ignores_the_announcement", "too_early"),
     ("missing_announcement_as_known", "too_early")],
)  # fmt: skip
def test_availability_names_the_reason(name, counter):
    rule, table, item, build = BUGS[name]
    assert getattr(check_availability(build(table), table, item, rule, LINK, MADE.history, RULES), counter) > 0


def test_reports_hold_counts_only():
    rule, table, item, build = BUGS["restated_row_too_early"]
    report = check_availability(build(table), table, item, rule, LINK, MADE.history, RULES)
    assert all(type(value) is int for value in vars(report).values())


def test_the_cuts_cover_the_change_of_fiscal_year():
    (permno,) = MADE.planted["changed_year_end"]
    changed = standard_annual(MADE.annual)
    changed = changed[changed["gvkey"].isin(LINK.table.loc[LINK.table["permno"] == permno, "gvkey"])]
    short = changed.loc[changed["fyear"].duplicated(keep="last"), "datadate"].iloc[0]
    first_use = add_months(short.year * 100 + short.month, 6)
    assert {first_use, add_months(first_use, 1), add_months(first_use, 2)} & set(CUTS)
