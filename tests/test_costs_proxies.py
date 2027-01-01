import numpy as np
import pandas as pd
import pytest

from pot.costs.proxies import (
    adjust_nasdaq_volume, apply_exclusions, proxy_spread, volume_volatility_spread, winsorise,
)
from pot.costs.rules import load_cost_rules

RULES = load_cost_rules()
NAN = np.nan


def table(rows, months, stocks=None):
    return pd.DataFrame(rows, index=months, columns=stocks or list(range(1, len(rows[0]) + 1)))


def one(value, month=200001):
    return table([[value]], [month])


def level(*months, value=1.0):
    return pd.Series(value, index=list(months))


def vov(month=200001, vol=0.03, volume=2_100_000.0, price=10.0, exchange="N", prices=None):
    prices = level(200001, month) if prices is None else prices
    prices = prices[~prices.index.duplicated()]
    out = volume_volatility_spread(
        one(vol, month), one(volume, month), one(price, month), one(exchange, month), prices, RULES
    )
    return out.iloc[0, 0]


def test_unit_check():
    # 2.1 million shares at $10 over 21 days is $1 million a day. 8 * 0.03^(2/3) / 100 = 0.0077.
    assert vov() == pytest.approx(0.0077, abs=5e-5)
    assert vov() == pytest.approx(8 * 0.0965489 / 100, rel=1e-6)


def test_constants_by_hand():
    # Volatility 0.001 has a two-thirds power of 0.01; $8 million a day has a cube root of 200.
    assert vov(vol=0.001, volume=16_800_000.0) == pytest.approx(8 * 0.01 / 200)


def test_dollar_volume_is_put_in_the_base_months_dollars():
    # Prices were an eighth of the base month's, so $1 million then is $8 million: half the spread.
    prices = pd.Series({197001: 20.0, 200001: 160.0})
    assert vov(197001, prices=prices) == pytest.approx(vov() / 2)


def test_a_negative_price_marks_a_quote_average_and_counts_as_its_size():
    assert vov(price=-10.0) == pytest.approx(vov())


@pytest.mark.parametrize("change", [{"volume": 0.0}, {"vol": 0.0}, {"vol": NAN}, {"volume": NAN}, {"price": NAN}])
def test_no_estimate_without_volume_volatility_or_price(change):
    assert np.isnan(vov(**change))


def test_nasdaq_volume_divisors():
    months = [198301, 200101, 200102, 200112, 200201, 200312, 200401]
    volume = table([[360.0, 360.0]] * 7, months)
    exchange = table([["Q", "N"]] * 7, months)
    out = adjust_nasdaq_volume(volume, exchange, RULES)
    assert list(out[1]) == pytest.approx([180, 180, 200, 200, 225, 225, 360])
    assert list(out[2]) == [360.0] * 7


def test_the_divisor_reaches_the_estimate():
    # Half the volume: the cube root of 2 times the spread.
    assert vov(exchange="Q") == pytest.approx(vov() * 2 ** (1 / 3))


def test_a_missing_price_level_is_counted():
    with pytest.raises(ValueError, match="price_level is missing or not positive in 1 of 1 months"):
        vov(197001, prices=level(200001))
    with pytest.raises(ValueError, match="base month"):
        vov(197001, prices=level(197001))


def test_exclusions_by_exchange_and_month():
    months = [196112, 196201, 198212, 198301, 199212, 199301]
    values = table([[0.01] * 4] * 6, months)
    exchange = table([["N", "A", "Q", None]] * 6, months)
    kept = {m: apply_exclusions(values, m, exchange, RULES).notna() for m in ("hl", "vov")}
    for measure in kept:
        assert kept[measure][1].all()
        assert list(kept[measure][2]) == [False, True, True, True, True, True]
        assert not kept[measure][4].any()  # unknown exchange: the exclusions cannot be checked
    assert list(kept["vov"][3]) == [False, False, False, True, True, True]
    assert list(kept["hl"][3]) == [False, False, False, False, False, True]


def test_winsorise_caps_the_top_only():
    values = table([[float(k) for k in range(1001)]], [200001])
    out = winsorise(values, 0.999)
    assert out.iloc[0, 1000] == pytest.approx(999.0)
    assert list(out.iloc[0, :1000]) == list(values.iloc[0, :1000])


def test_winsorise_pools_months_and_skips_gaps():
    out = winsorise(table([[1.0, 2.0], [NAN, 3.0]], [200001, 200002]), 0.5)
    assert out.iloc[0].tolist() == [1.0, 2.0]
    assert np.isnan(out.iloc[1, 0]) and out.iloc[1, 1] == 2.0


def proxy(months=(200001,), exchange="N", **changes):
    """Stocks with a VoV of 8 * 0.01 / 100 = 0.0008 and a high-low estimate of 0.0032."""
    def fill(value):
        return table([[value] * 3 for _ in months], list(months))

    tables = {
        "hl": fill(0.0032), "realized_vol": fill(0.001), "volume": fill(2_100_000.0), "price": fill(10.0),
        "exchange": fill(exchange),
    }
    tables.update(changes)
    return proxy_spread(**tables, price_level=level(*sorted({200001, *months})), rules=RULES)


def test_mean_of_the_available_members():
    hl = table([[0.0032, NAN, NAN]], [200001])
    volume = table([[2_100_000.0, 2_100_000.0, 0.0]], [200001])
    full, members = proxy(hl=hl, volume=volume)
    assert full.iloc[0, 0] == pytest.approx(0.0020)
    assert full.iloc[0, 1] == pytest.approx(0.0008)
    assert np.isnan(full.iloc[0, 2])
    assert list(members.iloc[0]) == [2, 1, 0]


def test_a_high_low_estimate_of_zero_counts():
    full, _ = proxy(hl=table([[0.0, 0.0, 0.0]], [200001]))
    assert full.iloc[0, 0] == pytest.approx(0.0004)


def test_nasdaq_has_no_member_before_1983_and_one_before_1993():
    _, members = proxy((198212, 198301, 199301), exchange="Q")
    assert list(members[1]) == [0, 1, 2]


def test_estimates_above_the_limit_are_set_to_it():
    full, _ = proxy(hl=table([[0.0032, 0.0032, 1.4]], [200001]), volume=table([[2.1e6, 2.1e6, 0.0]], [200001]))
    assert full.iloc[0, 2] == 0.5


def test_no_estimate_from_the_quote_era_on():
    full, members = proxy((200104, 200105, 200106))
    assert list(members[1]) == [2, 0, 0]
    assert full.loc[200104].notna().all() and full.loc[200105:].isna().all(axis=None)


@pytest.mark.parametrize("member", ["hl", "vov"])
def test_each_cap_is_pooled_over_the_months_before_the_quote_era(member):
    months = [200104, 200105]
    hl, volume = [0.0032, 0.0040, 0.0050], [2_100_000.0, 1_000_000.0, 500_000.0]
    later = ([0.4] * 3, volume) if member == "hl" else (hl, [1.0] * 3)
    full, _ = proxy(months, hl=table([hl, later[0]], months), volume=table([volume, later[1]], months))
    alone, _ = proxy(months[:1], hl=table([hl], months[:1]), volume=table([volume], months[:1]))
    pd.testing.assert_frame_equal(full.loc[[200104]], alone, check_exact=True)


def test_percent_and_negative_inputs_are_refused():
    with pytest.raises(ValueError, match="hl looks like percent"):
        proxy(hl=table([[1.2, 0.9, 2.0]], [200001]))
    with pytest.raises(ValueError, match="realized_vol looks like percent"):
        proxy(realized_vol=table([[3.0, 2.0, 1.0]], [200001]))
    with pytest.raises(ValueError, match="hl has 1 negative"):
        proxy(hl=table([[-0.01, 0.01, 0.01]], [200001]))


def test_tables_must_line_up():
    with pytest.raises(ValueError, match="volume and hl have different stock columns"):
        proxy(volume=table([[1.0, 1.0]], [200001]))
