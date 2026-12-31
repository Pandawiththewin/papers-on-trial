"""When an accounting value becomes usable. Paper code never works out such a date itself.

A value dated month t is known at the end of month t. In every rule the
newest period that is usable in a month is the one that counts, even when
the item is blank in it: an older value is never brought back.

A report belongs to the stock its company was linked to when the period
ended, and is used only while the stock is still linked to that company. So
accounts from before a stock was listed are never used.
"""

from dataclasses import dataclass

import pandas as pd

from pot.data.months import month_index
from pot.fundamentals.calendar import month_numbers, one_row_per_month, to_yyyymm
from pot.fundamentals.link import Link
from pot.fundamentals.rules import FundamentalsRules

JUNE = 5  # months after January


@dataclass(frozen=True)
class Aligned:
    """One row per month, one column per stock, as PanelView.wide gives them."""

    values: pd.DataFrame
    periods: pd.DataFrame  # the fiscal period end each value came from


def _align(table: pd.DataFrame, link: Link, item: str, first: pd.Series, last: pd.Series) -> Aligned:
    """Each row's value from month number first to last, newest period first."""
    if item not in table.columns:
        raise KeyError(item)
    rows = pd.DataFrame(
        {
            "gvkey": table["gvkey"],
            "period": table["datadate"],
            "value": table[item].astype(float),
            "yyyymm": to_yyyymm(month_numbers(table["datadate"])).astype("int64"),
            "first": first.astype("int64"),
            "last": last.astype("int64").clip(upper=month_index(link.months[-1])),
        }
    )
    # Two rows for one period: the one usable first stands, so a later row never changes an earlier month.
    rows = rows.sort_values("first", kind="stable").drop_duplicates(["gvkey", "period"])
    rows["first"] = rows["first"].clip(lower=month_index(link.months[0]))
    rows = rows.merge(link.table, on=["gvkey", "yyyymm"]).drop(columns="yyyymm")
    cells = one_row_per_month(rows, "first", "last")
    cells["yyyymm"] = to_yyyymm(cells["month"])
    cells = cells.merge(link.table, on=["permno", "yyyymm", "gvkey"])
    cells = cells.sort_values("period", kind="stable").drop_duplicates(["permno", "yyyymm"], keep="last")
    cells = cells.dropna(subset="value")

    def wide(column: str) -> pd.DataFrame:
        return cells.pivot(index="yyyymm", columns="permno", values=column).reindex(
            index=pd.Index(link.months, name="yyyymm"), columns=pd.Index(link.permnos, name="permno")
        )

    return Aligned(values=wide("value").astype(float), periods=wide("period").astype(table["datadate"].dtype))


def june_rule(annual: pd.DataFrame, link: Link, item: str) -> Aligned:
    """The fiscal year ending in calendar year y-1 is used from June of year y through May of y+1.

    The calendar year is that of the year end itself, not Compustat's fyear.
    Of two year ends in one calendar year the later one is used.
    """
    first = (annual["datadate"].dt.year + 1) * 12 + JUNE
    return _align(annual, link, item, first, first + 11)


def fixed_lag(annual: pd.DataFrame, link: Link, item: str, rules: FundamentalsRules) -> Aligned:
    """Usable fixed_lag_months after the year end, until a newer year is, and up to the greatest age."""
    ended = month_numbers(annual["datadate"])
    return _align(annual, link, item, ended + rules.fixed_lag_months, ended + rules.fixed_lag_max_age_months)


def by_announcement(quarterly: pd.DataFrame, link: Link, item: str, rules: FundamentalsRules) -> Aligned:
    """Usable from the month after the announcement month, until a newer quarter is, and up to the greatest age.

    Without an announcement date: quarterly_fallback_lag_months after the
    quarter end. An announcement dated before the quarter ended is taken to
    be in the month it ended. Of two fiscal labels for one quarter that
    became known together, the later label is used.
    """
    quarterly = quarterly.sort_values(["fyearq", "fqtr"], ascending=False, kind="stable")
    ended = month_numbers(quarterly["datadate"])
    announced = month_numbers(quarterly["rdq"]).clip(lower=ended) + 1
    first = announced.fillna(ended + rules.quarterly_fallback_lag_months)
    return _align(quarterly, link, item, first, ended + rules.quarterly_max_age_months)
