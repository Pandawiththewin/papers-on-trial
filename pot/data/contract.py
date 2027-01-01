"""What a monthly stock panel must look like.

Error messages carry column names and counts only, never data values,
because this code will later run on licensed data.
"""

import pandas as pd

MONTHLY_COLUMNS = {
    "permno": "int",
    "yyyymm": "int",
    "mthret": "float",
    "mthprc": "float",
    "shrout": "float",
    "primaryexch": "text",
    "sharetype": "text",
    "securitytype": "text",
    "securitysubtype": "text",
    "usincflg": "text",
    "issuertype": "text",
    "conditionaltype": "text",
    "tradingstatusflg": "text",
    "mthretx": "float",  # the month's return without dividends
    "mthdelflg": "text",  # "Y" in the month a stock is delisted, else "N"
    "mthvol": "float",  # shares traded in the month, in single shares (shrout is in thousands)
    "siccd": "int",  # industry code (SIC); 6000 to 6999 are financial companies
}


class ContractError(ValueError):
    """The panel does not match the contract."""


def validate_monthly(panel: pd.DataFrame) -> None:
    missing = sorted(set(MONTHLY_COLUMNS) - set(panel.columns))
    if missing:
        raise ContractError(f"missing columns: {missing}")
    for name, kind in MONTHLY_COLUMNS.items():
        column = panel[name]
        if kind == "int" and not pd.api.types.is_integer_dtype(column):
            raise ContractError(f"column {name} must be integer")
        if kind == "float" and not pd.api.types.is_float_dtype(column):
            raise ContractError(f"column {name} must be float")
    month_part = panel["yyyymm"] % 100
    bad_months = int(((month_part < 1) | (month_part > 12)).sum())
    if bad_months:
        raise ContractError(f"yyyymm has {bad_months} rows with an invalid month")
    duplicates = int(panel.duplicated(["permno", "yyyymm"]).sum())
    if duplicates:
        raise ContractError(f"{duplicates} duplicate (permno, yyyymm) rows")
