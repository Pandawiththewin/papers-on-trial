import numpy as np
import pandas as pd
import pytest

from pot.api import cumulative_return
from pot.data.view import PanelView


def one_stock(months, returns) -> PanelView:
    return PanelView(pd.DataFrame({"permno": 1, "yyyymm": months, "mthret": returns}))


def test_window_of_two_months_skipping_the_latest():
    view = one_stock([200001, 200002, 200003, 200004], [0.10, 0.20, -0.50, 0.00])
    out = cumulative_return(view, first_lag=2, last_lag=1)[1]
    assert np.isnan(out.loc[200002]), "only one of the two months exists"
    assert out.loc[200003] == pytest.approx(1.10 * 1.20 - 1)
    assert out.loc[200004] == pytest.approx(1.20 * 0.50 - 1)


def test_min_months_allows_a_shorter_history():
    view = one_stock([200001, 200002, 200003], [0.10, 0.20, -0.50])
    out = cumulative_return(view, first_lag=2, last_lag=1, min_months=1)[1]
    assert out.loc[200002] == pytest.approx(0.10)


def test_a_missing_month_is_not_silently_skipped():
    view = one_stock([200001, 200003, 200004], [0.10, 0.30, 0.00])
    out = cumulative_return(view, first_lag=2, last_lag=1)[1]
    assert np.isnan(out.loc[200004]), "the window is 200002 and 200003, and 200002 is missing"


def test_a_total_loss_month_gives_minus_one_not_missing():
    view = one_stock([200001, 200002, 200003, 200004], [0.10, -1.00, 0.20, 0.00])
    out = cumulative_return(view, first_lag=2, last_lag=1)[1]
    assert out.loc[200003] == pytest.approx(-1.0), "1.10 * 0.00 - 1"
    assert out.loc[200004] == pytest.approx(-1.0), "0.00 * 1.20 - 1"


def test_lags_must_be_ordered():
    view = one_stock([200001, 200002], [0.10, 0.20])
    with pytest.raises(ValueError):
        cumulative_return(view, first_lag=1, last_lag=2)
