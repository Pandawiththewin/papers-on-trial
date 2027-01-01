import random

import numpy as np
import pandas as pd
import pytest

from pot.battery.separate import CannotBeHalved, check_can_be_halved, check_separate, count_moved, half_panels
from pot.data.view import PanelView
from pot.synth.world import make_world

PANEL = make_world(seed=3, n_stocks=40, n_months=48)
STOCKS = sorted(int(permno) for permno in PANEL["permno"].unique())


def momentum(data):
    return data.wide("mthret").rolling(6).sum()


def test_each_draw_gives_two_halves_that_cover_every_stock_once():
    halves = list(half_panels(PANEL, 3, random.Random(1)))
    assert len(halves) == 6
    for first, second in zip(halves[::2], halves[1::2]):
        assert sorted([*first.names, *second.names]) == STOCKS
        assert abs(len(first.names) - len(second.names)) <= 1
    assert len({frozenset(half.names) for half in halves}) == 6


def test_a_half_holds_whole_histories_under_other_numbers_of_the_same_half():
    for half in half_panels(PANEL, 2, random.Random(1)):
        assert sorted(half.names.values()) == sorted(half.names)
        assert all(new != old for old, new in half.names.items())
        assert sorted(half.panel["permno"].unique()) == sorted(half.names)
        for old, new in half.names.items():
            before = PANEL[PANEL["permno"] == old].drop(columns="permno").reset_index(drop=True)
            after = half.panel[half.panel["permno"] == new].drop(columns="permno").reset_index(drop=True)
            pd.testing.assert_frame_equal(before, after)


def test_a_half_is_in_the_usual_order_and_covers_the_same_months():
    for half in half_panels(PANEL, 5, random.Random(2)):
        order = half.panel.sort_values(["permno", "yyyymm"], ignore_index=True)
        pd.testing.assert_frame_equal(half.panel, order)
        assert PanelView(half.panel).months == PanelView(PANEL).months


def test_halves_are_drawn_again_until_both_cover_the_first_month():
    first = PANEL["yyyymm"].min()
    starters = PANEL.loc[PANEL["yyyymm"] == first, "permno"].iloc[:2]
    late = PANEL[(PANEL["yyyymm"] > first) | PANEL["permno"].isin(starters)]
    for half in half_panels(late, 20, random.Random(4)):
        assert half.panel["yyyymm"].min() == first


def test_a_panel_that_cannot_be_halved_is_an_error_without_data():
    with pytest.raises(ValueError, match="cannot be halved"):
        list(half_panels(PANEL[PANEL["permno"].isin(STOCKS[:3])], 1, random.Random(1)))
    first = PANEL["yyyymm"].min()
    starter = PANEL.loc[PANEL["yyyymm"] == first, "permno"].iloc[0]
    one_early = PANEL[(PANEL["yyyymm"] > first) | (PANEL["permno"] == starter)]
    with pytest.raises(ValueError, match="cannot be halved"):
        list(half_panels(one_early, 1, random.Random(1)))


@pytest.mark.parametrize("starters,enders,stocks,fine", [(2, 2, 4, True), (1, 2, 40, False), (2, 1, 40, False), (2, 2, 3, False)])
def test_whether_a_panel_can_be_halved_is_known_without_drawing(starters, enders, stocks, fine):
    """Two stocks in the first month, two in the last and four in all are enough, whoever they are."""
    rows = [(stock, month) for stock in range(1, stocks + 1) for month in range(200001, 200007)
            if (month > 200001 or stock <= starters) and (month < 200006 or stock > stocks - enders)]  # fmt: skip
    panel = pd.DataFrame(rows, columns=["permno", "yyyymm"])
    if fine:
        check_can_be_halved(panel)
        assert len(list(half_panels(panel, 20, random.Random(1)))) == 40
        return
    for attempt in (lambda: check_can_be_halved(panel), lambda: next(half_panels(panel, 1, random.Random(1)))):
        with pytest.raises(CannotBeHalved, match="cannot be halved"):
            attempt()


def test_values_are_compared_exactly_and_missing_ones_must_match():
    full = pd.DataFrame({1: [1.0, np.nan], 2: [3.0, 4.0]}, index=[200001, 200002])
    names = {1: 2, 2: 1}
    moved = pd.DataFrame({2: [1.0, np.nan], 1: [3.0, 4.0]}, index=[200001, 200002])
    assert count_moved(full, moved, names) == 0
    assert count_moved(full, moved + 1e-15, names) > 0
    assert count_moved(full, moved.fillna(0.0), names) == 1
    assert count_moved(full, moved.drop(columns=2), names) == 1
    assert count_moved(full, moved.iloc[:1], names) == 1
    assert count_moved(full.iloc[:1], moved, names) == 1
    assert count_moved(full, full, names) == 4


def test_the_calendar_and_a_stocks_own_history_may_be_used():
    def signal(data):
        x = momentum(data)
        x.iloc[20:22] = np.nan  # months by position on the calendar
        return x.where(data.wide("shrout") > 50_000)  # a stock's own size

    report = check_separate(signal, PANEL)
    assert report.passed
    assert (report.runs, report.runs_failed, report.cells_changed) == (6, 0, 0)


def largest(data):
    size = data.wide("mthprc") * data.wide("shrout")
    return size.eq(size.max(axis=1), axis=0)


@pytest.mark.parametrize(
    "signal",
    [
        lambda data: momentum(data).rank(axis=1),
        # The spy is recognised by its history, so changing the numbers alone would not show it.
        lambda data: momentum(data).mul(np.sign(data.wide("mthret").where(largest(data)).sum(axis=1)), axis=0),
        lambda data: momentum(data).loc[:, data.wide("mthret").columns != STOCKS[7]],
        lambda data: momentum(data).iloc[:, 1:],
        lambda data: momentum(data) * (len(data.wide("mthret").columns) - 39),
    ],
    ids=["rank", "spy", "number", "position", "count"],
)
def test_a_signal_that_looks_beyond_the_stock_is_found(signal):
    assert not check_separate(signal, PANEL).passed


def test_a_signal_that_edits_its_data_leaves_the_panel_alone():
    def signal(data):
        data._panel["mthret"] = 0.0
        return data.wide("mthret")

    before = PANEL.copy()
    check_separate(signal, PANEL)
    pd.testing.assert_frame_equal(PANEL, before)


def test_an_empty_signal_is_not_a_pass():
    report = check_separate(lambda data: data.wide("mthret") * np.nan, PANEL)
    assert (report.values_compared, report.cells_changed, report.passed) == (0, 0, False)


def test_no_halves_is_an_error():
    with pytest.raises(ValueError):
        check_separate(momentum, PANEL, halves=0)
