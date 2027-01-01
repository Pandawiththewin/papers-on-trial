# Built and tested on made-up data. Not part of version 1.
"""From when to when a raw accounting row may be used, for the look-ahead checks only.

Worked out from the raw rows, on purpose without the functions in
pot.fundamentals.timing, so that one mistake cannot hide in both.
"""

import numpy as np
import pandas as pd

from pot.fundamentals.rules import FundamentalsRules

RULES = ("june", "fixed_lag", "announcement")


def months_of(dates: pd.Series) -> pd.Series:
    return 12 * dates.dt.year + dates.dt.month


def usable_months(table: pd.DataFrame, rule: str, rules: FundamentalsRules) -> pd.DataFrame:
    """For each raw row, the first month it was known and the last month it may be used: columns known, last.

    Months are counted as 12 * year + month. A row in any data format but the
    standard one is a restatement: it is taken to have come out with the next
    year's report, restated_delay_months later.
    """
    if rule not in RULES:
        raise ValueError(f"rule must be one of {RULES}")
    ended = months_of(table["datadate"])
    if rule == "june":
        known = 12 * (table["datadate"].dt.year + 1) + 6
        last = 12 * (table["datadate"].dt.year + 2) + 5
    elif rule == "fixed_lag":
        known = ended + rules.fixed_lag_months
        last = ended + rules.fixed_lag_max_age_months
    else:
        told = months_of(table["rdq"])
        known = (np.maximum(told, ended) + rules.announcement_lag_months).where(told.notna(), ended + rules.quarterly_fallback_lag_months)
        last = ended + rules.quarterly_max_age_months
    delay = rules.restated_delay_months * (table["datafmt"] != "STD")
    return pd.DataFrame({"known": known + delay, "last": last}, index=table.index)
