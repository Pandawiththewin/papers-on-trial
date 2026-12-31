import math
import shutil

import pytest

from pot.battery.null_world import NullWorldReport, check_null_world

CASE = "cases/toy_momentum"
SMALL = {"n_stocks": 60, "n_months": 72}


def make_case(tmp_path, source):
    shutil.copy(f"{CASE}/spec.yaml", tmp_path / "spec.yaml")
    (tmp_path / "signal.py").write_text(source, encoding="utf-8")
    return tmp_path


def test_honest_case_passes_on_thirty_seeds():
    report = check_null_world(CASE, **SMALL)
    assert report.seeds == 30
    assert report.bound == pytest.approx(3 / math.sqrt(30))
    assert report.passed


@pytest.mark.parametrize("sign", ["", "-"])
def test_a_peek_is_caught_whichever_way_it_points(tmp_path, sign):
    source = f"def compute_signal(data):\n    return {sign}data.wide('mthret').shift(-1)\n"
    report = check_null_world(make_case(tmp_path, source), seeds=range(4), **SMALL)
    assert report.seeds == 4
    assert abs(report.mean_t) > 5
    assert not report.passed


def test_a_case_that_never_trades_does_not_pass(tmp_path):
    source = "def compute_signal(data):\n    return data.wide('mthret') * float('nan')\n"
    assert not check_null_world(make_case(tmp_path, source), seeds=range(2), **SMALL).passed


def test_the_bound_is_inclusive_and_two_sided():
    assert NullWorldReport(seeds=9, mean_t=1.0).passed
    assert NullWorldReport(seeds=9, mean_t=-1.0).passed
    assert not NullWorldReport(seeds=9, mean_t=-1.01).passed


def test_no_seeds_is_an_error():
    with pytest.raises(ValueError):
        check_null_world(CASE, seeds=[])
