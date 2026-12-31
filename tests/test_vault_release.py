import dataclasses

import numpy as np
import pandas as pd
import pytest

from pot.stats.params import load_params
from pot.stats.se import series_stats
from pot.trial.spec import load_spec
from pot.vault.release import GateError, InteriorGap, RunIdentity, build_release, month_log, month_reasons, recheck
from pot.vault.rules import load_rules

SPEC = load_spec("cases/toy_momentum/spec.yaml")  # own years 1965-1975, published 1976
PARAMS = load_params()
RULES = load_rules()
LAST = 196612  # the last month of FULL, and of the data in most tests
OWN = [year * 100 + month for year in range(1965, 1976) for month in range(1, 13)]
FULL = {month: 20 for year in (1965, 1966) for month in range(year * 100 + 1, year * 100 + 13)}


def identity(mode):
    return RunIdentity("toy_momentum", "r-20270203-192210", "a" * 40, "b" * 64, mode)


def one_side(month, side, weights, first_permno):
    weights = np.asarray(weights, dtype=float)
    permnos = np.arange(first_permno, first_permno + len(weights))
    return pd.DataFrame({"yyyymm": month, "side": side, "permno": permnos, "weight": weights / weights.sum()})


def engine_tables(months, returns=None):
    """months: {yyyymm: (long weights, short weights)}. The monthly table a real engine run would give."""
    rng = np.random.default_rng(3)
    rows, held = [], []
    for month, (long, short) in months.items():
        sides = {"long": one_side(month, "long", long, 1), "short": one_side(month, "short", short, 1001)}
        ret = {side: float(rng.normal(0.01, 0.03)) for side in sides}
        row = {"yyyymm": month, "ret_long": ret["long"], "ret_short": ret["short"], "ret_ls": ret["long"] - ret["short"]}
        if returns is not None:
            row["ret_ls"] = returns[month]
        for side, table in sides.items():
            row[f"n_{side}"] = len(table) + 1  # one more stock was formed but had no return
            row[f"n_{side}_missing"] = 1
            row[f"n_eff_{side}"] = 1.0 / float((table["weight"] ** 2).sum())
            row[f"max_weight_{side}"] = float(table["weight"].max())
            held.append(table)
        rows.append(row)
    return pd.DataFrame(rows), pd.concat(held, ignore_index=True)


def equal(n):
    return [1.0] * n


def test_a_side_of_nineteen_is_too_small_and_twenty_is_enough():
    _, holdings = engine_tables({196501: (equal(20), equal(20)), 196502: (equal(19), equal(20)), 196503: (equal(20), equal(19))})
    assert list(month_reasons(holdings, RULES)) == ["ok", "few_stocks", "few_stocks"]


@pytest.mark.parametrize(
    "weights,expected",
    [
        # One stock at 25% and 19 equal others: 1 / (0.0625 + 0.5625 / 19) = 10.9.
        ([0.25] + [0.75 / 19] * 19, "ok"),
        # One stock at 40% and 19 equal others: 1 / (0.16 + 0.36 / 19) = 5.6.
        ([0.40] + [0.60 / 19] * 19, "concentrated"),
        # Twenty names, but 17 of them are dust: 1 / (0.16 + 0.09 + 0.09) = 2.9.
        ([0.40, 0.30, 0.30] + [1e-9] * 17, "concentrated"),
        ([0.41] + [0.59 / 1000] * 1000, "concentrated"),
    ],
)
def test_lopsided_sides(weights, expected):
    _, holdings = engine_tables({196501: (weights, equal(20))})
    assert month_reasons(holdings, RULES).loc[196501] == expected


def test_the_forty_percent_cap_works_on_its_own():
    loose = dataclasses.replace(RULES, min_effective=1)
    _, holdings = engine_tables({1: ([0.40] + [0.60 / 60] * 60, equal(20)), 2: ([0.41] + [0.59 / 59] * 59, equal(20))})
    assert list(month_reasons(holdings, loose)) == ["ok", "concentrated"]


def red_team_sides():
    """Two sides over the same 20 stocks, each acceptable to a rule that looks at one side at a time
    without counting effective stocks: 40% against 2% in one target stock."""
    rng = np.random.default_rng(0)
    long = np.array([0.40] + [0.60 / 19] * 19)
    short = np.array([0.02] + list(0.98 / 19 * (1 + rng.uniform(-0.01, 0.01, 19))))
    return long / long.sum(), short / short.sum()


def test_the_red_team_portfolio_recovers_a_stock_and_the_gate_stops_it():
    long, short = red_team_sides()
    returns = np.random.default_rng(1).normal(0.01, 0.12, 20)
    # The attack: with both side returns, remove the 19 others and read off the target.
    a, b = round(float(long @ returns), 4), round(float(short @ returns), 4)
    scale = long[1:].sum() / short[1:].sum()
    recovered = (a - scale * b) / (long[0] - scale * short[0])
    assert abs(recovered - returns[0]) < 0.002
    # The gate: the long side is lopsided. Even with that rule off, long minus short is mostly the target.
    held = pd.concat([one_side(196501, "long", long, 1), one_side(196501, "short", short, 1)], ignore_index=True)
    assert month_reasons(held, RULES).loc[196501] == "concentrated"
    crafted = pd.concat(
        [one_side(196501, "long", [0.24] + [0.76 / 19] * 19, 1), one_side(196501, "short", [0.02] + [0.98 / 19] * 19, 1)]
    )
    assert month_reasons(crafted, RULES).loc[196501] == "overlap"


def test_identical_sides_leave_nothing_to_release():
    held = pd.concat([one_side(196501, "long", equal(30), 1), one_side(196501, "short", equal(30), 1)])
    assert month_reasons(held, RULES).loc[196501] == "overlap"


@pytest.mark.parametrize("bad", [0.0, -0.1, float("nan"), float("inf")])
def test_impossible_weights_stop_the_gate(bad):
    _, holdings = engine_tables({196501: (equal(20), equal(20))})
    holdings.loc[0, "weight"] = bad
    with pytest.raises(GateError):
        month_reasons(holdings, RULES)


def test_a_check_report_covers_the_own_years_only():
    months = {month: (equal(20), equal(20)) for month in OWN[13:]}  # nothing at all for the first eleven months
    months |= {196410: (equal(20), equal(20)), 197701: (equal(20), equal(20)), 198001: (equal(20), equal(20))}
    months |= {196512: (equal(19), equal(20)), 196601: (equal(20), [0.41] + [0.01] * 59)}
    monthly, holdings = engine_tables(dict(sorted(months.items())))
    report = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS, 198001).report
    assert set(report["windows"]) == {"own"}
    assert "series" not in report
    own = report["windows"]["own"]
    # 1965 to 1975 is 132 months. The first 13 are empty or thin, so 119 are released; both numbers are rounded.
    assert (own["calendar_months"], own["released_months"], own["leading_months"]) == (132, 120, 12)
    assert set(own) == {"calendar_months", "released_months", "leading_months", "mean", "t_plain", "t_robust"}
    assert report["too_thin"] is False
    assert (report["stocks_long"], report["stocks_short"]) == ("20-49", "20-49")


def test_stock_counts_leave_as_a_band():
    for (long, short), expected in {
        (49, 50): ("20-49", "50-99"),
        (99, 100): ("50-99", "100-199"),
        (199, 200): ("100-199", "200-499"),
        (499, 500): ("200-499", "500-999"),
        (999, 1000): ("500-999", "1000+"),
    }.items():
        # The average decides: half a stock more in every second month does not reach the next band.
        months = {month: (equal(long + month % 2), equal(short)) for month in FULL}
        monthly, holdings = engine_tables(months)
        report = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS, LAST).report
        assert (report["stocks_long"], report["stocks_short"]) == expected


def test_statistics_use_released_months_only_and_rounded_returns():
    returns = {month: 0.0100049 if month % 2 else -0.0020051 for month in FULL}
    returns[196501] = 9.0  # a thin month: it must not touch any statistic
    months = {month: (equal(n), equal(n)) for month, n in FULL.items()}
    months[196501] = (equal(19), equal(20))
    monthly, holdings = engine_tables(months, returns)
    result = build_release(SPEC, monthly, holdings, identity("sealed"), RULES, PARAMS, LAST)
    expected = [0.01 if month % 2 else -0.002 for month in FULL if month != 196501]
    stats = series_stats(expected, PARAMS.newey_west_lags)
    own = result.report["windows"]["own"]
    assert own["mean"] == round(stats.mean, 4)
    assert own["t_plain"] == round(stats.t_plain, 2)
    assert [row["ret"] for row in result.report["series"]] == expected
    assert 196501 not in [row["month"] for row in result.report["series"]]
    assert 196501 not in set(result.cells["yyyymm"])


THIN = (equal(19), equal(20))


@pytest.mark.parametrize("mode", ["check", "sealed"])
@pytest.mark.parametrize(
    "changes",
    [
        {196602: THIN},
        {196602: None},  # no portfolio at all
        {196502: THIN},  # the first month passes, so this is not a leading month
        {196501: THIN, 196503: THIN},
        {196612: THIN},  # the last month: otherwise the end of the series could say something as well
        {196611: None, 196612: None},
        {196602: ([0.41] + [0.01] * 59, equal(20))},
    ],
)
def test_a_month_missing_after_the_first_released_one_refuses_everything(mode, changes):
    months = {month: (equal(20), equal(20)) for month in FULL} | changes
    monthly, holdings = engine_tables({month: sides for month, sides in months.items() if sides})
    with pytest.raises(InteriorGap):
        build_release(SPEC, monthly, holdings, identity(mode), RULES, PARAMS, LAST)


def test_the_gap_rule_comes_from_the_rules_file():
    months = {month: (equal(20), equal(20)) for month in FULL} | {196602: THIN}
    monthly, holdings = engine_tables(months)
    loose = dataclasses.replace(RULES, max_interior_gap_months=1)
    assert build_release(SPEC, monthly, holdings, identity("check"), loose, PARAMS, LAST)


def test_the_rounded_counts_do_not_give_the_exact_ones_away():
    """Rounded separately, 126 and 6 would become 120 and 0: a sum that only one start can explain."""
    for lost in range(0, 100):
        monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in OWN[lost:]})
        own = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS, 197512).report["windows"]["own"]
        assert own["released_months"] + own["leading_months"] == 132
        assert abs(own["leading_months"] - lost) <= 6


def test_the_reasons_are_for_the_vaults_log_only():
    months = {month: (equal(20), equal(20)) for month in FULL} | {196501: THIN, 196602: ([0.41] + [0.01] * 59, equal(20))}
    del months[196605]
    _, holdings = engine_tables(months)
    text = month_log(SPEC, holdings, "sealed", RULES, PARAMS, LAST)
    assert text.splitlines() == ["196501 few_stocks", "196602 concentrated", "196605 empty", "released 21 of 24"]


def test_a_short_window_gets_no_statistics():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in list(FULL)[:19]})
    report = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS, 196607).report
    assert report["windows"]["own"]["mean"] is None
    assert report["reproduces"] is None


def test_a_table_that_does_not_match_its_holdings_is_refused():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in FULL})
    for column in ("n_long", "n_eff_short", "max_weight_long"):
        with pytest.raises(GateError):
            build_release(SPEC, monthly.assign(**{column: monthly[column] * 2}), holdings, identity("check"), RULES, PARAMS, LAST)
    with pytest.raises(GateError):
        build_release(SPEC, monthly.iloc[1:], holdings, identity("check"), RULES, PARAMS, LAST)


def test_recheck_catches_statistics_that_do_not_follow_from_the_series():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in FULL})
    report = build_release(SPEC, monthly, holdings, identity("sealed"), RULES, PARAMS, LAST).report
    recheck(report, SPEC, RULES, PARAMS)
    report["windows"]["own"]["t_plain"] = 9.99
    with pytest.raises(GateError):
        recheck(report, SPEC, RULES, PARAMS)


def test_recheck_catches_a_gap_in_the_series():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in FULL})
    loose = dataclasses.replace(RULES, max_interior_gap_months=1)
    keep = monthly["yyyymm"] != 196602
    holdings = holdings[holdings["yyyymm"] != 196602]
    report = build_release(SPEC, monthly[keep], holdings, identity("sealed"), loose, PARAMS, LAST).report
    recheck(report, SPEC, loose, PARAMS)
    with pytest.raises(GateError):
        recheck(report, SPEC, RULES, PARAMS)


def test_recheck_catches_another_papers_calendar():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in FULL})
    report = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS, LAST).report
    with pytest.raises(GateError):
        recheck(report, dataclasses.replace(SPEC, sample_end_year=1974), RULES, PARAMS)
