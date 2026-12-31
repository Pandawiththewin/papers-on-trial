"""Reading the licensed file, and handing tables to the paper's code.

Tables pass between processes as plain arrays, never as pickles: loading a
pickle can run code, and the release program must not run the paper's code.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from pot.data.contract import MONTHLY_COLUMNS, ContractError, validate_monthly

RAW_NAMES = ("crsp_monthly.csv", "crsp_monthly.csv.gz")
FROM_FILE = [name for name in MONTHLY_COLUMNS if name != "yyyymm"]


def load_crsp_monthly(vault) -> pd.DataFrame:
    """The monthly panel from <vault>/raw. Names, tickers and CUSIPs are not even read.

    Column names may be in any mix of upper and lower case. The month comes
    from MthCalDt, written year first (2001-02-28).
    """
    paths = [path for path in (Path(vault) / "raw" / name for name in RAW_NAMES) if path.is_file()]
    if len(paths) != 1:
        raise ContractError(f"expected one monthly file in the raw folder, found {len(paths)}")
    header = pd.read_csv(paths[0], nrows=0).columns
    wanted = {name: name.lower() for name in header if name.lower() in {*FROM_FILE, "mthcaldt"}}
    missing = sorted({*FROM_FILE, "mthcaldt"} - set(wanted.values()))
    if missing or len(set(wanted.values())) != len(wanted):
        raise ContractError(f"missing or repeated columns: {missing}")
    kinds = {name: str if lower == "mthcaldt" else {"int": "int64", "float": "float64", "text": str}[MONTHLY_COLUMNS[lower]]
             for name, lower in wanted.items()}
    raw = pd.read_csv(paths[0], usecols=list(wanted), dtype=kinds).rename(columns=wanted)
    dates = pd.to_datetime(raw["mthcaldt"], format="%Y-%m-%d")
    if dates.isna().any():
        raise ContractError(f"mthcaldt is empty in {int(dates.isna().sum())} rows")
    panel = raw[FROM_FILE].assign(yyyymm=(dates.dt.year * 100 + dates.dt.month).astype("int64"))
    for name, kind in MONTHLY_COLUMNS.items():
        if kind == "text":
            panel[name] = panel[name].fillna("")
    validate_monthly(panel)
    return panel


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
