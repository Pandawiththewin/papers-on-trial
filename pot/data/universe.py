"""Named stock universes. Papers pick one by name; none writes flags inline."""

from collections.abc import Collection

import pandas as pd

EXCHANGES = ("N", "A", "Q")  # NYSE, AMEX, NASDAQ
FINANCIAL_CODES = (6000, 6999)  # first and last industry code (SIC) of financial companies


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
        & panel["primaryexch"].isin(EXCHANGES)
        & (panel["conditionaltype"] == "RW")
        & (panel["tradingstatusflg"] == "A")
    )


BASES = {"ff_common": universe_ff}


def in_universe(
    panel: pd.DataFrame,
    base: str,
    exchanges: Collection[str] = EXCHANGES,
    exclude_financials: bool = False,
    min_price: float | None = None,
) -> pd.Series:
    """True for each row of the panel that belongs to a case's universe in its own month.

    Like universe_ff, for the formation month only. CRSP marks a price that is
    the middle of bid and ask with a minus sign, so min_price looks at the
    absolute value. A row without a price fails min_price.
    """
    if base not in BASES:
        raise ValueError("unknown universe")
    keep = BASES[base](panel) & panel["primaryexch"].isin(exchanges)
    if exclude_financials:
        keep &= ~panel["siccd"].between(*FINANCIAL_CODES)
    if min_price is not None:
        keep &= panel["mthprc"].abs() >= min_price
    return keep
