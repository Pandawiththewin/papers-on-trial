import pandas as pd

MONTHS = 10


def compute_weights(data):
    stocks = data.series("mkt").rolling(MONTHS).sum()
    bonds = data.series("bond").rolling(MONTHS).sum()
    in_stocks = (stocks > bonds).astype(float).where(stocks.notna() & bonds.notna())
    return pd.DataFrame({"mkt": in_stocks, "bond": 1.0 - in_stocks})
