# Built and tested on made-up data. Not part of version 1.
"""Month arithmetic on whole columns. A month number counts months since year 0, as in pot.data.months."""

import numpy as np
import pandas as pd


def month_numbers(dates: pd.Series) -> pd.Series:
    """The month number of each date. A missing date gives a missing number."""
    return dates.dt.year * 12 + dates.dt.month - 1


def to_yyyymm(numbers):
    return numbers // 12 * 100 + numbers % 12 + 1


def one_row_per_month(table: pd.DataFrame, first: str, last: str) -> pd.DataFrame:
    """Repeat each row for every month number from column first to column last, in a new column, month."""
    if not table.index.is_unique:
        raise ValueError("the table needs a unique row index")
    lengths = (table[last] - table[first] + 1).clip(lower=0).to_numpy(dtype="int64")
    long = table.loc[table.index.repeat(lengths)]
    steps = np.arange(lengths.sum()) - np.repeat(lengths.cumsum() - lengths, lengths)
    return long.assign(month=long[first].to_numpy(dtype="int64") + steps).reset_index(drop=True)
