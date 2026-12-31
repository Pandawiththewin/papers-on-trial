"""Named stock universes. Papers pick one by name; none writes flags inline."""

import pandas as pd


def universe_ff(panel: pd.DataFrame) -> pd.Series:
    """Ordinary common shares of US companies on NYSE, AMEX or NASDAQ.

    The CRSP (CIZ format) equivalent of legacy share codes 10 and 11 on
    exchange codes 1, 2 and 3. Apply it to the formation month only, never
    to the month whose return is being earned.
    """
    return (
        (panel["sharetype"] == "NS")
        & (panel["securitytype"] == "EQTY")
        & (panel["securitysubtype"] == "COM")
        & (panel["usincflg"] == "Y")
        & panel["issuertype"].isin(["ACOR", "CORP"])
        & panel["primaryexch"].isin(["N", "A", "Q"])
        & (panel["conditionaltype"] == "RW")
        & (panel["tradingstatusflg"] == "A")
    )
