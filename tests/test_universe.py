import pandas as pd
import pytest

from pot.data.universe import universe_ff

PASSING = {
    "sharetype": "NS",
    "securitytype": "EQTY",
    "securitysubtype": "COM",
    "usincflg": "Y",
    "issuertype": "CORP",
    "primaryexch": "N",
    "conditionaltype": "RW",
    "tradingstatusflg": "A",
}


def test_standard_common_share_passes():
    assert bool(universe_ff(pd.DataFrame([PASSING])).iloc[0]) is True


def test_acor_issuer_and_all_three_exchanges_pass():
    rows = [dict(PASSING, issuertype="ACOR"), dict(PASSING, primaryexch="A"), dict(PASSING, primaryexch="Q")]
    assert universe_ff(pd.DataFrame(rows)).all()


@pytest.mark.parametrize(
    "column,value",
    [
        ("sharetype", "AD"),
        ("securitytype", "FUND"),
        ("securitysubtype", "ETF"),
        ("usincflg", "N"),
        ("issuertype", "REIT"),
        ("primaryexch", "X"),
        ("conditionaltype", "WI"),
        ("tradingstatusflg", "H"),
    ],
)
def test_each_flag_can_exclude_a_row(column, value):
    assert bool(universe_ff(pd.DataFrame([dict(PASSING, **{column: value})])).iloc[0]) is False
