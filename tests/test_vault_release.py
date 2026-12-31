import dataclasses

import numpy as np
import pandas as pd
import pytest

from pot.stats.params import load_params
from pot.stats.se import series_stats
from pot.trial.spec import load_spec
from pot.vault.release import GateError, RunIdentity, build_release, month_reasons, recheck
from pot.vault.rules import load_rules

SPEC = load_spec("cases/toy_momentum/spec.yaml")  # own years 1965-1975, published 1976
PARAMS = load_params()
RULES = load_rules()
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
    months = {month: (equal(n), equal(n)) for month, n in FULL.items()}
    months |= {196410: (equal(20), equal(20)), 197701: (equal(20), equal(20)), 198001: (equal(20), equal(20))}
    months[196502] = (equal(19), equal(20))
    monthly, holdings = engine_tables(dict(sorted(months.items())))
    report = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS).report
    assert set(report["windows"]) == {"own"}
    assert "series" not in report
    own = report["windows"]["own"]
    # 1965 to 1975 is 132 months; the engine produced 24 of them and one is thin.
    assert (own["calendar_months"], own["released_months"], own["empty_months"]) == (132, 23, 108)
    assert (own["thin_few_stocks"], own["thin_concentrated"], own["thin_overlap"]) == (1, 0, 0)
    assert report["too_thin"] is True
    assert (report["stocks_long"], report["stocks_short"]) == (20, 20)


def test_statistics_use_released_months_only_and_rounded_returns():
    returns = {month: 0.0100049 if month % 2 else -0.0020051 for month in FULL}
    returns[196502] = 9.0  # a thin month: it must not touch any statistic
    months = {month: (equal(n), equal(n)) for month, n in FULL.items()}
    months[196502] = (equal(19), equal(20))
    monthly, holdings = engine_tables(months, returns)
    result = build_release(SPEC, monthly, holdings, identity("sealed"), RULES, PARAMS)
    expected = [0.01 if month % 2 else -0.002 for month in FULL if month != 196502]
    stats = series_stats(expected, PARAMS.newey_west_lags)
    own = result.report["windows"]["own"]
    assert own["mean"] == round(stats.mean, 4)
    assert own["t_plain"] == round(stats.t_plain, 2)
    assert [row["ret"] for row in result.report["series"]] == expected
    assert 196502 not in [row["month"] for row in result.report["series"]]
    assert 196502 not in set(result.cells["yyyymm"])


def test_a_short_window_gets_no_statistics():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in list(FULL)[:19]})
    report = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS).report
    assert report["windows"]["own"]["mean"] is None
    assert report["reproduces"] is None


def test_a_table_that_does_not_match_its_holdings_is_refused():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in FULL})
    for column in ("n_long", "n_eff_short", "max_weight_long"):
        with pytest.raises(GateError):
            build_release(SPEC, monthly.assign(**{column: monthly[column] * 2}), holdings, identity("check"), RULES, PARAMS)
    with pytest.raises(GateError):
        build_release(SPEC, monthly.iloc[1:], holdings, identity("check"), RULES, PARAMS)


def test_recheck_catches_statistics_that_do_not_follow_from_the_series():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in FULL})
    report = build_release(SPEC, monthly, holdings, identity("sealed"), RULES, PARAMS).report
    recheck(report, SPEC, RULES, PARAMS)
    report["windows"]["own"]["t_plain"] = 9.99
    with pytest.raises(GateError):
        recheck(report, SPEC, RULES, PARAMS)


def test_recheck_catches_another_papers_calendar():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in FULL})
    report = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS).report
    with pytest.raises(GateError):
        recheck(report, dataclasses.replace(SPEC, sample_end_year=1974), RULES, PARAMS)
