# Built and tested on made-up data. Not part of version 1.
"""Look-ahead and timing bugs in the handling of accounts, kept so the checks can be tried on them.

These functions are wrong on purpose. Each takes a raw table, the honest
link, the security history and the rules, and returns total assets. The
table is the annual one, or the quarterly one for the announcement rule.
"""

import pandas as pd

from pot.fundamentals.calendar import month_numbers
from pot.fundamentals.filters import STANDARD_FLAGS, standard_annual, standard_quarterly
from pot.fundamentals.link import build_link, company_periods
from pot.fundamentals.timing import JUNE, Aligned, align_periods, by_announcement, fixed_lag


def joins_on_fiscal_year(annual, link, history, rules) -> Aligned:
    """The June rule by fyear: a year ending in January to May is used a year too early."""
    table = standard_annual(annual)
    first = (table["fyear"] + 1) * 12 + JUNE
    return align_periods(table, link, "at", first, first + 11)


def period_end_as_availability(annual, link, history, rules) -> Aligned:
    table = standard_annual(annual)
    ended = month_numbers(table["datadate"])
    return align_periods(table, link, "at", ended, ended + 11)


def restated_row_too_early(annual, link, history, rules) -> Aligned:
    """Forgets the data-format filter and keeps the last row, which is the restated one."""
    others = {column: value for column, value in STANDARD_FLAGS.items() if column != "datafmt"}
    keep = annual["curcd"] == "USD"
    for column, value in others.items():
        keep &= annual[column] == value
    return fixed_lag(annual[keep].drop_duplicates(["gvkey", "datadate"], keep="last"), link, "at", rules)


def no_greatest_age(annual, link, history, rules) -> Aligned:
    aligned = fixed_lag(standard_annual(annual), link, "at", rules)
    return Aligned(values=aligned.values.ffill(), periods=aligned.periods.ffill())


def link_outside_dates(annual, link, history, rules) -> Aligned:
    """Matches the identifiers and forgets the stock's first and last date."""
    table = standard_annual(annual)
    endless = history.assign(securitybegdt=pd.Timestamp("1900-01-01"), securityenddt=pd.Timestamp("2100-12-31"))
    return fixed_lag(table, build_link(endless, company_periods(table), link.months, link.permnos, rules), "at", rules)


def last_row_per_fiscal_year(annual, link, history, rules) -> Aligned:
    """After a change of year end, a later report removes an earlier one before the later one is out."""
    table = standard_annual(annual).sort_values("datadate")
    return fixed_lag(table.drop_duplicates(["gvkey", "fyear"], keep="last"), link, "at", rules)


def ignores_the_announcement(quarterly, link, history, rules) -> Aligned:
    """Uses a quarter as soon as it ends."""
    table = standard_quarterly(quarterly)
    ended = month_numbers(table["datadate"])
    return align_periods(table, link, "atq", ended, ended + rules.quarterly_max_age_months)


def missing_announcement_as_known(quarterly, link, history, rules) -> Aligned:
    """Fills a missing announcement date with the quarter end."""
    table = standard_quarterly(quarterly)
    return by_announcement(table.assign(rdq=table["rdq"].fillna(table["datadate"])), link, "atq", rules)


# Name to the rule the bug pretends to follow, and the function.
PLANTED = {
    "joins_on_fiscal_year": ("june", joins_on_fiscal_year),
    "period_end_as_availability": ("fixed_lag", period_end_as_availability),
    "restated_row_too_early": ("fixed_lag", restated_row_too_early),
    "no_greatest_age": ("fixed_lag", no_greatest_age),
    "link_outside_dates": ("fixed_lag", link_outside_dates),
    "last_row_per_fiscal_year": ("fixed_lag", last_row_per_fiscal_year),
    "ignores_the_announcement": ("announcement", ignores_the_announcement),
    "missing_announcement_as_known": ("announcement", missing_announcement_as_known),
}
