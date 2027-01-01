"""Run one whole-market case end to end."""

import importlib.util
from pathlib import Path

import numpy as np
import pandas as pd

from pot.market.data import MarketData, case_view, check_whole_months
from pot.market.engine import MarketRun, return_names, run_weights
from pot.market.rules import load_market_rules
from pot.market.spec import MarketSpec, load_market_spec


def load_weights_function(case_dir):
    path = Path(case_dir) / "signal.py"
    module_spec = importlib.util.spec_from_file_location(f"case_{Path(case_dir).name}", path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module.compute_weights


def _checked_column(weights: pd.Series) -> pd.Series:
    if not (pd.api.types.is_numeric_dtype(weights) or pd.api.types.is_bool_dtype(weights)):
        raise ValueError("the weights are not numbers")
    weights = weights.astype(float)
    infinite = int(np.isinf(weights).sum())
    if infinite:
        raise ValueError(f"{infinite} weights are infinite")
    return weights


def case_weights(spec: MarketSpec, compute_weights, view: MarketData) -> pd.DataFrame:
    """The case's own code, and nothing else: one weight per calendar date and traded series, checked for shape."""
    weights = compute_weights(view)
    if len(spec.traded) == 1:
        if not isinstance(weights, pd.Series):
            raise ValueError("compute_weights must return a pandas Series")
        weights = weights.to_frame(spec.traded[0])
    elif not isinstance(weights, pd.DataFrame) or sorted(map(str, weights.columns)) != sorted(spec.traded):
        raise ValueError("compute_weights must return a pandas DataFrame with exactly one column per traded series")
    if not weights.index.equals(view.calendar):
        raise ValueError("compute_weights must return exactly one weight per calendar date, in order")
    return pd.DataFrame({name: _checked_column(weights[name]) for name in spec.traded}, index=view.calendar)


def run_market_case(case_dir, data: MarketData) -> MarketRun:
    """The case's weights turned into returns by the engine."""
    spec = load_market_spec(Path(case_dir) / "spec.yaml")
    if spec.calendar == "daily":
        check_whole_months(data.calendar, load_market_rules().edge_month_max_missing_weekdays)
    weights = case_weights(spec, load_weights_function(case_dir), case_view(spec, data))
    return run_weights(spec, weights, pd.DataFrame({name: data.series(name) for name in return_names(spec)}))
