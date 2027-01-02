# Built and tested on made-up data. Not part of version 1.
"""Look-ahead checks for accounting values.

The dates here are worked out again from the raw rows, on purpose without
the functions in pot.fundamentals.timing, so that one mistake cannot hide
in both. The link is held fixed in every check: it is built with hindsight
(see pot.fundamentals.link), and no check here can show otherwise.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.battery.truncation import TruncationReport, count_changed
from pot.fundamentals.link import Link
from pot.fundamentals.rules import FundamentalsRules
from pot.fundamentals.timing import Aligned
from pot.fundamentals.usable import months_of, usable_months

ABSURD = -9.9e9


@dataclass(frozen=True)
class AvailabilityReport:
    """Counts only. A wrong cell is counted once, under the first name that fits."""

    cells_checked: int
    outside_dates: int  # the month, or the period end, lies outside the stock's own dates
    not_in_accounts: int  # the linked company has no such value for that period
    too_early: int  # the value was not known yet under the rule
    too_old: int  # the value was past the rule's last month

    @property
    def passed(self) -> bool:
        return self.outside_dates + self.not_in_accounts + self.too_early + self.too_old == 0


def check_availability(
    aligned: Aligned, table: pd.DataFrame, item: str, rule: str, link: Link, history: pd.DataFrame, rules: FundamentalsRules
) -> AvailabilityReport:
    """Trace every value back to a raw row that was known in its month.

    table is the raw table, before the filters, so that a restated row can be
    recognised as one. history gives the stocks' own dates, apart from the link.
    """
    cells = aligned.values.stack().dropna().rename("value").rename_axis(["yyyymm", "permno"]).reset_index()
    if cells.empty:
        raise ValueError("there are no values to check")
    periods = aligned.periods.stack().dropna().rename("period").rename_axis(["yyyymm", "permno"]).reset_index()
    cells = cells.merge(periods, on=["yyyymm", "permno"], how="left")
    cells["month"] = 12 * (cells["yyyymm"] // 100) + cells["yyyymm"] % 100

    lives = history.drop_duplicates("permno").set_index("permno")
    begins, ends = (cells["permno"].map(months_of(lives[name])) for name in ("securitybegdt", "securityenddt"))
    ended = months_of(cells["period"])
    outside = (cells["month"] < begins) | (cells["month"] > ends) | (ended < begins) | (ended > ends) | begins.isna()

    source = table[["gvkey", "datadate", item]].join(usable_months(table, rule, rules)).dropna(subset=item)
    source = source.rename(columns={"datadate": "period", item: "value"})
    found = cells.reset_index(names="cell").merge(link.table, on=["permno", "yyyymm"]).merge(source, on=["gvkey", "period", "value"])
    known = found["known"] <= found["month"]
    fresh = known & (found["month"] <= found["last"])
    in_accounts, was_known, was_fresh = (cells.index.isin(found.loc[rows, "cell"]) for rows in (found.index, known, fresh))
    return AvailabilityReport(
        cells_checked=len(cells),
        outside_dates=int(outside.sum()),
        not_in_accounts=int((~outside & ~in_accounts).sum()),
        too_early=int((~outside & in_accounts & ~was_known).sum()),
        too_old=int((~outside & was_known & ~was_fresh).sum()),
    )


def _numeric_tables(result) -> list[pd.DataFrame]:
    if isinstance(result, pd.DataFrame):
        return [result]
    days = result.periods.to_numpy().astype("datetime64[D]")
    numbers = np.where(np.isnat(days), np.nan, days.astype("int64"))
    return [result.values, pd.DataFrame(numbers, index=result.periods.index, columns=result.periods.columns)]


def _compare(build, table, rule, cut_months, rules, changed_table) -> TruncationReport:
    cuts = [int(cut) for cut in cut_months]
    if not cuts:
        raise ValueError("no cut months given")
    known = usable_months(table, rule, rules)["known"]
    limits = [12 * (cut // 100) + cut % 100 for cut in cuts]
    if max(limits) >= known.max():
        raise ValueError("every cut month must remove at least one row")
    full = _numeric_tables(build(table.copy()))  # a copy, in case the code edits its input
    if not full[0].loc[: max(cuts)].notna().any(axis=None):
        raise ValueError("there are no values up to the last cut month")
    failed = changed = 0
    for cut, limit in zip(cuts, limits, strict=True):
        part = _numeric_tables(build(changed_table(known > limit)))
        differing = sum(count_changed(whole, piece.loc[:cut], cut) for whole, piece in zip(full, part, strict=True))
        failed += differing > 0
        changed += differing
    return TruncationReport(cuts_checked=len(cuts), cuts_failed=failed, cells_changed=changed)


def check_accounts_truncation(build, table: pd.DataFrame, rule: str, cut_months, rules: FundamentalsRules) -> TruncationReport:
    """Drop every raw row that was not known by the cut month; nothing up to that month may change.

    build takes the raw table and returns an Aligned or a wide table made
    from one. Use every month, or steps of at most three: a report hidden by
    a later one can be missing for as little as three months.
    """
    return _compare(build, table, rule, cut_months, rules, lambda later: table[~later])


def check_accounts_poison(
    build, table: pd.DataFrame, rule: str, cut_months, rules: FundamentalsRules, items: tuple[str, ...]
) -> TruncationReport:
    """The same, with the later rows kept and their items replaced by one absurd value."""

    def poisoned(later: pd.Series) -> pd.DataFrame:
        return table.assign(**{item: table[item].mask(later, ABSURD) for item in items})

    return _compare(build, table, rule, cut_months, rules, poisoned)
