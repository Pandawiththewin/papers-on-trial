import pandas as pd
import pytest

from pot.data.contract import ContractError, validate_monthly


def good_panel() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "permno": [987654, 987654],
            "yyyymm": [200001, 200002],
            "mthret": [0.01, -0.02],
            "mthprc": [10.0, 9.8],
            "shrout": [1000.0, 1000.0],
            "primaryexch": ["N", "N"],
            "sharetype": ["NS", "NS"],
            "securitytype": ["EQTY", "EQTY"],
            "securitysubtype": ["COM", "COM"],
            "usincflg": ["Y", "Y"],
            "issuertype": ["CORP", "CORP"],
            "conditionaltype": ["RW", "RW"],
            "tradingstatusflg": ["A", "A"],
            "mthretx": [0.01, -0.03],
            "mthdelflg": ["N", "N"],
            "mthvol": [50_000.0, 60_000.0],
            "siccd": [3571, 3571],
        }
    )


def test_good_panel_passes():
    validate_monthly(good_panel())


def test_missing_column_is_named():
    with pytest.raises(ContractError, match="mthret"):
        validate_monthly(good_panel().drop(columns=["mthret"]))


@pytest.mark.parametrize("column", ["mthretx", "mthdelflg", "mthvol"])
def test_the_columns_that_costs_need_are_required(column):
    with pytest.raises(ContractError, match=column):
        validate_monthly(good_panel().drop(columns=[column]))


def test_the_industry_code_is_required_and_must_be_a_whole_number():
    with pytest.raises(ContractError, match="siccd"):
        validate_monthly(good_panel().drop(columns=["siccd"]))
    with pytest.raises(ContractError, match="^column siccd must be integer$"):
        validate_monthly(good_panel().assign(siccd=[3571.0, float("nan")]))


def test_wrong_type_is_named():
    panel = good_panel()
    panel["mthret"] = ["a", "b"]
    with pytest.raises(ContractError, match="mthret"):
        validate_monthly(panel)


def test_invalid_month_is_counted():
    panel = good_panel()
    panel["yyyymm"] = [200001, 200013]
    with pytest.raises(ContractError, match="1 rows"):
        validate_monthly(panel)


def test_duplicate_keys_are_counted_without_showing_values():
    panel = good_panel()
    panel["yyyymm"] = [200001, 200001]
    with pytest.raises(ContractError) as info:
        validate_monthly(panel)
    message = str(info.value)
    assert "1 duplicate" in message
    assert "987654" not in message
