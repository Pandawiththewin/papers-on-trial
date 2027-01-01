"""Run one case end to end on a monthly panel."""

import importlib.util
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from pot.costs.rules import CostRules
from pot.costs.table import SpreadTable
from pot.costs.turnover import CostResult, net_returns
from pot.trial.spec import CaseSpec, load_spec
from pot.data.accounts import AccountsSource, CaseAccounts, panel_accounts
from pot.data.contract import validate_monthly
from pot.data.universe import in_universe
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
        formation_months=spec.formation_months,
        holding_months=spec.holding_months,
        sort=spec.sort,
        long_cut=spec.long_cut,
        short_cut=spec.short_cut,
    )
    listed = in_universe(panel, spec.universe, spec.exchanges, spec.exclude_financials, spec.min_price)
    return long_short_detail(
        signal=signal.reindex(index=view.months, columns=ret.columns),
        ret=ret,
        me=view.wide("mthprc").abs() * view.wide("shrout") / 1000.0,
        eligible=view.wide_flag(listed),
        nyse=view.wide_flag(panel["primaryexch"] == "N"),
        settings=settings,
    )


@dataclass(frozen=True)
class CaseRun:
    spec: CaseSpec
    monthly: pd.DataFrame  # before costs, see long_short_detail
    holdings: pd.DataFrame  # stock-level data: on licensed data it never leaves the vault


def run_case_detail(case_dir, panel: pd.DataFrame, accounts: AccountsSource | None = None) -> CaseRun:
    """Run the case and keep the spec and the holdings, which the trading costs need.

    accounts is needed only by a case whose spec declares accounts.
    """
    validate_monthly(panel)
    spec = load_spec(Path(case_dir) / "spec.yaml")
    signal = case_signal(case_dir, panel, panel_accounts(spec, accounts, panel))
    return CaseRun(spec, *case_portfolio(spec, panel, signal))


def run_case(case_dir, panel: pd.DataFrame, accounts: AccountsSource | None = None) -> pd.DataFrame:
    """Monthly long-minus-short returns of the case's strategy on this panel."""
    return run_case_detail(case_dir, panel, accounts).monthly


def charge_costs(
    run: CaseRun, panel: pd.DataFrame, spreads: SpreadTable, rules: CostRules, scale: float = 1.0
) -> CostResult:
    """Turnover, costs and net returns over the whole record of a run.

    spreads is the table built once from the same panel. Cut the result into
    windows afterwards: only the first month of the record is free of costs.
    """
    unknown = int((~panel["mthdelflg"].isin(["N", "Y"])).sum())
    if unknown:
        raise ValueError(f"mthdelflg is neither N nor Y in {unknown} rows")
    view = PanelView(panel)
    return net_returns(
        monthly=run.monthly,
        holdings=run.holdings,
        price_ret=view.wide("mthretx"),
        half_spread=spreads.half,
        rules=rules,
        ends_as_cash=view.wide_flag(panel["mthdelflg"] == "Y"),
        scale=scale,
    )


def net_series(result: CostResult) -> pd.DataFrame:
    """The return after costs under the name that strategy_stats expects: yyyymm and ret_ls."""
    return result.monthly[["yyyymm", "ret_net"]].rename(columns={"ret_net": "ret_ls"})
