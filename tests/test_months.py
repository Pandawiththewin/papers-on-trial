import pytest

from pot.data.months import add_months, from_index, month_index, month_range


def test_add_months_crosses_year_end():
    assert add_months(199912, 1) == 200001
    assert add_months(200001, -1) == 199912
    assert add_months(199911, 14) == 200101


def test_index_round_trip():
    assert from_index(month_index(196307)) == 196307


def test_month_range_is_inclusive_and_complete():
    assert month_range(199911, 200002) == [199911, 199912, 200001, 200002]


def test_invalid_month_is_rejected():
    with pytest.raises(ValueError):
        month_index(199913)
