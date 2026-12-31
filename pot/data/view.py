"""The only way signal code sees stock data."""

import pandas as pd

from pot.data.months import month_range


class PanelView:
    """Complete-calendar tables: one row per month, one column per permno."""

    def __init__(self, panel: pd.DataFrame):
        self._panel = panel
        self.months = month_range(int(panel["yyyymm"].min()), int(panel["yyyymm"].max()))

    def wide(self, column: str) -> pd.DataFrame:
        if column not in self._panel.columns:
            raise KeyError(column)
        table = self._panel.pivot(index="yyyymm", columns="permno", values=column)
        return table.reindex(self.months)

    def wide_flag(self, flag: pd.Series) -> pd.DataFrame:
        """A true/false table from a row-aligned flag; false where no row exists."""
        frame = self._panel[["permno", "yyyymm"]].assign(flag=flag.to_numpy(dtype=float))
        table = frame.pivot(index="yyyymm", columns="permno", values="flag").reindex(self.months)
        return table.fillna(0.0).astype(bool)
