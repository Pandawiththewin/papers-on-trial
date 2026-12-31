"""Run one case end to end on a monthly panel."""

import importlib.util
from pathlib import Path

import pandas as pd

from pot.trial.spec import load_spec
from pot.data.contract import validate_monthly
from pot.data.universe import universe_ff
from pot.data.view import PanelView
from pot.portfolio.longshort import SortSettings, long_short_returns


def load_signal_function(case_dir):
    path = Path(case_dir) / "signal.py"
    module_spec = importlib.util.spec_from_file_location(f"case_{Path(case_dir).name}", path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module.compute_signal


def run_case(case_dir, panel: pd.DataFrame) -> pd.DataFrame:
    """Monthly long-minus-short returns of the case's strategy on this panel."""
    validate_monthly(panel)
    spec = load_spec(Path(case_dir) / "spec.yaml")
    view = PanelView(panel)
    ret = view.wide("mthret")
    me = view.wide("mthprc") * view.wide("shrout") / 1000.0
    eligible = view.wide_flag(universe_ff(panel))
    nyse = view.wide_flag(panel["primaryexch"] == "N")
    # The engine takes everything it needs first, and the signal gets its own copy of the
    # data, so signal code cannot change the returns, weights or eligibility used here.
    signal = load_signal_function(case_dir)(PanelView(panel.copy()))
    signal = signal.reindex(index=view.months, columns=ret.columns)
    settings = SortSettings(
        n_quantiles=spec.n_quantiles,
        weighting=spec.weighting,
        breakpoints=spec.breakpoints,
        sign=spec.sign,
    )
    return long_short_returns(signal=signal, ret=ret, me=me, eligible=eligible, nyse=nyse, settings=settings)
