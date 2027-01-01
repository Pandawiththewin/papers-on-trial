import pandas as pd
import pytest

from pot.data.universe import in_universe, universe_ff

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


# The options of a spec. Each row passes the base universe unless it says otherwise.
ROWS = pd.DataFrame(
    [
        dict(PASSING, siccd=3571, mthprc=20.0),
        dict(PASSING, siccd=5999, mthprc=5.0, primaryexch="A"),
        dict(PASSING, siccd=6000, mthprc=-5.0, primaryexch="Q"),  # a minus sign marks the middle of bid and ask
        dict(PASSING, siccd=6999, mthprc=4.99, primaryexch="A"),
        dict(PASSING, siccd=7000, mthprc=-4.99),
        dict(PASSING, siccd=3571, mthprc=float("nan")),
        dict(PASSING, siccd=3571, mthprc=20.0, sharetype="AD"),
    ]
)


@pytest.mark.parametrize(
    "options,expected",
    [
        ({}, [1, 1, 1, 1, 1, 1, 0]),
        ({"exchanges": ("N", "A")}, [1, 1, 0, 1, 1, 1, 0]),
        ({"exclude_financials": True}, [1, 1, 0, 0, 1, 1, 0]),
        ({"min_price": 5.0}, [1, 1, 1, 0, 0, 0, 0]),
        ({"exchanges": ("A", "Q"), "exclude_financials": True, "min_price": 5.0}, [0, 1, 0, 0, 0, 0, 0]),
    ],
)
def test_universe_options_by_hand(options, expected):
    assert in_universe(ROWS, "ff_common", **options).tolist() == [bool(value) for value in expected]


def test_an_unknown_base_is_refused():
    with pytest.raises(ValueError, match="unknown universe"):
        in_universe(ROWS, "everything")
