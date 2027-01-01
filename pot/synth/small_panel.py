"""A monthly stock table from a few rows, for tests that work out their numbers by hand.

A case's own tests may import this. Its signal.py may not.
"""

from collections.abc import Iterable

import pandas as pd

from pot.data.contract import MONTHLY_COLUMNS, validate_monthly

GIVEN = ("permno", "yyyymm", "mthret")
# An ordinary share of a US company on the NYSE, with a fixed price and no dividend: mthretx is mthret unless it is set.
DEFAULTS = {
    "mthprc": 20.0, "shrout": 1000.0, "mthvol": 5000.0, "siccd": 3000, "primaryexch": "N", "sharetype": "NS",
    "securitytype": "EQTY", "securitysubtype": "COM", "usincflg": "Y", "issuertype": "CORP", "conditionaltype": "RW",
    "tradingstatusflg": "A", "mthdelflg": "N",
}  # fmt: skip
TYPES = {"int": "int64", "float": "float64", "text": "object"}


def _column(name: str, wanted, usual: list, keys: list[tuple[int, int]]) -> list:
    """The values of one column: wanted for every row, or only where it names a stock or a (stock, month)."""
    if not isinstance(wanted, dict):
        return [wanted] * len(keys)
    known = {*keys, *(stock for stock, _ in keys)}
    for key in wanted:
        if key not in known:
            raise ValueError(f"{name}: no row for {key}")
    return [wanted.get(key, wanted.get(key[0], value)) for key, value in zip(keys, usual, strict=True)]


def small_panel(rows: Iterable[tuple[int, int, float | None]], **columns) -> pd.DataFrame:
    """A valid monthly table with one row for each (stock, month, return), such as (10001, 197001, 0.05).

    Every other column gets a fixed value, see DEFAULTS. To change one, name it:
    mthprc=5.0 sets it in every row, mthprc={10001: 5.0} for one stock, and
    mthprc={(10001, 197001): 5.0} for one stock in one month, which goes
    before the value for the stock. None and nan are missing values.
    """
    rows = list(rows)
    if not rows:
        raise ValueError("a panel needs at least one row")
    for name in columns:
        if name in GIVEN:
            raise ValueError(f"{name} is given in the rows")
        if name not in MONTHLY_COLUMNS:
            raise ValueError(f"no column of the monthly table: {name}")
    keys = [(stock, month) for stock, month, _ in rows]
    table = dict(zip(GIVEN, map(list, zip(*rows, strict=True)), strict=True))
    usual = {"mthretx": table["mthret"], **{name: [value] * len(rows) for name, value in DEFAULTS.items()}}
    table |= {name: _column(name, columns[name], values, keys) if name in columns else values for name, values in usual.items()}
    panel = pd.DataFrame({name: pd.Series(table[name], dtype=TYPES[kind]) for name, kind in MONTHLY_COLUMNS.items()})
    validate_monthly(panel)
    return panel
