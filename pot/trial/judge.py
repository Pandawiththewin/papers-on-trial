"""From a strategy's monthly returns to the numbers the verdict needs."""

import pandas as pd

from pot.stats.params import VerdictParams
from pot.stats.se import SeriesStats, series_stats
from pot.stats.verdict import StrategyStats
from pot.stats.windows import IN_SAMPLE, POST_PUB, window_labels
from pot.trial.spec import CaseSpec


def window_stats(spec: CaseSpec, returns: pd.DataFrame, window: str, params: VerdictParams) -> SeriesStats:
    """Statistics of ret_ls over the months of one window (see pot.stats.windows)."""
    labels = window_labels(
        returns["yyyymm"], spec.sample_start_year, spec.sample_end_year, spec.publication_year, params.data_end
    )
    return series_stats(returns["ret_ls"].to_numpy(dtype=float)[labels == window], params.newey_west_lags)


def strategy_stats(spec: CaseSpec, gross: pd.DataFrame, net: pd.DataFrame | None, params: VerdictParams) -> StrategyStats:
    """gross and net hold the columns yyyymm and ret_ls, before and after costs.

    net is None when no cost series exists; the strategy is then judged before costs.
    """
    judged = gross if net is None else net
    own = window_stats(spec, judged, IN_SAMPLE, params)
    post = window_stats(spec, judged, POST_PUB, params)
    return StrategyStats(
        paper_id=spec.paper_id,
        basis="gross" if net is None else "net",
        t_gate_gross=window_stats(spec, gross, IN_SAMPLE, params).t_plain,
        t_gate_net=float("nan") if net is None else own.t_plain,
        mean_is=own.mean,
        se_is=own.se_robust,
        mean_pp=post.mean,
        se_pp=post.se_robust,
        n_pp=post.n,
    )
