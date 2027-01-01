"""The half-spreads a sealed run charges, built once for a set of input files and kept in the vault.

Building them from tens of millions of daily rows takes a while, and they depend on
the input files and the cost rules only, never on a paper. So the finished table is
kept as plain arrays, like the panel, and used again until anything it came from changes.
"""

import hashlib
import os
from pathlib import Path

import numpy as np
import pandas as pd

from pot.costs.model import PHRASES
from pot.costs.rules import CostRules
from pot.costs.table import SpreadInputs, SpreadTable, build_spread_table
from pot.data.contract import ContractError
from pot.vault.inputs import COST_FILES, MONTHLY, load_daily_quotes, load_price_level, load_public_signals, raw_file

FOLDER = Path("work") / "spreads"
SOURCES = tuple(PHRASES)
NOWHERE = -1  # the code for "no spread needed"


def _add_file(digest, path: Path) -> None:
    with open(path, "rb") as file:
        digest.update(hashlib.file_digest(file, "sha256").digest())


def table_key(vault, source, last_month: int) -> str:
    """One hash over everything the table comes from: the input files, the cost rules, the engine, the last month used."""
    digest = hashlib.sha256(str(last_month).encode())
    for what in (MONTHLY, *COST_FILES):
        _add_file(digest, raw_file(vault, what))
    _add_file(digest, Path(source) / "protocol" / "cost_rules.yaml")
    engine = {path.relative_to(source).as_posix(): path for path in (Path(source) / "pot").rglob("*.py")}
    for name in sorted(engine):
        digest.update(name.encode())
        _add_file(digest, engine[name])
    return digest.hexdigest()


def save_table(path: Path, table: SpreadTable) -> None:
    """Written under another name first, so that a run that is stopped leaves no half table behind."""
    codes = np.full(table.source.shape, NOWHERE, dtype=np.int8)
    for code, label in enumerate(SOURCES):
        codes[(table.source == label).to_numpy()] = code
    path.parent.mkdir(parents=True, exist_ok=True)
    for old in path.parent.glob("*.npz"):  # of other input files: never needed again, and large
        old.unlink()
    half = table.half
    unfinished = path.with_name("unfinished.npz")
    np.savez_compressed(unfinished, months=half.index.to_numpy("int64"), permnos=half.columns.to_numpy("int64"),
                        half=half.to_numpy("float64"), source=codes)  # fmt: skip
    os.replace(unfinished, path)


def load_table(path: Path) -> SpreadTable:
    with np.load(path, allow_pickle=False) as saved:
        labels = {"index": pd.Index(saved["months"], name="yyyymm"), "columns": pd.Index(saved["permnos"], name="permno")}
        names = np.array([*SOURCES, None], dtype=object)  # NOWHERE, -1, picks the last one
        return SpreadTable(pd.DataFrame(saved["half"], **labels), pd.DataFrame(names[saved["source"]], **labels), {})


def _check_quote_months(daily: pd.DataFrame | None, panel: pd.DataFrame, rules: CostRules) -> None:
    """A download that stops early must not pass for stocks without quotes."""
    wanted = set(panel["yyyymm"][panel["yyyymm"] >= rules.quote_era_start])
    days = pd.DatetimeIndex([] if daily is None else daily["dlycaldt"].unique())
    missing = len(wanted - set(days.year * 100 + days.month))
    if missing:
        raise ContractError(f"the daily file has no quotes at all in {missing} months")


def spread_table(vault, source, panel: pd.DataFrame, rules: CostRules) -> SpreadTable:
    """The saved table, or a new one. Raises on a missing or malformed input file."""
    unknown = int((~panel["mthdelflg"].isin(["N", "Y"])).sum())  # found here, because charging the costs needs it
    if unknown:
        raise ContractError(f"mthdelflg is neither N nor Y in {unknown} rows")
    path = Path(vault) / FOLDER / f"{table_key(vault, source, int(panel['yyyymm'].max()))}.npz"
    if path.is_file():
        try:
            return load_table(path)
        except Exception:  # damaged: build it again
            path.unlink()
    daily = load_daily_quotes(vault, rules.quote_era_start)
    _check_quote_months(daily, panel, rules)
    table = build_spread_table(panel, SpreadInputs(daily, load_public_signals(vault), load_price_level(vault)), rules)
    save_table(path, table)
    return table
