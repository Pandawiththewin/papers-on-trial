MONTHS = 10


def compute_weights(data):
    level = (1.0 + data.series("mkt") + data.series("rf")).cumprod()
    average = level.rolling(MONTHS).mean()
    return (level > average).astype(float).where(average.notna())
