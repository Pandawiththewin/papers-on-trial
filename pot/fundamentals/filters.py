# Built and tested on made-up data. Not part of version 1.
"""The standard filters, one per table. Nothing else in the project filters accounting rows."""

import pandas as pd

from pot.data.contract import ContractError
from pot.fundamentals.contract import validate_annual, validate_history, validate_quarterly

# Consolidated accounts, North American companies, standard data, industrial format.
STANDARD_FLAGS = {"consol": "C", "popsrc": "D", "datafmt": "STD", "indfmt": "INDL"}
CURRENCY = "USD"


def _standard(table: pd.DataFrame, currency_column: str, key: list[str]) -> pd.DataFrame:
    keep = table[currency_column] == CURRENCY
    for column, value in STANDARD_FLAGS.items():
        keep &= table[column] == value
    kept = table[keep].drop_duplicates()
    repeated = int(kept.duplicated(key).sum())
    if repeated:
        raise ContractError(f"{repeated} rows repeat the key {key} after the standard filters")
    return kept.reset_index(drop=True)


def standard_annual(table: pd.DataFrame) -> pd.DataFrame:
    """One row per company and fiscal year end. Two year ends in one year are both kept."""
    validate_annual(table)
    return _standard(table, "curcd", ["gvkey", "datadate"])


def standard_quarterly(table: pd.DataFrame) -> pd.DataFrame:
    """One row per company, quarter end and fiscal label.

    After a change of fiscal year one quarter can carry two labels. Both rows
    stay: the timing step picks by what was known first, never by a later row.
    """
    validate_quarterly(table)
    return _standard(table, "curcdq", ["gvkey", "datadate", "fyearq", "fqtr"])


def standard_history(table: pd.DataFrame) -> pd.DataFrame:
    """Security records that cover at least one day, without copies."""
    validate_history(table)
    covers_a_day = table["secinfostartdt"] <= table["secinfoenddt"]
    return table[covers_a_day].drop_duplicates().reset_index(drop=True)
