"""The verdict: which of five outcomes each strategy gets.

The rules are fixed before any real result exists. For each strategy the first
matching row wins:

1. never_worked           not reproduced in the paper's own years, before costs
2. too_early              fewer post-publication months than the minimum (reason "short_record")
3. still_works            the post-publication return is positive beyond luck
                          (reason "weaker" if it also fell beyond luck)
4. no_profit_after_costs  not reproduced in the paper's own years once costs are taken off
5. faded                  the return fell beyond luck
6. too_early              anything else (reason "inconclusive")

"Beyond luck" means the test survives the Benjamini-Hochberg adjustment inside its
family. There are four families: the still-works tests and the decline tests, each
kept separate for strategies judged after costs ("net") and strategies with no
cost series ("gross").
"""

import math
from dataclasses import dataclass
from typing import Mapping, Sequence

import numpy as np

from pot.stats.multiplicity import bh_adjust, upper_p
from pot.stats.params import VerdictParams
from pot.stats.retention import fieller_interval

NEVER_WORKED = "never_worked"
TOO_EARLY = "too_early"
STILL_WORKS = "still_works"
NO_PROFIT_AFTER_COSTS = "no_profit_after_costs"
FADED = "faded"

LABELS = {
    NEVER_WORKED: "Never worked",
    TOO_EARLY: "Too early to tell",
    STILL_WORKS: "Still works",
    NO_PROFIT_AFTER_COSTS: "No profit after costs",
    FADED: "Faded",
}


@dataclass(frozen=True)
class StrategyStats:
    """What the verdict needs to know about one strategy. Returns are signed so the
    paper's predicted direction is positive."""

    paper_id: str
    basis: str  # "net": judged on returns after costs. "gross": no cost series exists
    t_gate_gross: float  # plain t-statistic in the paper's own years, before costs
    t_gate_net: float  # the same after costs (ignored when basis is "gross")
    mean_is: float  # mean of the judged series in the paper's own years
    se_is: float  # its robust standard error
    mean_pp: float  # mean of the judged series after publication
    se_pp: float  # its robust standard error
    n_pp: int  # post-publication months


@dataclass(frozen=True)
class Verdict:
    paper_id: str
    outcome: str
    reason: str  # "", "not_reproduced", "short_record", "weaker" or "inconclusive"
    basis: str
    t_pp: float
    p_still_works: float  # nan when the strategy is not in the still-works family
    q_still_works: float
    z_decline: float
    p_decline: float  # nan when the strategy is not in the decline family
    q_decline: float
    retention: float  # post-publication mean over own-years mean; nan if a gate failed
    retention_low: float
    retention_high: float
    leaning: str  # for "inconclusive" only: STILL_WORKS or FADED
    negative_since_publication: bool
    robust: bool | None  # whether the label also passes the bootstrap check; None if not checked


def judge(
    stats: Sequence[StrategyStats],
    params: VerdictParams,
    rw_still_works: Mapping[str, float] | None = None,
    rw_decline: Mapping[str, float] | None = None,
) -> list[Verdict]:
    """Give every strategy its outcome. All strategies must be passed together,
    because the luck adjustment depends on the whole family.

    rw_still_works and rw_decline are optional bootstrap-adjusted p-values by
    paper_id (see pot.stats.bootstrap). They only set the "robust" badge.
    """
    for s in stats:
        if s.basis not in ("net", "gross"):
            raise ValueError("basis must be 'net' or 'gross'")
    n = len(stats)

    def column(name: str) -> np.ndarray:
        return np.array([getattr(s, name) for s in stats], dtype=float)

    is_gross = np.array([s.basis == "gross" for s in stats], dtype=bool)
    decimals = params.gate_round_decimals
    passes_gross_gate = np.round(column("t_gate_gross"), decimals) >= params.gate_t
    cost_ok = is_gross | (np.round(column("t_gate_net"), decimals) >= params.gate_t)
    n_pp = column("n_pp")
    long_enough = n_pp >= params.min_post_pub_months
    mean_is, se_is, mean_pp, se_pp = column("mean_is"), column("se_is"), column("mean_pp"), column("se_pp")
    with np.errstate(divide="ignore", invalid="ignore"):
        t_pp = mean_pp / se_pp
        z_decline = (mean_is - mean_pp) / np.sqrt(se_is**2 + se_pp**2)

    in_still_family = passes_gross_gate & long_enough & np.isfinite(t_pp)
    in_decline_family = in_still_family & cost_ok & np.isfinite(z_decline)
    p_still, q_still = np.full(n, np.nan), np.full(n, np.nan)
    p_decline, q_decline = np.full(n, np.nan), np.full(n, np.nan)
    for basis_members in (is_gross, ~is_gross):
        family = in_still_family & basis_members
        if family.any():
            p_still[family] = upper_p(t_pp[family])
            q_still[family] = bh_adjust(p_still[family])
        family = in_decline_family & basis_members
        if family.any():
            p_decline[family] = upper_p(z_decline[family])
            q_decline[family] = bh_adjust(p_decline[family])
    still = in_still_family & (q_still <= params.fdr_q)
    declined = in_decline_family & (q_decline <= params.fdr_q)

    verdicts = []
    nan = float("nan")
    for i, s in enumerate(stats):
        if not passes_gross_gate[i]:
            outcome, reason = NEVER_WORKED, "not_reproduced"
        elif not long_enough[i]:
            outcome, reason = TOO_EARLY, "short_record"
        elif still[i]:
            outcome, reason = STILL_WORKS, "weaker" if declined[i] else ""
        elif not cost_ok[i]:
            outcome, reason = NO_PROFIT_AFTER_COSTS, ""
        elif declined[i]:
            outcome, reason = FADED, ""
        else:
            outcome, reason = TOO_EARLY, "inconclusive"

        retention, low, high = nan, nan, nan
        if passes_gross_gate[i] and cost_ok[i] and n_pp[i] > 0:
            retention, low, high = fieller_interval(
                float(mean_pp[i]), float(se_pp[i]), float(mean_is[i]), float(se_is[i]), params.retention_interval_level
            )
        leaning = ""
        if reason == "inconclusive" and math.isfinite(retention):
            leaning = STILL_WORKS if retention >= params.leaning_threshold else FADED
        robust = None
        if outcome == STILL_WORKS and rw_still_works is not None:
            robust = bool(rw_still_works[s.paper_id] <= params.bootstrap_familywise_level)
        if outcome == FADED and rw_decline is not None:
            robust = bool(rw_decline[s.paper_id] <= params.bootstrap_familywise_level)
        verdicts.append(
            Verdict(
                paper_id=s.paper_id,
                outcome=outcome,
                reason=reason,
                basis=s.basis,
                t_pp=float(t_pp[i]),
                p_still_works=float(p_still[i]),
                q_still_works=float(q_still[i]),
                z_decline=float(z_decline[i]),
                p_decline=float(p_decline[i]),
                q_decline=float(q_decline[i]),
                retention=retention,
                retention_low=low,
                retention_high=high,
                leaning=leaning,
                negative_since_publication=bool(np.isfinite(t_pp[i]) and t_pp[i] <= params.negative_note_t),
                robust=robust,
            )
        )
    return verdicts


def label(verdict: Verdict) -> str:
    """The words shown on the scoreboard."""
    text = LABELS[verdict.outcome]
    if verdict.reason == "weaker":
        text += " (weaker)"
    if verdict.basis == "gross":
        text += " (before costs)"
    return text
