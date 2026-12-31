import math

import pytest

from pot.stats.params import load_params
from pot.stats.verdict import (
    FADED,
    NEVER_WORKED,
    NO_PROFIT_AFTER_COSTS,
    STILL_WORKS,
    TOO_EARLY,
    StrategyStats,
    judge,
    label,
)

PARAMS = load_params()
NAN = float("nan")

# One strategy per row of the decision table. Columns: id, basis, gross gate t, net gate t,
# own-years mean and standard error, post-publication mean and standard error, post-publication months.
TABLE = [
    StrategyStats("s1", "net", 1.50, 1.00, 0.5, 0.3, 0.4, 0.2, 240),  # fails the first gate
    StrategyStats("s2", "net", 3.00, 2.50, 1.0, 0.2, 0.9, 0.3, 60),  # record too short
    StrategyStats("s3", "net", 5.00, 5.00, 1.0, 0.2, 0.9, 0.2, 240),  # t 4.5 after publication, no clear fall
    StrategyStats("s4", "net", 5.00, 5.00, 1.0, 0.2, 0.4, 0.1, 240),  # t 4.0 after publication, clear fall
    StrategyStats("s5", "net", 2.50, 1.20, 0.3, 0.2, 0.05, 0.2, 240),  # fails the cost gate
    StrategyStats("s6", "net", 5.00, 5.00, 1.0, 0.2, 0.0, 0.15, 240),  # nothing left after publication
    StrategyStats("s7", "net", 3.40, 3.30, 1.0, 0.3, 0.5, 0.3, 240),  # kept half, too noisy to call
    StrategyStats("s8", "gross", 4.00, NAN, 0.8, 0.2, 0.1, 0.2, 240),  # no cost series
    StrategyStats("s9", "net", 3.00, 3.00, 1.0, 0.2, NAN, NAN, 0),  # no post-publication data at all
]


def judged():
    return {v.paper_id: v for v in judge(TABLE, PARAMS)}


def test_every_row_of_the_decision_table():
    v = judged()
    assert (v["s1"].outcome, v["s1"].reason) == (NEVER_WORKED, "not_reproduced")
    assert (v["s2"].outcome, v["s2"].reason) == (TOO_EARLY, "short_record")
    assert (v["s3"].outcome, v["s3"].reason) == (STILL_WORKS, "")
    assert (v["s4"].outcome, v["s4"].reason) == (STILL_WORKS, "weaker")
    assert (v["s5"].outcome, v["s5"].reason) == (NO_PROFIT_AFTER_COSTS, "")
    assert (v["s6"].outcome, v["s6"].reason) == (FADED, "")
    assert (v["s7"].outcome, v["s7"].reason) == (TOO_EARLY, "inconclusive")
    assert (v["s8"].outcome, v["s8"].reason) == (FADED, "")
    assert (v["s9"].outcome, v["s9"].reason) == (TOO_EARLY, "short_record")


def test_luck_adjustment_by_hand():
    v = judged()
    # Still-works family among net strategies: s3, s4, s5, s6, s7 (five tests).
    # One-sided p-values: 3.40e-6, 3.17e-5, 0.4013, 0.5, 0.0478. Times 5/rank, then the
    # smaller of later ranks: 1.70e-5, 7.92e-5, 0.0797, 0.5, 0.5.
    assert v["s3"].q_still_works == pytest.approx(1.69884e-05, rel=1e-4)
    assert v["s4"].q_still_works == pytest.approx(7.91781e-05, rel=1e-4)
    assert v["s5"].q_still_works == pytest.approx(0.5)
    assert v["s6"].q_still_works == pytest.approx(0.5)
    # s7 would pass an unadjusted 5% test (p = 0.0478) but not the adjusted one.
    assert v["s7"].p_still_works == pytest.approx(0.0477904, rel=1e-4)
    assert v["s7"].q_still_works == pytest.approx(0.0796506, rel=1e-4)
    # Decline family among net strategies: s3, s4, s6, s7. s5 failed the cost gate and is left out.
    assert v["s6"].q_decline == pytest.approx(1.26685e-04, rel=1e-4)
    assert v["s4"].q_decline == pytest.approx(0.00729036, rel=1e-4)
    assert v["s7"].q_decline == pytest.approx(0.159062, rel=1e-4)
    assert v["s3"].q_decline == pytest.approx(0.361837, rel=1e-4)
    assert math.isnan(v["s5"].q_decline)
    # Strategies outside every family carry no p-values.
    assert math.isnan(v["s1"].q_still_works) and math.isnan(v["s2"].q_still_works) and math.isnan(v["s9"].q_still_works)


def test_before_costs_strategies_form_their_own_families():
    v = judged()
    # s8 is alone in both of its families, so its adjusted values equal its raw ones.
    assert v["s8"].p_still_works == pytest.approx(0.3085375, rel=1e-5)
    assert v["s8"].q_still_works == pytest.approx(v["s8"].p_still_works)
    assert v["s8"].q_decline == pytest.approx(0.00666416, rel=1e-4)


def test_adding_a_before_costs_strategy_does_not_move_the_net_families():
    without = {v.paper_id: v for v in judge([s for s in TABLE if s.basis == "net"], PARAMS)}
    assert without["s7"].q_still_works == pytest.approx(judged()["s7"].q_still_works)


def test_retention_and_leaning():
    v = judged()
    assert v["s7"].retention == pytest.approx(0.5)
    assert v["s7"].retention_low == pytest.approx(0.0065334, abs=1e-6)
    assert v["s7"].retention_high == pytest.approx(1.3153418, abs=1e-6)
    assert v["s7"].leaning == STILL_WORKS
    assert v["s3"].leaning == ""
    assert math.isnan(v["s1"].retention), "no retention for a strategy that failed a gate"
    assert math.isnan(v["s5"].retention)
    assert math.isnan(v["s9"].retention)


def test_leaning_is_faded_below_half():
    undecided = StrategyStats("u", "net", 3.4, 3.3, 1.0, 0.3, 0.4, 0.3, 240)
    (verdict,) = judge([undecided], PARAMS)
    assert (verdict.outcome, verdict.reason, verdict.leaning) == (TOO_EARLY, "inconclusive", FADED)


def test_gate_statistics_are_rounded_to_two_decimals_first():
    passes = StrategyStats("a", "net", 1.956, 1.956, 1.0, 0.2, 0.9, 0.2, 60)
    fails = StrategyStats("b", "net", 1.954, 1.954, 1.0, 0.2, 0.9, 0.2, 60)
    a, b = judge([passes, fails], PARAMS)
    assert a.outcome == TOO_EARLY
    assert b.outcome == NEVER_WORKED


def test_negative_since_publication_note():
    loser = StrategyStats("n", "net", 5.0, 5.0, 1.0, 0.2, -0.4, 0.2, 240)
    (verdict,) = judge([loser], PARAMS)
    assert verdict.outcome == FADED
    assert verdict.negative_since_publication is True
    assert judged()["s3"].negative_since_publication is False


def test_robust_badge_comes_from_the_bootstrap_values():
    assert judged()["s3"].robust is None
    rw_still = {s.paper_id: 0.2 for s in TABLE} | {"s3": 0.01}
    rw_decline = {s.paper_id: 0.2 for s in TABLE} | {"s6": 0.03}
    v = {x.paper_id: x for x in judge(TABLE, PARAMS, rw_still_works=rw_still, rw_decline=rw_decline)}
    assert v["s3"].robust is True
    assert v["s4"].robust is False
    assert v["s6"].robust is True
    assert v["s8"].robust is False
    assert v["s7"].robust is None, "only still-works and faded labels carry a badge"


def test_labels():
    v = judged()
    assert label(v["s1"]) == "Never worked"
    assert label(v["s3"]) == "Still works"
    assert label(v["s4"]) == "Still works (weaker)"
    assert label(v["s5"]) == "No profit after costs"
    assert label(v["s7"]) == "Too early to tell"
    assert label(v["s8"]) == "Faded (before costs)"


def test_unknown_basis_is_rejected():
    with pytest.raises(ValueError):
        judge([StrategyStats("x", "paper", 3.0, 3.0, 1.0, 0.2, 0.9, 0.2, 240)], PARAMS)


def test_pure_noise_earns_almost_no_positive_labels():
    # 100 strategies with no true return at all, 30 own-years and 30 post-publication years.
    import numpy as np

    from pot.stats.se import series_stats

    rng = np.random.default_rng(2026)
    stats = []
    for k in range(100):
        own, post = rng.normal(0.0, 1.0, 360), rng.normal(0.0, 1.0, 360)
        a, b = series_stats(own, PARAMS.newey_west_lags), series_stats(post, PARAMS.newey_west_lags)
        stats.append(StrategyStats(f"noise{k}", "net", a.t_plain, a.t_plain, a.mean, a.se_robust, b.mean, b.se_robust, b.n))
    outcomes = [v.outcome for v in judge(stats, PARAMS)]
    assert outcomes.count(NEVER_WORKED) >= 90
    assert outcomes.count(STILL_WORKS) == 0
