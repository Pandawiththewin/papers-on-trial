# Built and tested on made-up data. Not part of version 1.
"""What the two accounting tables and the security history must look like.

Column names are Compustat's and CRSP's own, in lower case. Error messages
carry column names and counts only, never data values, because this code
will later run on licensed data.
"""

import pandas as pd

from pot.data.contract import ContractError

FLAG_COLUMNS = {"consol": "text", "popsrc": "text", "datafmt": "text", "indfmt": "text"}
ANNUAL_COLUMNS = {"gvkey": "text", "datadate": "date", "fyear": "number", "cusip": "text", **FLAG_COLUMNS, "curcd": "text"}
QUARTERLY_COLUMNS = {
    "gvkey": "text", "datadate": "date", "fyearq": "number", "fqtr": "number", "rdq": "date", **FLAG_COLUMNS, "curcdq": "text",
}  # fmt: skip
HISTORY_COLUMNS = {
    "permno": "whole", "secinfostartdt": "date", "secinfoenddt": "date", "securitybegdt": "date", "securityenddt": "date", "cusip": "text",
}  # fmt: skip
HISTORY_DATES = [name for name, kind in HISTORY_COLUMNS.items() if kind == "date"]

KINDS = {
    "text": lambda column: pd.api.types.is_string_dtype(column) or column.dtype == object,
    "date": pd.api.types.is_datetime64_any_dtype,
    "number": pd.api.types.is_numeric_dtype,
    "whole": pd.api.types.is_integer_dtype,
    "decimal": pd.api.types.is_float_dtype,
}


def _check(name: str, table: pd.DataFrame, columns: dict[str, str], never_missing) -> None:
    missing = sorted(set(columns) - set(table.columns))
    if missing:
        raise ContractError(f"{name}: missing columns: {missing}")
    for column, kind in columns.items():
        if not KINDS[kind](table[column]):
            raise ContractError(f"{name}: column {column} must be {kind}")
    for column in never_missing:
        empty = int(table[column].isna().sum())
        if empty:
            raise ContractError(f"{name}: {column} is missing in {empty} rows")


def validate_annual(table: pd.DataFrame, items=()) -> None:
    """items: the accounting columns the caller is going to use."""
    _check("annual accounts", table, ANNUAL_COLUMNS | dict.fromkeys(items, "decimal"), ["gvkey", "datadate"])


def validate_quarterly(table: pd.DataFrame, items=()) -> None:
    _check("quarterly accounts", table, QUARTERLY_COLUMNS | dict.fromkeys(items, "decimal"), ["gvkey", "datadate"])


def validate_history(table: pd.DataFrame) -> None:
    _check("security history", table, HISTORY_COLUMNS, ["permno", *HISTORY_DATES])
    lives = table[["permno", "securitybegdt", "securityenddt"]].drop_duplicates()
    several = int((lives["permno"].value_counts() > 1).sum())
    if several:
        raise ContractError(f"security history: {several} stocks have more than one first or last date")
