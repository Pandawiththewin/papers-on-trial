"""Run one case end to end on a monthly panel."""

import importlib.util
from pathlib import Path

import pandas as pd

from pot.trial.spec import CaseSpec, load_spec
from pot.data.accounts import AccountsSource, CaseAccounts, panel_accounts
from pot.data.contract import validate_monthly
from pot.data.universe import universe_ff
from pot.data.view import PanelView
from pot.portfolio.longshort import SortSettings, long_short_detail


def load_signal_function(case_dir):
    path = Path(case_dir) / "signal.py"
    module_spec = importlib.util.spec_from_file_location(f"case_{Path(case_dir).name}", path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module.compute_signal


def case_signal(case_dir, panel: pd.DataFrame, accounts: CaseAccounts | None = None) -> pd.DataFrame:
    """The case's own code, and nothing else: one signal value per month and stock.

    It gets its own copy of the data, so signal code cannot change the returns,
    weights or eligibility that the engine uses afterwards. accounts: the
    case's own, on the panel's months and stocks (pot.data.accounts.panel_accounts).
    """
    return load_signal_function(case_dir)(PanelView(panel.copy(), accounts))


def case_portfolio(spec: CaseSpec, panel: pd.DataFrame, signal: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The engine's part: monthly returns and holdings for a signal. Runs no per-paper code."""
    validate_monthly(panel)
    view = PanelView(panel)
    ret = view.wide("mthret")
    settings = SortSettings(
        n_quantiles=spec.n_quantiles,
        weighting=spec.weighting,
        breakpoints=spec.breakpoints,
        sign=spec.sign,
    )
    return long_short_detail(
        signal=signal.reindex(index=view.months, columns=ret.columns),
        ret=ret,
        me=view.wide("mthprc") * view.wide("shrout") / 1000.0,
        eligible=view.wide_flag(universe_ff(panel)),
        nyse=view.wide_flag(panel["primaryexch"] == "N"),
        settings=settings,
    )


def run_case(case_dir, panel: pd.DataFrame, accounts: AccountsSource | None = None) -> pd.DataFrame:
    """Monthly long-minus-short returns of the case's strategy on this panel.

    accounts is needed only by a case whose spec declares accounts.
    """
    validate_monthly(panel)
    spec = load_spec(Path(case_dir) / "spec.yaml")
    signal = case_signal(case_dir, panel, panel_accounts(spec, accounts, panel))
    return case_portfolio(spec, panel, signal)[0]
