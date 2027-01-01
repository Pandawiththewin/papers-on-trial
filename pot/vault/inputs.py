"""Reading the input files, and handing tables to the paper's code.

Tables pass between processes as plain arrays, never as pickles: loading a
pickle can run code, and the release program must not run the paper's code.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from pot.costs.table import PUBLIC_COLUMNS
from pot.data.contract import MONTHLY_COLUMNS, ContractError, validate_monthly

MONTHLY, DAILY, SIGNALS, PRICES = "crsp_monthly", "crsp_daily", "public_signals", "price_level"
COST_FILES = (DAILY, SIGNALS, PRICES)  # a sealed run needs these as well, for the trading costs
FROM_FILE = [name for name in MONTHLY_COLUMNS if name != "yyyymm"]
KINDS = {"int": "int64", "float": "float64", "text": str}
DATE = "%Y-%m-%d"


def raw_file(vault, what: str) -> Path:
    """<vault>/raw/<what>.csv or .csv.gz. There must be exactly one of them."""
    paths = [path for path in (Path(vault) / "raw" / f"{what}{ending}" for ending in (".csv", ".csv.gz")) if path.is_file()]
    if len(paths) != 1:
        raise ContractError(f"expected one {what} file in the raw folder, found {len(paths)}")
    return paths[0]


def _read_columns(path: Path, kinds: dict) -> pd.DataFrame:
    """Only these columns of a CSV file. The file may write their names in any mix of upper and lower case."""
    spelling = {name.lower(): name for name in kinds}
    wanted = {name: spelling[name.lower()] for name in pd.read_csv(path, nrows=0).columns if name.lower() in spelling}
    missing = sorted(set(kinds) - set(wanted.values()))
    if missing or len(set(wanted.values())) != len(wanted):
        raise ContractError(f"missing or repeated columns: {missing}")
    types = {name: kinds[column] for name, column in wanted.items()}
    return pd.read_csv(path, usecols=list(wanted), dtype=types).rename(columns=wanted)


def _unusable(what: str, error: ValueError) -> ContractError:
    """Our own messages hold names and counts. What pandas says can quote a value, so it is not repeated."""
    return ContractError(f"{what} cannot be used" + (f": {error}" if isinstance(error, ContractError) else ""))


# Each loader raises its own error last, because a report names the function in which an error arose: that tells
# the owner which file it is. What was wrong in it stays in the vault's log.


def _whole_or_zero(column: pd.Series, name: str) -> pd.Series:
    """A whole-number column that the file may leave empty. Empty becomes 0, which for an industry code means not known."""
    filled = column.fillna(0.0)
    broken = int((filled % 1 != 0).sum())
    if broken:
        raise ContractError(f"{name} is not a whole number in {broken} rows")
    return filled.astype("int64")


def load_crsp_monthly(vault) -> pd.DataFrame:
    """The monthly panel from <vault>/raw. Names, tickers and CUSIPs are not even read.

    The month comes from MthCalDt, written year first (2001-02-28).
    """
    try:
        kinds = {**{name: KINDS[MONTHLY_COLUMNS[name]] for name in FROM_FILE}, "mthcaldt": str}
        raw = _read_columns(raw_file(vault, MONTHLY), {**kinds, "siccd": "float64"})  # the code may be empty: made whole below
        dates = pd.to_datetime(raw["mthcaldt"], format=DATE)
    except ValueError as error:
        raise _unusable("the monthly file", error) from error
    if dates.isna().any():
        raise ContractError(f"mthcaldt is empty in {int(dates.isna().sum())} rows")
    panel = raw[FROM_FILE].assign(yyyymm=(dates.dt.year * 100 + dates.dt.month).astype("int64"))
    panel["siccd"] = _whole_or_zero(panel["siccd"], "siccd")
    panel["mthprc"] = panel["mthprc"].abs()  # an older file format marks a price taken from quotes with a minus sign
    for name, kind in MONTHLY_COLUMNS.items():
        if kind == "text":
            panel[name] = panel[name].fillna("")
    validate_monthly(panel)
    return panel


def load_daily_quotes(vault, first_month: int) -> pd.DataFrame | None:
    """The closing quotes from a month on, or None if the file has none. See pot.costs.quotes.

    The file has tens of millions of rows, so a date or a flag that repeats is kept once.
    """
    kinds = {"permno": "int64", "dlycaldt": "category", "dlydelflg": "category", "dlybid": "float64", "dlyask": "float64"}
    try:
        daily = _read_columns(raw_file(vault, DAILY), kinds)
        days = pd.to_datetime(pd.Series(daily["dlycaldt"].cat.categories, dtype=str), format=DATE)
    except ValueError as error:
        raise _unusable("the daily file", error) from error
    day = daily["dlycaldt"].cat.codes.to_numpy()
    if (day < 0).any():
        raise ContractError(f"dlycaldt is empty in {int((day < 0).sum())} rows")
    if not len(daily):
        return None
    late = (days.dt.year * 100 + days.dt.month >= first_month).to_numpy()[day]
    daily = daily[late].assign(dlycaldt=days.to_numpy()[day[late]])
    return daily.reset_index(drop=True) if len(daily) else None


def load_public_signals(vault) -> pd.DataFrame:
    """The public measures of each stock and month, see pot.costs.table. An empty value means there is none."""
    kinds = {name: "int64" if name in ("permno", "yyyymm") else "float64" for name in PUBLIC_COLUMNS}
    try:
        return _read_columns(raw_file(vault, SIGNALS), kinds)
    except ValueError as error:
        raise _unusable("the file of public signals", error) from error


def load_price_level(vault) -> pd.Series:
    """The price index by month."""
    try:
        table = _read_columns(raw_file(vault, PRICES), {"yyyymm": "int64", "price_level": "float64"})
    except ValueError as error:
        raise _unusable("the price level file", error) from error
    repeated = int(table["yyyymm"].duplicated().sum())
    if repeated:
        raise ContractError(f"the price level has {repeated} repeated months")
    return table.set_index("yyyymm")["price_level"]


def save_panel(path, panel: pd.DataFrame) -> None:
    arrays = {name: panel[name].to_numpy(dtype="U" if kind == "text" else None) for name, kind in MONTHLY_COLUMNS.items()}
    np.savez(path, **arrays)


def load_panel(path) -> pd.DataFrame:
    with np.load(path, allow_pickle=False) as saved:
        return pd.DataFrame({name: saved[name] for name in MONTHLY_COLUMNS})


def save_signal(path, signal: pd.DataFrame) -> None:
    np.savez(
        path,
        months=signal.index.to_numpy(dtype="int64"),
        permnos=signal.columns.to_numpy(dtype="int64"),
        values=signal.to_numpy(dtype="float64"),
    )


def load_signal(path, panel: pd.DataFrame) -> pd.DataFrame:
    """The signal the paper's code wrote. Only months and stocks of the panel are accepted."""
    with np.load(path, allow_pickle=False) as saved:
        months, permnos, values = saved["months"], saved["permnos"], saved["values"]
    if months.dtype != np.int64 or permnos.dtype != np.int64 or values.dtype != np.float64:
        raise ContractError("the signal must hold whole-number months and stocks and decimal values")
    if values.shape != (len(months), len(permnos)):
        raise ContractError("the signal's values do not fit its months and stocks")
    if len(set(months)) != len(months) or len(set(permnos)) != len(permnos):
        raise ContractError("the signal repeats a month or a stock")
    first, last = int(panel["yyyymm"].min()), int(panel["yyyymm"].max())
    if len(months) and (months.min() < first or months.max() > last) or not set(permnos) <= set(panel["permno"]):
        raise ContractError("the signal has months or stocks that are not in the panel")
    return pd.DataFrame(values, index=months, columns=permnos)
