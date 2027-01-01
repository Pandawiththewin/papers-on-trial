"""One five-day example, worked out by hand.

    day          weight  market   held   strategy   own years
    1999-12-29   1        0.01     -       -
    1999-12-30   0        0.02     1      0.02       yes
    1999-12-31   1       -0.01     0      0.00       yes
    2000-01-03   1        0.03     1      0.03
    2000-01-04   0       -0.02     1     -0.02

Own years: the average weight held is 1/2, and the slope of (0.02, 0) on
(0.02, -0.01) is 0.02 / 0.03 = 2/3. The market sums to 0.02 over the four
days, the strategy to 0.03.
"""

import math

import numpy as np
import pandas as pd
import pytest

from pot.market.activity import position_change_screen, window_activity
from pot.market.engine import monthly_table, own_year_constants, run_weights
from pot.market.judge import market_strategy_stats
from pot.market.rules import load_market_rules
from pot.market.spec import MarketSpec
from pot.stats.params import load_params
from pot.stats.windows import GAP, IN_SAMPLE, POST_PUB

DAYS = pd.to_datetime(["1999-12-29", "1999-12-30", "1999-12-31", "2000-01-03", "2000-01-04"])
WEIGHTS = pd.Series([1.0, 0.0, 1.0, 1.0, 0.0], index=DAYS)
MARKET = pd.Series([0.01, 0.02, -0.01, 0.03, -0.02], index=DAYS)
JUDGED = {
    "excess": [0.02, 0.0, 0.03, -0.02],
    "timing": [0.01, 0.005, 0.015, -0.01],
    "alpha": [0.02 / 3, 0.02 / 3, 0.01, -0.02 / 3],
}
RULES = load_market_rules()
PARAMS = load_params()


def spec_for(judged="excess", sign=1, calendar="daily", years=(1999, 1999, 1999)):
    return MarketSpec("demo", "Demo", calendar, (), (), judged, *years, sign, (), ())


def test_todays_weight_earns_tomorrows_return():
    run = run_weights(spec_for(), WEIGHTS, MARKET)
    assert run.periods.index.equals(DAYS[1:])
    assert run.held["mkt"].tolist() == [1.0, 0.0, 1.0, 1.0]
    assert run.periods["strategy"].tolist() == pytest.approx([0.02, 0.0, 0.03, -0.02])
    assert run.periods["benchmark"].tolist() == [0.02, -0.01, 0.03, -0.02]


@pytest.mark.parametrize("judged", JUDGED)
def test_the_three_judged_series(judged):
    run = run_weights(spec_for(judged), WEIGHTS, MARKET)
    assert run.w_bar == {"mkt": pytest.approx(1 / 2)}
    assert run.beta == pytest.approx(2 / 3)
    assert run.periods["judged"].tolist() == pytest.approx(JUDGED[judged])


@pytest.mark.parametrize("judged", JUDGED)
def test_a_paper_that_predicts_a_loss_is_held_the_other_way_round(judged):
    run = run_weights(spec_for(judged, sign=-1), WEIGHTS, MARKET)
    assert run.held["mkt"].tolist() == [-1.0, 0.0, -1.0, -1.0]
    assert run.periods["judged"].tolist() == pytest.approx([-value for value in JUDGED[judged]])


def test_later_years_do_not_move_the_frozen_numbers():
    # The weight of 31 December earns January's return, so it is no part of the own years either.
    run = run_weights(spec_for(), WEIGHTS + [0, 0, 5, 5, 5], MARKET * [1, 1, 1, 9, 9])
    assert (run.w_bar["mkt"], run.beta) == pytest.approx((1 / 2, 2 / 3))


def test_own_year_constants_need_own_years_and_a_moving_benchmark():
    held, flat = pd.DataFrame({"mkt": [1.0, 0.0]}), pd.Series([0.01, 0.01])
    with pytest.raises(ValueError, match="own years"):
        own_year_constants(held, flat, flat, np.array([False, False]))
    with pytest.raises(ValueError, match="does not vary"):
        own_year_constants(held, flat, flat, np.array([True, True]))


def test_an_unknown_choice_is_refused():
    with pytest.raises(ValueError, match="judged"):
        run_weights(spec_for("sharpe"), WEIGHTS, MARKET)


def test_empty_edges_are_left_out_and_a_hole_in_the_middle_is_refused():
    run = run_weights(spec_for(), WEIGHTS, MARKET.where(DAYS != DAYS[4]))
    assert len(run.periods) == 3
    with pytest.raises(ValueError, match="1 periods without a weight"):
        run_weights(spec_for(), WEIGHTS.where(DAYS != DAYS[2]), MARKET)
    with pytest.raises(ValueError, match="1 periods without a return"):
        run_weights(spec_for(), WEIGHTS, MARKET.where(DAYS != DAYS[2]))
    with pytest.raises(ValueError, match="no period"):
        run_weights(spec_for(), WEIGHTS * np.nan, MARKET)


def test_daily_returns_are_summed_inside_whole_months():
    run = run_weights(spec_for("timing"), WEIGHTS, MARKET)
    # December is left out: its first day has no weight behind it.
    assert run.monthly["yyyymm"].tolist() == [200001]
    assert run.monthly["ret_ls"].tolist() == pytest.approx([0.015 - 0.01])
    assert run.monthly["strategy"].tolist() == pytest.approx([0.03 - 0.02])
    assert run.monthly["benchmark"].tolist() == pytest.approx([0.03 - 0.02])


def test_a_monthly_case_keeps_its_own_months():
    dates = pd.to_datetime(["1999-10-29", "1999-11-30", "1999-12-31", "2000-01-31"])
    weights = pd.Series([1.0, 2.0, 3.0, 0.0], index=dates)
    run = run_weights(spec_for(calendar="monthly"), weights, pd.Series([0.5, 0.01, 0.02, 0.03], index=dates))
    assert run.monthly["yyyymm"].tolist() == [199911, 199912, 200001]
    assert run.monthly["ret_ls"].tolist() == pytest.approx([0.01, 0.04, 0.09])
    assert monthly_table(run.periods, dates).equals(run.monthly)


@pytest.mark.parametrize("judged, total", [("excess", 0.03), ("timing", 0.02), ("alpha", 0.05 / 3)])
def test_changes_turnover_and_break_even_cost(judged, total):
    # Own years cover all four days: held 1, 0, 1, 1 changes twice, by 1 each time.
    run = run_weights(spec_for(judged), WEIGHTS, MARKET)
    activity = window_activity(spec_for(judged, years=(1999, 2000, 2000)), run, RULES, PARAMS)[IN_SAMPLE]
    assert (activity.periods, activity.position_changes) == (4, 2)
    assert activity.turnover_per_period == pytest.approx(2 / 4)
    assert activity.break_even_cost == pytest.approx(total / 2)


def test_each_window_counts_its_own_trades():
    activity = window_activity(spec_for("timing"), run_weights(spec_for("timing"), WEIGHTS, MARKET), RULES, PARAMS)
    # 30 December: the first position is not a change. 31 December: sold. 3 January: bought back.
    own, gap, post = activity[IN_SAMPLE], activity[GAP], activity[POST_PUB]
    assert (own.periods, own.position_changes) == (2, 1)
    assert own.break_even_cost == pytest.approx(0.015)
    assert (post.periods, post.position_changes) == (2, 1)
    assert post.break_even_cost == pytest.approx(0.005)
    assert (gap.periods, gap.position_changes) == (0, 0)
    assert math.isnan(gap.turnover_per_period)
    assert math.isnan(gap.break_even_cost)


def test_without_trades_the_break_even_cost_is_undefined():
    run = run_weights(spec_for(), WEIGHTS * 0 + 1, MARKET)
    activity = window_activity(spec_for(), run, RULES, PARAMS)[POST_PUB]
    assert activity.position_changes == 0
    assert activity.turnover_per_period == 0
    assert math.isnan(activity.break_even_cost)


def test_rounding_noise_is_not_a_trade():
    run = run_weights(spec_for(), WEIGHTS * 0 + [1, 1 + 1e-12, 1, 1 - 1e-12, 1], MARKET)
    assert window_activity(spec_for(), run, RULES, PARAMS)[POST_PUB].position_changes == 0


@pytest.mark.parametrize("changes, passed", [(19, False), (20, True)])
def test_the_screen_needs_twenty_changes_after_publication(changes, passed):
    days = pd.bdate_range("1999-11-01", "2000-12-29")
    post = np.flatnonzero(days.year == 2000)
    held = np.zeros(len(days))
    held[1::2] = 1.0  # busy in the own years, which must not count
    held[post] = held[post[0] - 1]
    for change in range(changes):
        held[post[3 + change] :] = 1.0 - held[post[3 + change] :]
    weights = pd.Series(np.append(held[1:], 0.0), index=days)
    market = pd.Series(np.sin(np.arange(len(days))), index=days)
    screen = position_change_screen(spec_for(), run_weights(spec_for(), weights, market), RULES, PARAMS)
    assert (screen.count, screen.minimum, screen.passed) == (changes, 20, passed)


def test_the_verdict_numbers_come_from_the_monthly_judged_series():
    dates = pd.to_datetime(["1999-10-29", "1999-11-30", "1999-12-31", "2000-01-31", "2000-02-29", "2000-03-31"])
    market = pd.Series([0.5, 0.01, 0.03, 0.02, 0.04, 0.06], index=dates)
    spec = spec_for(calendar="monthly")
    stats = market_strategy_stats(spec, run_weights(spec, market * 0 + 1, market), PARAMS)
    assert (stats.paper_id, stats.basis, stats.n_pp) == ("demo", "gross", 3)
    assert stats.t_gate_gross == pytest.approx(2.0)  # 0.01 and 0.03: mean 0.02, standard error 0.01
    assert math.isnan(stats.t_gate_net)
    assert stats.mean_pp == pytest.approx(0.04)
    assert stats.se_pp == pytest.approx(0.02 / math.sqrt(3))


# Two traded series, s and b, judged against the fixed mix of 60% s and 40% b.
#
#     day          held s, b     s      b       strategy  mix      own years
#     1999-12-30   1.0  0.0    0.02   0.015     0.02      0.018    yes
#     1999-12-31   0.0  1.0   -0.01   0.01      0.01     -0.002    yes
#     2000-01-03   0.5  0.5    0.03  -0.01      0.01      0.014
#     2000-01-04   1.0  0.0   -0.02   0.01     -0.02     -0.008
#
# Own years: both average weights are 1/2; the slope is (0.02 - 0.01) / (0.018 + 0.002) = 1/2.
PAIR_WEIGHTS = pd.DataFrame({"s": [1.0, 0.0, 0.5, 1.0, 0.0], "b": [0.0, 1.0, 0.5, 0.0, 1.0]}, index=DAYS)
PAIR = pd.DataFrame({"s": [0.01, 0.02, -0.01, 0.03, -0.02], "b": [0.01, 0.015, 0.01, -0.01, 0.01]}, index=DAYS)
PAIR_JUDGED = {
    "excess": [0.02, 0.01, 0.01, -0.02],
    "timing": [0.0025, 0.01, 0.0, -0.015],
    "alpha": [0.011, 0.011, 0.003, -0.016],
}


def pair_spec(judged="excess", years=(1999, 1999, 1999), benchmark=(("s", 0.6), ("b", 0.4)), sign=1):
    return MarketSpec("demo", "Demo", "daily", (), (), judged, *years, sign, (), (), ("s", "b"), benchmark)


@pytest.mark.parametrize("judged", PAIR_JUDGED)
def test_two_series_against_a_fixed_mix(judged):
    run = run_weights(pair_spec(judged), PAIR_WEIGHTS, PAIR)
    assert run.held.to_numpy().tolist() == [[1.0, 0.0], [0.0, 1.0], [0.5, 0.5], [1.0, 0.0]]
    assert run.periods["strategy"].tolist() == pytest.approx([0.02, 0.01, 0.01, -0.02])
    assert run.periods["benchmark"].tolist() == pytest.approx([0.018, -0.002, 0.014, -0.008])
    assert run.w_bar == {"s": pytest.approx(0.5), "b": pytest.approx(0.5)}
    assert run.beta == pytest.approx(0.5)
    assert run.periods["judged"].tolist() == pytest.approx(PAIR_JUDGED[judged])


@pytest.mark.parametrize("judged, total", [("excess", 0.02), ("timing", -0.0025), ("alpha", 0.009)])
def test_a_date_counts_once_and_turnover_adds_over_the_series(judged, total):
    spec = pair_spec(judged)
    activity = window_activity(pair_spec(years=(1999, 2000, 2000)), run_weights(spec, PAIR_WEIGHTS, PAIR), RULES, PARAMS)
    # The weights move by 1 + 1, then 1/2 + 1/2, then 1/2 + 1/2: three dates, four units.
    assert (activity[IN_SAMPLE].periods, activity[IN_SAMPLE].position_changes) == (4, 3)
    assert activity[IN_SAMPLE].turnover_per_period == pytest.approx(4 / 4)
    assert activity[IN_SAMPLE].break_even_cost == pytest.approx(total / 4)


def test_a_predicted_loss_turns_every_series_round():
    run = run_weights(pair_spec("alpha", sign=-1), PAIR_WEIGHTS, PAIR)
    assert run.periods["judged"].tolist() == pytest.approx([-value for value in PAIR_JUDGED["alpha"]])


def test_the_benchmark_may_be_a_series_that_is_not_traded():
    spec = MarketSpec("demo", "Demo", "daily", (), (), "alpha", 1999, 1999, 1999, 1, (), (), ("s",), (("b", 1.0),))
    run = run_weights(spec, PAIR_WEIGHTS["s"], PAIR)
    assert run.periods["benchmark"].tolist() == [0.015, 0.01, -0.01, 0.01]
    # Own years: s earned 0.02 and 0, b earned 0.015 and 0.01, so the slope is 4.
    assert run.beta == pytest.approx(4.0)
    assert run.periods["judged"].tolist() == pytest.approx([0.02 - 0.06, -0.04, 0.015 + 0.04, -0.02 - 0.04])


def test_a_hole_in_any_series_is_refused():
    with pytest.raises(ValueError, match="1 periods without a weight"):
        run_weights(pair_spec(), PAIR_WEIGHTS.mask(PAIR_WEIGHTS == 0.5).assign(s=PAIR_WEIGHTS["s"]), PAIR)
    with pytest.raises(ValueError, match="1 periods without a return"):
        run_weights(pair_spec(), PAIR_WEIGHTS, PAIR.assign(b=PAIR["b"].where(DAYS != DAYS[2])))
