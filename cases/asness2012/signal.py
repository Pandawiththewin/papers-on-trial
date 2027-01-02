"""Risk parity without leverage: stocks and government bonds, each weighted by one over its volatility."""

import pandas as pd

MONTHS = 36


def compute_weights(data):
    # R1, R2, R3: the two series over all their months, as they are. They are already over the bill rate.
    returns = pd.DataFrame({"mkt": data.series("mkt"), "bond": data.series("bond")})
    # R5: sample standard deviation (n-1) of months t-36 to t-1. Empty unless all 36 returns are there.
    volatility = returns.rolling(MONTHS, min_periods=MONTHS).std(ddof=1).shift(1)
    highest = returns.rolling(MONTHS, min_periods=MONTHS).max().shift(1)
    lowest = returns.rolling(MONTHS, min_periods=MONTHS).min().shift(1)
    # R6: one over the volatility, each asset on its own.
    raw = 1.0 / volatility.where(highest > lowest)  # R5: 36 equal returns are a volatility of zero, so no portfolio
    # R7, R5: scaled to add up to 1. The plain sum is empty if either asset is, so there is no portfolio then.
    # R4, R8: the row of month t, formed anew each month. The engine holds it in month t+1.
    return raw.div(raw["mkt"] + raw["bond"], axis=0)
