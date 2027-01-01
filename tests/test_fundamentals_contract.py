import pandas as pd
import pytest

from pot.data.contract import ContractError
from pot.fundamentals.contract import validate_annual, validate_history, validate_quarterly

FLAGS = {"consol": "C", "popsrc": "D", "datafmt": "STD", "indfmt": "INDL"}


def annual():
    dates = pd.to_datetime(["1970-12-31", "1971-12-31"])
    return pd.DataFrame({"gvkey": "987654", "datadate": dates, "fyear": [1970, 1971], "cusip": "x", **FLAGS, "curcd": "USD", "at": [1.0, 2.0]})


def quarterly():
    dates = pd.to_datetime(["1970-12-31", "1971-03-31"])
    told = pd.to_datetime(["1971-02-10", None])
    return pd.DataFrame(
        {"gvkey": "987654", "datadate": dates, "fyearq": [1970, 1971], "fqtr": [4, 1], "rdq": told, **FLAGS, "curcdq": "USD", "atq": [1.0, 2.0]}
    )


def history():
    day = pd.to_datetime
    return pd.DataFrame(
        {
            "permno": [987654, 987654],
            "secinfostartdt": day(["1970-01-15", "1972-03-10"]),
            "secinfoenddt": day(["1972-03-09", "1975-06-30"]),
            "securitybegdt": day("1970-01-15"),
            "securityenddt": day("1975-06-30"),
            "cusip": ["x", None],
        }
    )


TABLES = [(validate_annual, annual), (validate_quarterly, quarterly), (validate_history, history)]


@pytest.mark.parametrize(("validate", "table"), TABLES)
def test_good_tables_pass(validate, table):
    validate(table())


@pytest.mark.parametrize(("validate", "table"), TABLES)
def test_every_needed_column_is_named_when_missing(validate, table):
    for column in set(table().columns) - {"at", "atq"}:
        with pytest.raises(ContractError, match=column):
            validate(table().drop(columns=column))


@pytest.mark.parametrize(
    ("validate", "table", "column"),
    [
        (validate_annual, annual, "gvkey"),  # a number has lost its leading zeros
        (validate_annual, annual, "cusip"),
        (validate_history, history, "cusip"),
    ],
)
def test_identifiers_read_as_numbers_are_refused(validate, table, column):
    with pytest.raises(ContractError, match=f"{column} must be text"):
        validate(table().assign(**{column: 987654}))


@pytest.mark.parametrize(
    ("validate", "table", "column"),
    [(validate_annual, annual, "datadate"), (validate_quarterly, quarterly, "rdq"), (validate_history, history, "securitybegdt")],
)
def test_dates_kept_as_text_are_refused(validate, table, column):
    with pytest.raises(ContractError, match=f"{column} must be date"):
        validate(table().assign(**{column: "1970-12-31"}))


@pytest.mark.parametrize(
    ("validate", "table", "column"),
    [(validate_annual, annual, "gvkey"), (validate_annual, annual, "datadate"), (validate_quarterly, quarterly, "datadate"), (validate_history, history, "secinfoenddt")],
)
def test_missing_keys_are_counted(validate, table, column):
    broken = table()
    broken.loc[1, column] = None
    with pytest.raises(ContractError, match=f"{column} is missing in 1 rows"):
        validate(broken)


def test_a_missing_announcement_date_or_identifier_is_allowed():
    validate_quarterly(quarterly())
    validate_annual(annual().assign(cusip=["x", None]))


def test_asked_items_must_be_decimal_numbers():
    validate_annual(annual(), items=("at",))
    with pytest.raises(ContractError, match="lt"):
        validate_annual(annual(), items=("lt",))
    with pytest.raises(ContractError, match="at must be decimal"):
        validate_annual(annual().assign(at="x"), items=("at",))


def test_a_security_with_two_different_lives_is_counted_without_showing_it():
    broken = history()
    broken.loc[1, "securityenddt"] = pd.Timestamp("1974-01-31")
    with pytest.raises(ContractError, match="1 stocks") as info:
        validate_history(broken)
    assert "987654" not in str(info.value) and "1974" not in str(info.value)
