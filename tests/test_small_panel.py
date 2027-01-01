"""pot.synth.small_panel: the monthly table that a case's tests build by hand."""

from pathlib import Path

import pytest

from pot.data.contract import MONTHLY_COLUMNS, ContractError, validate_monthly
from pot.data.universe import in_universe
from pot.synth.small_panel import small_panel
from pot.trial.runner import case_signal, run_case_detail

ROWS = [(10001, 197001, 0.05), (10001, 197002, -0.02), (10002, 197001, 0)]


def test_a_short_table_becomes_a_valid_panel():
    panel = small_panel(ROWS)
    validate_monthly(panel)
    assert list(panel.columns) == list(MONTHLY_COLUMNS)
    assert list(panel[["permno", "yyyymm", "mthret"]].itertuples(index=False, name=None)) == ROWS
    assert in_universe(panel, "ff_common").all()


def test_the_defaults():
    row = small_panel(ROWS).iloc[0].to_dict()
    assert (row["mthretx"], row["mthprc"], row["shrout"], row["mthvol"]) == (0.05, 20.0, 1000.0, 5000.0)
    assert (row["primaryexch"], row["siccd"], row["mthdelflg"]) == ("N", 3000, "N")


def test_columns_can_be_set_for_all_rows_for_a_stock_and_for_one_row():
    panel = small_panel(ROWS, shrout=7, primaryexch={10002: "Q"}, mthretx={(10001, 197001): 0.03}, siccd={10001: 6020})
    validate_monthly(panel)
    assert panel["shrout"].tolist() == [7.0, 7.0, 7.0]
    assert panel["primaryexch"].tolist() == ["N", "N", "Q"]
    assert panel["mthretx"].tolist() == [0.03, -0.02, 0.0]
    assert panel["siccd"].tolist() == [6020, 6020, 3000]


def test_one_row_goes_before_its_stock_in_either_order():
    for prices in ({10001: 5, (10001, 197002): 9}, {(10001, 197002): 9, 10001: 5}):
        assert small_panel(ROWS, mthprc=prices)["mthprc"].tolist() == [5.0, 9.0, 20.0]


def test_values_may_be_missing():
    panel = small_panel([(10001, 197001, None), (10001, 197002, float("nan"))], mthprc={10001: None})
    validate_monthly(panel)
    assert panel[["mthret", "mthretx", "mthprc"]].isna().all().all()


@pytest.mark.parametrize(
    "columns, message",
    [
        ({"price": 5}, "no column of the monthly table: price"),
        ({"mthret": 0.1}, "mthret is given in the rows"),
        ({"permno": 1}, "permno is given in the rows"),
        ({"mthprc": {10009: 5}}, "mthprc: no row for 10009"),
        ({"mthprc": {(10002, 197002): 5}}, r"mthprc: no row for \(10002, 197002\)"),
    ],
)
def test_a_slip_is_refused(columns, message):
    with pytest.raises(ValueError, match=message):
        small_panel(ROWS, **columns)


@pytest.mark.parametrize("rows", [[*ROWS, ROWS[0]], [(10001, 197013, 0.1)]])
def test_rows_that_cannot_be_are_refused(rows):
    with pytest.raises(ContractError):
        small_panel(rows)


def test_no_rows_are_refused():
    with pytest.raises(ValueError, match="at least one row"):
        small_panel([])


def test_it_runs_through_a_whole_case():
    months = [(stock, 197001 + month, 0.01 * stock) for stock in range(1, 7) for month in range(12)]
    later = [(stock, 197101, 0.01 * stock) for stock in range(1, 7)]
    case = Path("cases/toy_momentum")
    signal = case_signal(case, small_panel(months))
    assert signal.loc[197012, 2] == pytest.approx(1.02**11 - 1)
    held = run_case_detail(case, small_panel(months + later)).holdings
    assert set(held.loc[(held["yyyymm"] == 197101) & (held["side"] == "long"), "permno"]) == {5, 6}
