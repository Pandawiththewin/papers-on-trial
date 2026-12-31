"""Seeded made-up daily closing quotes that use CRSP's daily column names."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

DAILY_COLUMNS = ["permno", "dlycaldt", "dlydelflg", "dlyprc", "dlyprcflg", "dlybid", "dlyask"]
THIN_DAYS = 11  # usable days left in a thin month
NO_TRADE_SHARE = 0.02  # days priced at the middle of the quotes


@dataclass(frozen=True)
class DailyQuotes:
    daily: pd.DataFrame  # one row per stock and trading day, DAILY_COLUMNS
    true_spread: pd.Series  # the planted FULL spread as a decimal, by permno
    thin_months: pd.DataFrame  # permno, yyyymm of the months left with too few usable days


def _business_days(months: np.ndarray) -> pd.DataFrame:
    """Every weekday (20 to 23) of each month."""
    frames = []
    for month in months:
        first = pd.Timestamp(year=int(month) // 100, month=int(month) % 100, day=1)
        dates = pd.bdate_range(first, first + pd.offsets.MonthEnd(0))
        frames.append(pd.DataFrame({"yyyymm": month, "dlycaldt": dates, "day": np.arange(len(dates))}))
    return pd.concat(frames, ignore_index=True)


def _delisting_rows(panel: pd.DataFrame) -> pd.DataFrame:
    """A flagged row on the first weekday after the last month of each stock that leaves early."""
    last = panel.sort_values("yyyymm").groupby("permno").tail(1)
    gone = last[last["yyyymm"] < panel["yyyymm"].max()]
    month_end = pd.to_datetime(gone["yyyymm"].astype(str), format="%Y%m") + pd.offsets.MonthEnd(0)
    price = gone["mthprc"].to_numpy(dtype=float)
    return pd.DataFrame(
        {
            "permno": gone["permno"].to_numpy(),
            "dlycaldt": (month_end + pd.offsets.BDay(1)).to_numpy(),
            "dlydelflg": "Y",
            "dlyprc": price,
            "dlyprcflg": "BA",
            "dlybid": price * 0.8,
            "dlyask": price * 1.2,
        }
    )


def make_daily_quotes(
    panel: pd.DataFrame,
    seed: int,
    true_spread: pd.Series | None = None,
    locked_share: float = 0.0,
    crossed_share: float = 0.0,
    zero_bid_share: float = 0.0,
    wide_share: float = 0.0,
    delisting_rows: bool = False,
    thin_share: float = 0.0,
) -> DailyQuotes:
    """Daily quotes for every stock-month of a monthly panel from make_world.

    Each stock has one constant FULL spread (a decimal), drawn between 0.1%
    and 10% unless true_spread gives it by permno. The day shares plant
    quotes that a cleaning step must drop: bid equal to ask, bid above ask,
    a bid of zero, and a spread above one half. thin_share is the share of
    stock-months left with 11 days that have a bid. delisting_rows adds one
    flagged row, with quotes 40% apart, for each stock that leaves early.
    """
    rng = np.random.default_rng(seed)
    permnos = np.sort(panel["permno"].unique())
    if true_spread is None:
        true_spread = pd.Series(np.exp(rng.uniform(np.log(0.001), np.log(0.10), len(permnos))), index=permnos)
    base = panel[["permno", "yyyymm", "mthprc"]].reset_index(drop=True)
    thin = np.zeros(len(base), dtype=bool)
    thin[rng.permutation(len(base))[: round(thin_share * len(base))]] = True
    rows = base.assign(thin=thin).merge(_business_days(np.sort(base["yyyymm"].unique())), on="yyyymm")
    rows = rows.sort_values(["permno", "dlycaldt"], ignore_index=True)

    n = len(rows)
    middle = rows["mthprc"].to_numpy(dtype=float) * np.exp(rng.normal(0.0, 0.02, n))
    half = middle * rows["permno"].map(true_spread).to_numpy(dtype=float) / 2.0
    bid, ask = middle - half, middle + half
    traded = rng.random(n) >= NO_TRADE_SHARE
    price = np.where(traded, np.where(rng.random(n) < 0.5, bid, ask), middle)

    # One draw decides which awkward case a day gets, so no day gets two.
    draw = rng.random(n)
    edges = np.cumsum([locked_share, crossed_share, zero_bid_share, wide_share])
    locked = draw < edges[0]
    crossed = (draw >= edges[0]) & (draw < edges[1])
    no_bid = (draw >= edges[1]) & (draw < edges[2])
    wide = (draw >= edges[2]) & (draw < edges[3])
    bid, ask = np.where(crossed, ask, bid), np.where(crossed, bid, ask)
    bid, ask = np.where(wide, middle * 0.7, bid), np.where(wide, middle * 1.3, ask)
    bid, ask = np.where(locked, middle, bid), np.where(locked, middle, ask)
    no_bid |= rows["thin"].to_numpy() & (rows["day"].to_numpy() >= THIN_DAYS)
    bid = np.where(no_bid, 0.0, bid)

    daily = pd.DataFrame(
        {
            "permno": rows["permno"],
            "dlycaldt": rows["dlycaldt"],
            "dlydelflg": "N",
            "dlyprc": price,
            "dlyprcflg": np.where(traded, "TR", "BA"),
            "dlybid": bid,
            "dlyask": ask,
        }
    )
    if delisting_rows:
        daily = pd.concat([daily, _delisting_rows(panel)], ignore_index=True)
        daily = daily.sort_values(["permno", "dlycaldt"], ignore_index=True)
    return DailyQuotes(daily[DAILY_COLUMNS], true_spread, base.loc[thin, ["permno", "yyyymm"]].reset_index(drop=True))
