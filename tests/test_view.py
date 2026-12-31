import numpy as np
import pandas as pd
import pytest

from pot.data.view import PanelView


def gappy_panel() -> pd.DataFrame:
    # Month 200002 is missing for every stock.
    return pd.DataFrame(
        {
            "permno": [1, 1, 2, 2],
            "yyyymm": [200001, 200003, 200001, 200003],
            "mthret": [0.10, 0.30, 0.01, 0.03],
        }
    )


def test_calendar_is_complete_even_when_a_month_is_missing():
    view = PanelView(gappy_panel())
    assert view.months == [200001, 200002, 200003]
    wide = view.wide("mthret")
    assert list(wide.index) == [200001, 200002, 200003]
    assert wide.loc[200002].isna().all()
    assert wide.loc[200003, 1] == pytest.approx(0.30)


def test_shift_follows_the_calendar_not_row_position():
    lagged = PanelView(gappy_panel()).wide("mthret").shift(1)
    assert np.isnan(lagged.loc[200003, 1]), "one month before 200003 is the missing 200002, not 200001"
    assert lagged.loc[200002, 1] == pytest.approx(0.10)


def test_wide_flag_is_false_where_there_is_no_row():
    panel = gappy_panel()
    flags = PanelView(panel).wide_flag(panel["mthret"] > 0.05)
    assert flags.dtypes.eq(bool).all()
    assert bool(flags.loc[200001, 1]) is True
    assert bool(flags.loc[200001, 2]) is False
    assert not flags.loc[200002].any()


def test_unknown_column_is_rejected():
    with pytest.raises(KeyError):
        PanelView(gappy_panel()).wide("nope")
