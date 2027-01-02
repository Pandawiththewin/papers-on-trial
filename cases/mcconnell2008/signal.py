"""McConnell (2008): hold the market over the turn of the month, Treasury bills otherwise."""

from pot.market.api import trading_day_from_month_end, trading_day_of_month


def compute_weights(data):
    # R4, R6: a weight on a row earns the next row's return, so ask about the next trading day (ahead=1).
    # Trading days are the dates of the data, Saturdays included; no return is read.
    # R2, R3: Days +1, +2, +3 and Day -1, the same at every change of month.
    first_three = trading_day_of_month(data, ahead=1) <= 3
    last = trading_day_from_month_end(data, ahead=1) == 1
    # R1, R4, R5: the market (the one series, mkt) at weight 1 on those rows, bills (0) on every other row.
    return (first_three | last).astype(float)
