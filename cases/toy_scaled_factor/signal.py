from pot.market.api import hold_from_month_end

DAYS = 22
TARGET_VARIANCE = 0.0001


def compute_weights(data):
    variance = data.series("fac").rolling(DAYS).var()
    return hold_from_month_end(data, TARGET_VARIANCE / variance)
