"""Helpers for per-paper signal code. The only pot module such code may import."""

import numpy as np
import pandas as pd

from pot.data.view import PanelView


def cumulative_return(view: PanelView, first_lag: int, last_lag: int, min_months: int | None = None) -> pd.DataFrame:
    """Compounded return over months t-first_lag .. t-last_lag, for every month t.

    first_lag >= last_lag >= 0. With first_lag=11 and last_lag=1 this is the
    usual momentum window that skips the most recent month. A month counts
    only if its return exists; by default every month in the window must.
    """
    if not first_lag >= last_lag >= 0:
        raise ValueError("need first_lag >= last_lag >= 0")
    window = first_lag - last_lag + 1
    needed = window if min_months is None else min_months
    growth = np.log1p(view.wide("mthret"))
    total = growth.shift(last_lag).rolling(window, min_periods=needed).sum()
    return np.expm1(total)
