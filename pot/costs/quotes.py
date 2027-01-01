# Built and tested on made-up data. Not part of version 1.
"""The monthly quoted spread from daily closing bids and asks."""

import pandas as pd

from pot.costs.rules import CostRules
from pot.data.months import month_range

QUOTE_COLUMNS = ["permno", "dlycaldt", "dlydelflg", "dlybid", "dlyask"]


class QuoteError(ValueError):
    """The daily table does not match the contract. Messages never carry data values."""


def _validate(daily: pd.DataFrame) -> None:
    missing = sorted(set(QUOTE_COLUMNS) - set(daily.columns))
    if missing:
        raise QuoteError(f"missing columns: {missing}")
    if not len(daily):
        raise QuoteError("the daily table has no rows")
    if not pd.api.types.is_integer_dtype(daily["permno"]):
        raise QuoteError("column permno must be integer")
    if not pd.api.types.is_datetime64_any_dtype(daily["dlycaldt"]):
        raise QuoteError("column dlycaldt must be a date")
    undated = int(daily["dlycaldt"].isna().sum())
    if undated:
        raise QuoteError(f"column dlycaldt is missing in {undated} rows")
    for name in ("dlybid", "dlyask"):
        if not pd.api.types.is_float_dtype(daily[name]):
            raise QuoteError(f"column {name} must be float")
    unknown = int((~daily["dlydelflg"].isin(["N", "Y"])).sum())
    if unknown:
        raise QuoteError(f"column dlydelflg is neither N nor Y in {unknown} rows")


def monthly_quoted_spread(daily: pd.DataFrame, rules: CostRules) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The FULL quoted spread as a decimal, and the number of valid days, both wide.

    A day is valid if its row carries no delisting return, the bid is above
    zero, the ask is above the bid, and the spread divided by the middle of
    the quotes is at most rules.max_spread. The monthly value is the mean
    over valid days, or missing with fewer than rules.min_valid_days.
    """
    _validate(daily)
    daily = daily.reset_index(drop=True)
    rows = daily.loc[daily["dlydelflg"] == "N", QUOTE_COLUMNS]
    duplicates = int(rows.duplicated(["permno", "dlycaldt"]).sum())
    if duplicates:
        raise QuoteError(f"{duplicates} duplicate (permno, dlycaldt) rows")
    month = daily["dlycaldt"].dt.year * 100 + daily["dlycaldt"].dt.month
    months = pd.Index(month_range(month.min(), month.max()), name="yyyymm")
    permnos = pd.Index(sorted(daily["permno"].unique()), name="permno")

    bid, ask = rows["dlybid"], rows["dlyask"]
    spread = (ask - bid) / ((ask + bid) / 2.0)
    valid = (bid > 0) & (ask > bid) & (spread <= rules.max_spread)
    groups = spread[valid].groupby([month[rows.index][valid], rows.loc[valid, "permno"]])
    count = groups.size().unstack(fill_value=0).reindex(index=months, columns=permnos, fill_value=0).astype(int)
    mean = groups.mean().unstack().reindex(index=months, columns=permnos)
    return mean.where(count >= rules.min_valid_days), count
