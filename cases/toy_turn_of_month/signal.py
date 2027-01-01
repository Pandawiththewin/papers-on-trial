from pot.market.api import trading_day_from_month_end, trading_day_of_month


def compute_weights(data):
    first_three = trading_day_of_month(data, ahead=1) <= 3
    last = trading_day_from_month_end(data, ahead=1) == 1
    return (first_three | last).astype(float)
