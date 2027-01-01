import shutil

import numpy as np
import pandas as pd
import pytest

from pot.battery.poison import POSITIVE_COLUMNS, check_poison, poison_after
from pot.data.contract import validate_monthly
from pot.synth.world import make_world
from pot.trial import runner

CASE = "cases/toy_momentum"
PANEL = make_world(seed=5, n_stocks=60, n_months=48)
CUTS = [196406, 196501, 196511]


def make_case(tmp_path, source, weighting="equal"):
    shutil.copy(f"{CASE}/spec.yaml", tmp_path / "spec.yaml")
    text = (tmp_path / "spec.yaml").read_text(encoding="utf-8")
    (tmp_path / "spec.yaml").write_text(text.replace("weighting: equal", f"weighting: {weighting}"), encoding="utf-8")
    (tmp_path / "signal.py").write_text(source, encoding="utf-8")
    return tmp_path


NUMBERS = ["mthret", "mthretx", "mthprc", "shrout", "mthvol"]


@pytest.mark.parametrize("column", [*NUMBERS, "mthdelflg"])
def test_poison_changes_one_column_after_the_cut_only(column):
    panel = PANEL.copy()
    panel.loc[panel.index[-1], column] = np.nan
    before = panel.copy()
    bad = poison_after(panel, 196501, column)
    pd.testing.assert_frame_equal(panel, before)
    validate_monthly(bad)
    later = panel["yyyymm"] > 196501
    pd.testing.assert_frame_equal(bad[~later], panel[~later])
    pd.testing.assert_frame_equal(bad.drop(columns=column), panel.drop(columns=column))
    was, now = panel.loc[later, column], bad.loc[later, column]
    assert (was.isna() == now.isna()).all()
    assert (was.dropna() != now.dropna()).all()
    if column == "mthdelflg":
        assert set(now.dropna()) == {"Y", "N"} and (was == "Y").sum() == (now == "N").sum()
        return
    assert np.isfinite(now.dropna()).all()
    if column in POSITIVE_COLUMNS:
        assert (now.dropna() > 0).all()


@pytest.mark.parametrize("weighting", ["equal", "value"])
def test_honest_case_passes(tmp_path, weighting):
    source = "from pot.api import cumulative_return\ndef compute_signal(data):\n    return cumulative_return(data, 11, 1)\n"
    report = check_poison(make_case(tmp_path, source, weighting), PANEL, CUTS)
    assert report.passed
    assert (report.cuts_checked, report.columns_checked) == (3, 6)
    assert (report.failures, report.cells_changed) == (0, 0)
    assert report.rows_compared > 0


@pytest.mark.parametrize("column", NUMBERS)
def test_a_peek_into_any_column_is_caught(tmp_path, column):
    source = f"def compute_signal(data):\n    x = data.wide('{column}')\n    return x * x.mean()\n"
    report = check_poison(make_case(tmp_path, source), PANEL, CUTS)
    assert not report.passed
    assert report.failures > 0 and report.cells_changed > 0


@pytest.mark.parametrize("column", NUMBERS[1:])
def test_a_one_month_peek_at_anything_but_the_return_earned_is_caught(tmp_path, column):
    """Next month's return without dividends says nearly as much as the return itself."""
    source = f"def compute_signal(data):\n    return data.wide('{column}').shift(-1)\n"
    assert check_poison(make_case(tmp_path, source), PANEL, CUTS).failures == 3


def test_a_peek_at_who_is_delisted_next_month_is_caught(tmp_path):
    source = (
        "def compute_signal(data):\n"
        "    leaves = (data.wide('mthdelflg') == 'Y').shift(-1, fill_value=False)\n"
        "    return data.wide('mthret').mask(leaves, -1.0)\n"
    )
    assert check_poison(make_case(tmp_path, source), PANEL, CUTS).failures == 3


def test_an_engine_that_weights_with_next_months_value_is_caught(tmp_path, monkeypatch):
    honest = runner.long_short_detail
    monkeypatch.setattr(runner, "long_short_detail", lambda **kw: honest(**{**kw, "me": kw["me"].shift(-1)}))
    source = "def compute_signal(data):\n    return data.wide('mthret')\n"
    assert check_poison(make_case(tmp_path, source, "value"), PANEL, CUTS).failures == 6


def test_comparing_no_rows_is_not_a_pass(tmp_path):
    source = "def compute_signal(data):\n    return data.wide('mthret') * float('nan')\n"
    report = check_poison(make_case(tmp_path, source), PANEL, CUTS)
    assert report.rows_compared == 0
    assert not report.passed


def test_bad_cuts_are_errors():
    with pytest.raises(ValueError):
        check_poison(CASE, PANEL, [])
    with pytest.raises(ValueError):
        check_poison(CASE, PANEL, [196406, int(PANEL["yyyymm"].max())])
