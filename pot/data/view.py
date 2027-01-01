"""The only way signal code sees stock data."""

import pandas as pd

from pot.data.accounts import CaseAccounts
from pot.data.months import month_range


class PanelView:
    """Complete-calendar tables: one row per month, one column per permno."""

    def __init__(self, panel: pd.DataFrame, accounts: CaseAccounts | None = None):
        self._panel = panel
        self.months = month_range(int(panel["yyyymm"].min()), int(panel["yyyymm"].max()))
        if accounts is not None:
            stocks = sorted(panel["permno"].unique())
            if list(accounts.companies.index) != self.months or list(accounts.companies.columns) != stocks:
                raise ValueError("the accounts must have the same months and stocks as the panel")
        self._accounts = accounts

    def wide(self, column: str) -> pd.DataFrame:
        if column not in self._panel.columns:
            raise KeyError(column)
        table = self._panel.pivot(index="yyyymm", columns="permno", values=column)
        return table.reindex(self.months)

    def accounts(self, item: str, months_ago: int = 0) -> pd.DataFrame:
        """The value of a declared accounting item that is usable in each month.

        With months_ago=k: the value that was usable k months earlier, blank
        where the stock then belonged to another company or to none.
        """
        if self._accounts is None:
            raise ValueError("this view has no accounts: the case's spec must declare them, and the run must be given them")
        return self._accounts.value(item, months_ago)

    def wide_flag(self, flag: pd.Series) -> pd.DataFrame:
        """A true/false table from a row-aligned flag; false where no row exists."""
        frame = self._panel[["permno", "yyyymm"]].assign(flag=flag.to_numpy(dtype=float))
        table = frame.pivot(index="yyyymm", columns="permno", values="flag").reindex(self.months)
        return table.fillna(0.0).astype(bool)
