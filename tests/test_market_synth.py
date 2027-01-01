import numpy as np
import pandas as pd
import pytest

from pot.market.api import trading_day_from_month_end, trading_day_of_month
from pot.market.data import check_whole_months, yyyymm
from pot.synth.market import (
    CALM, DAILY_SD, EVENT_NOTICE, STEADY_PREMIUM, TREND_DRIFT, TURN_PREMIUM, WILD, make_market, to_monthly, trading_calendar,
)

YEARS = (1960, 1999)


def test_the_calendar_is_weekdays_without_the_fixed_holidays():
    days = trading_calendar(1998, 1999)
    assert (days.day_of_week < 5).all()
    closed = pd.to_datetime(["1998-01-01", "1998-12-25", "1999-01-01"])  # 4 July and 30 May 1998 were Saturdays
    assert not days.isin(closed).any()
    assert len(days) == len(pd.bdate_range("1998-01-01", "1999-12-31")) - 3
    check_whole_months(days, 1)


def test_the_same_seed_gives_the_same_market():
    a, b, c = (make_market(seed, 1990, 1992, effect="trend").series("mkt") for seed in (1, 1, 2))
    assert a.equals(b)
    assert not a.equals(c)


def test_the_null_market_has_the_planted_mean_and_spread():
    x = make_market(1, *YEARS).series("mkt")
    assert x.std() == pytest.approx(DAILY_SD, rel=0.03)
    assert abs(x.mean()) < 3 * DAILY_SD / np.sqrt(len(x))
    lifted = make_market(1, *YEARS, premium=0.0003).series("mkt")
    np.testing.assert_allclose(lifted - x, 0.0003, atol=1e-15)


def test_the_turn_of_month_premium_is_on_its_four_days_and_stops_on_time():
    base, planted = (make_market(1, *YEARS, effect=effect) for effect in ("none", "turn_of_month"))
    extra = planted.series("mkt") - base.series("mkt")
    turn = (trading_day_of_month(base) <= 3) | (trading_day_from_month_end(base) == 1)
    np.testing.assert_allclose(extra[turn], TURN_PREMIUM, atol=1e-15)
    np.testing.assert_allclose(extra[~turn], 0.0, atol=1e-15)
    fading = make_market(1, *YEARS, effect="turn_of_month", effect_until=1975).series("mkt")
    late = fading.index.year > 1975
    assert fading[late].equals(base.series("mkt")[late])
    assert fading[~late].equals(planted.series("mkt")[~late])


def test_the_trend_is_a_drift_that_stays_up_or_down_for_about_a_year_and_stops_on_time():
    base, planted = (make_market(1, *YEARS, effect=effect) for effect in ("none", "trend"))
    drift = planted.series("mkt") - base.series("mkt")
    np.testing.assert_allclose(drift.abs(), TREND_DRIFT, atol=1e-15)
    switches = int((np.diff(np.sign(drift)) != 0).sum())
    assert 20 <= switches <= 65  # about one in 250 days, 40 expected
    fading = make_market(1, *YEARS, effect="trend", effect_until=1975).series("mkt")
    late = fading.index.year > 1975
    assert fading[late].equals(base.series("mkt")[late])


def test_unknown_effect_is_refused():
    with pytest.raises(ValueError, match="effect"):
        make_market(1, *YEARS, effect="halloween")


def test_predictors_have_gaps_and_do_not_move_the_market():
    plain = make_market(3, 1990, 1999)
    data = make_market(3, 1990, 1999, predictors=("dy",), missing_share=0.3)
    assert data.series("mkt").equals(plain.series("mkt"))
    assert data.series("dy").isna().mean() == pytest.approx(0.3, abs=0.03)
    assert data.series("dy").ffill().autocorr() > 0.9


def test_events_are_announced_ahead_and_fall_on_trading_days():
    data = make_market(3, 1990, 1999, events=("fomc",))
    meetings = data.events("fomc")
    assert len(meetings) == 80
    assert meetings["date"].isin(data.calendar).all()
    assert ((meetings["date"] - meetings["known_from"]) == EVENT_NOTICE).all()


def test_monthly_returns_are_compounded_from_the_daily_ones():
    daily = make_market(1, 1990, 1990, predictors=("dy",), events=("fomc",))
    monthly = make_market(1, 1990, 1990, frequency="monthly", predictors=("dy",), events=("fomc",))
    assert monthly.frequency == "monthly"
    assert yyyymm(monthly.calendar).tolist() == list(range(199001, 199013))
    january = daily.calendar.month == 1
    x, rf = daily.series("mkt")[january], daily.series("rf")[january]
    expected = np.prod(1 + x + rf) - np.prod(1 + rf)
    assert monthly.series("mkt").iloc[0] == pytest.approx(expected)
    assert monthly.series("rf").iloc[0] == pytest.approx(np.prod(1 + rf) - 1)
    assert monthly.series("dy").iloc[0] == daily.series("dy")[january].iloc[-1]
    assert monthly.events("fomc").equals(daily.events("fomc"))
    assert to_monthly(daily).series("mkt").equals(monthly.series("mkt"))


def test_more_return_series_have_their_own_noise_and_leave_the_market_alone():
    plain = make_market(1, *YEARS, predictors=("dy",))
    data = make_market(1, *YEARS, predictors=("dy",), returns=("bond", "fac"))
    assert data.series("mkt").equals(plain.series("mkt"))
    assert data.series("dy").equals(plain.series("dy"))
    for a, b in (("mkt", "bond"), ("bond", "fac")):
        assert abs(data.series(a).corr(data.series(b))) < 0.04
    assert data.series("bond").std() == pytest.approx(DAILY_SD, rel=0.03)


def test_each_return_series_can_have_its_own_premium():
    base = make_market(1, *YEARS, returns=("bond",))
    data = make_market(1, *YEARS, returns=("bond",), premium={"mkt": 0.0005, "bond": 0.0001})
    np.testing.assert_allclose(data.series("mkt") - base.series("mkt"), 0.0005, atol=1e-15)
    np.testing.assert_allclose(data.series("bond") - base.series("bond"), 0.0001, atol=1e-15)


def test_the_trend_of_each_return_series_turns_on_its_own_days():
    base, planted = (make_market(1, *YEARS, returns=("bond",), effect=effect) for effect in ("none", "trend"))
    up = pd.DataFrame({name: planted.series(name) > base.series(name) for name in ("mkt", "bond")})
    assert 0.2 < (up["mkt"] == up["bond"]).mean() < 0.8


def test_calm_and_wild_spells_have_the_same_planted_mean_and_stop_on_time():
    base = make_market(1, *YEARS, returns=("fac",)).series("fac")
    planted = make_market(1, *YEARS, returns=("fac",), effect="volatility", effect_until=1975).series("fac")
    late = base.index.year > 1975
    assert planted[late].equals(base[late])
    scale = ((planted - STEADY_PREMIUM) / base)[~late].round(6)
    assert set(scale) == {CALM, WILD}


def test_every_return_series_is_compounded_to_months():
    daily = make_market(1, 1990, 1990, returns=("bond",))
    monthly = make_market(1, 1990, 1990, frequency="monthly", returns=("bond",))
    january = daily.calendar.month == 1
    x, rf = daily.series("bond")[january], daily.series("rf")[january]
    assert monthly.series("bond").iloc[0] == pytest.approx(np.prod(1 + x + rf) - np.prod(1 + rf))
