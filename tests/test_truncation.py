import pytest

from pot.api import cumulative_return
from pot.battery.truncation import check_truncation
from pot.synth.world import make_world

PANEL = make_world(seed=5, n_stocks=60, n_months=48)
CUTS = [196312, 196406, 196501, 196511]


def honest(data):
    return cumulative_return(data, first_lag=11, last_lag=1)


def peeks_at_next_month(data):
    return data.wide("mthret").shift(-1)


def uses_full_sample_average(data):
    ret = data.wide("mthret")
    return ret - ret.mean()


def test_honest_signal_passes():
    report = check_truncation(honest, PANEL, CUTS)
    assert report.passed
    assert report.cuts_checked == 4
    assert report.cells_changed == 0


def test_next_month_peek_is_caught():
    report = check_truncation(peeks_at_next_month, PANEL, CUTS)
    assert not report.passed
    assert report.cuts_failed == 4
    assert report.cells_changed > 0


def test_cut_months_may_be_any_iterable():
    report = check_truncation(peeks_at_next_month, PANEL, (cut for cut in CUTS))
    assert report.cuts_checked == 4
    assert report.cuts_failed == 4


def test_no_cuts_is_an_error_not_a_pass():
    with pytest.raises(ValueError):
        check_truncation(honest, PANEL, [])


def test_a_cut_that_removes_nothing_is_an_error():
    last_month = int(PANEL["yyyymm"].max())
    with pytest.raises(ValueError):
        check_truncation(honest, PANEL, [196406, last_month])


def test_full_sample_average_is_caught():
    assert not check_truncation(uses_full_sample_average, PANEL, CUTS).passed


def peeks_then_drops_empty_rows(data):
    return data.wide("mthret").shift(-1).dropna(how="all")


def returns_nothing_when_data_is_cut(data):
    ret = data.wide("mthret")
    return ret if data.months[-1] == int(PANEL["yyyymm"].max()) else ret.iloc[:0]


@pytest.mark.parametrize("signal", [peeks_then_drops_empty_rows, returns_nothing_when_data_is_cut])
def test_rows_missing_from_the_cut_signal_count_as_changes(signal):
    report = check_truncation(signal, PANEL, CUTS)
    assert report.cuts_failed == 4
