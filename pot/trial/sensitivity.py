# Built and tested on made-up data. Not part of version 1.
"""Would a paper's label be another one at half or at double trading cost?"""

from collections.abc import Callable
from dataclasses import dataclass

import pandas as pd

from pot.stats.params import VerdictParams
from pot.stats.verdict import judge, label
from pot.trial.judge import strategy_stats
from pot.trial.spec import CaseSpec

SCALES = (0.5, 1.0, 2.0)


@dataclass(frozen=True)
class CostSensitivity:
    labels: dict[float, str]  # by cost scale, each of SCALES
    changes: bool  # whether any label differs from the one at scale 1


def cost_sensitivity(
    spec: CaseSpec, gross: pd.DataFrame, net_at: Callable[[float], pd.DataFrame], params: VerdictParams
) -> CostSensitivity:
    """The label at half, normal and double cost, with the paper judged on its own.

    gross holds yyyymm and ret_ls before costs; net_at(scale) returns the
    same columns after costs. Alone, a paper gets no adjustment for the luck
    of many tests, so its label here can differ from the one on the scoreboard.
    """
    labels = {}
    for scale in SCALES:
        (verdict,) = judge([strategy_stats(spec, gross, net_at(scale), params)], params)
        labels[scale] = label(verdict)
    return CostSensitivity(labels, any(text != labels[1.0] for text in labels.values()))
