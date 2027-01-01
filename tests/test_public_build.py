import numpy as np
import pandas as pd
import pytest

import public_files as made
from pot.market.data import yyyymm
from pot.market.spec import MarketSpec, SeriesNeed
from pot.public import events
from pot.public.build import PublicDataError, case_data, market_data, sources_of


def spec_of(calendar, series, event_names=(), traded=("mkt",), benchmark=(("mkt", 1.0),)):
    needs = tuple(SeriesNeed(*item) if isinstance(item, tuple) else SeriesNeed(item, 0) for item in series)
    return MarketSpec("x1990", "x", calendar, needs, tuple(event_names), "excess", 1970, 1980, 1985, 1, (), (), traded, benchmark)


@pytest.fixture(scope="module")
def folder(tmp_path_factory):
    return made.practice_folder(
        tmp_path_factory.mktemp("public"), "french_monthly", "french_daily", "french_momentum_monthly", "french_momentum_daily",
        "french_countries", "french_industries_38", "french_developed_daily", "goyal", "goyal_all", "fed_meetings", "bls_releases",
    )  # fmt: skip


MONTHS = made.months()
FACTORS = made.draws(2, len(MONTHS), 4, 4.2, 0.6) / 100
RF = 0.003


def test_exactly_what_the_spec_declares(folder):
    found = case_data(spec_of("monthly", ["mkt", "rf", ("gw_infl", 1)], ["fomc"]), folder, "2025-12-31")
    assert found.data.series_names == ("mkt", "rf", "gw_infl") and found.data.event_names == ("fomc",)
    assert {copy.source for copy in found.copies} == {"french_monthly", "goyal", "fed_meetings"}
    assert found.labels == ("Ken French's market factor",) and found.notices == ()


def test_the_market_and_the_bill_rate_are_the_files_own_numbers(folder):
    data = market_data(spec_of("monthly", ["mkt", "rf"]), folder)
    expected = FACTORS[: len(data.calendar)]
    assert data.calendar[0] == pd.Timestamp("1960-01-31") and data.calendar[-1] == pd.Timestamp("2025-12-31")
    np.testing.assert_allclose(data.series("mkt"), expected[:, 0])
    np.testing.assert_allclose(data.series("rf"), RF)


def test_momentum_portfolios_run_from_worst_to_best_less_the_bill_rate(folder):
    data = market_data(spec_of("monthly", ["mom1", "mom10"], traded=("mom1", "mom10"), benchmark=(("mom10", 1.0),)), folder)
    expected = made.draws(20, len(MONTHS), 10, 5.0, 0.9)[: len(data.calendar)] / 100 - RF
    np.testing.assert_allclose(data.series("mom1"), expected[:, 0])
    np.testing.assert_allclose(data.series("mom10"), expected[:, 9])


def test_squares_of_the_daily_spread_by_month(folder):
    data = market_data(spec_of("monthly", ["mkt", "wml_squares", "wml_days"]), folder)
    days = made.days()
    table = made.draws(30, len(days), 10, 1.2, 0.05) / 100
    inside = yyyymm(days) == 199003
    assert data.series("wml_squares")["1990-03-31"] == pytest.approx(((table[inside, 9] - table[inside, 0]) ** 2).sum())
    assert data.series("wml_days")["1990-03-31"] == inside.sum()
    assert np.isnan(data.series("wml_days").iloc[0])


def test_countries_industries_and_bonds_are_less_the_bill_rate(folder):
    names = ["country_Sweden", "ind38_I3", "bond"]
    data = market_data(spec_of("monthly", names, traded=tuple(names), benchmark=(("bond", 1.0),)), folder)
    assert data.calendar[0] == pd.Timestamp("1975-01-31")
    assert data.series("country_Sweden").iloc[0] == pytest.approx(made.draws(11, 624, 3, 5.0, 0.8)[0, 0] / 100 - RF)
    assert data.series("ind38_I3").iloc[0] == pytest.approx(made.draws(50, len(MONTHS), 38, 5.0, 0.9)[180, 3] / 100 - RF)
    assert data.series("bond").iloc[0] == pytest.approx(made.draws(7, 792, 16, 2.0, 0.3)[180, 11] / 100 - RF)


def test_a_monthly_input_of_a_daily_case_stands_on_the_last_trading_day(folder):
    data = market_data(spec_of("daily", ["mkt", ("gw_tbl", 1)]), folder)
    values = data.series("gw_tbl").dropna()
    last_days = pd.Series(data.calendar).groupby(yyyymm(data.calendar)).last()
    assert list(values.index) == list(last_days)
    assert values.iloc[3] == pytest.approx(made.draws(7, 792, 16, 2.0, 0.3)[3, 4] / 100)


def test_a_quarterly_input_stands_in_the_last_month_of_its_quarter(folder):
    values = market_data(spec_of("monthly", ["mkt", ("gw_ik", 3)]), folder).series("gw_ik").dropna()
    assert list(values.index[:2]) == [pd.Timestamp("1960-03-31"), pd.Timestamp("1960-06-30")]


def test_nothing_after_the_last_date_is_given(folder):
    data = market_data(spec_of("daily", ["mkt"], ["fomc", "fomc_unscheduled"]), folder, "2009-12-31")
    assert data.calendar[-1] <= pd.Timestamp("2009-12-31")
    assert data.events("fomc")["known_from"].max() <= pd.Timestamp("2009-12-31")
    assert data.events("fomc")["date"].max() == pd.Timestamp("2009-12-21")


def test_the_calendar_keeps_to_the_years_of_a_list_of_events(folder):
    data = market_data(spec_of("daily", ["mkt"], ["fomc", "jobs"]), folder)
    assert data.calendar[0].year == 2000
    assert market_data(spec_of("daily", ["mkt"], ["fomc"]), folder).calendar[0].year == 1978


def test_moon_phases_need_no_file(folder):
    spec = spec_of("daily", ["mkt_developed"], ["full_moon"], traded=("mkt_developed",), benchmark=(("mkt_developed", 1.0),))
    assert sources_of(spec) == ("french_developed_daily",)
    data = market_data(spec, folder)
    assert data.calendar[0].year == 1991
    assert set(data.events("full_moon")["date"]) <= set(events.moons(events.FULL)["date"])


def test_a_lag_shorter_than_advised_is_mentioned(folder):
    found = case_data(spec_of("monthly", ["mkt", "gw_e12"]), folder, "2025-12-31")
    assert found.notices == ("gw_e12 is used 0 periods after its date; 3 are advised",)


@pytest.mark.parametrize(
    "spec, words",
    [
        (spec_of("monthly", ["mkt", "nobody"]), "no public series"),
        (spec_of("monthly", ["mkt", "country_"]), "no public series"),
        (spec_of("monthly", ["mkt"], ["nothing"]), "no public list"),
        (spec_of("monthly", ["mkt", "rf"], traded=("rf",)), "cannot be traded"),
        (spec_of("monthly", ["mkt", "mkt_developed"]), "only on a daily"),
        (spec_of("daily", ["mkt", "bond"], traded=("bond",)), "does not exist on a daily"),
        (spec_of("daily", ["mkt", "mkt_developed"], traded=("mkt_developed",)), None),
    ],
)
def test_what_the_files_do_not_give(folder, spec, words):
    if words is None:
        assert market_data(spec, folder).calendar[0].year == 1991  # the same made-up dates in both files
        return
    with pytest.raises(PublicDataError, match=words):
        market_data(spec, folder)


def test_returns_on_different_dates_are_refused(tmp_path):
    made.practice_folder(tmp_path, "french_daily")
    days = made.days(1991)
    made.keep(tmp_path, "french_developed_daily", "Developed_3_Factors_Daily_CSV.zip", "a", made.factor_file("daily", days.delete(100)), practice=True)
    with pytest.raises(PublicDataError, match="same dates"):
        market_data(spec_of("daily", ["mkt", "mkt_developed"], traded=("mkt_developed",)), tmp_path)
