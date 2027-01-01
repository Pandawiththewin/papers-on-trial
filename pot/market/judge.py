"""The numbers the verdict needs for a whole-market strategy, before costs."""

from pot.market.engine import MarketRun
from pot.market.spec import MarketSpec
from pot.stats.params import VerdictParams
from pot.stats.verdict import StrategyStats
from pot.trial.judge import strategy_stats


def market_strategy_stats(spec: MarketSpec, run: MarketRun, params: VerdictParams) -> StrategyStats:
    """Market strategies have no cost series, so they are always judged before costs.

    strategy_stats reads only the paper id and the window years of a spec, which both kinds of spec have.
    """
    return strategy_stats(spec, run.monthly[["yyyymm", "ret_ls"]], None, params)
