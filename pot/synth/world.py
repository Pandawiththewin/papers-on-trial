"""Seeded synthetic stock panels that use CRSP's column names."""

import numpy as np
import pandas as pd

from pot.data.months import add_months, month_range

EXCHANGES = np.array(["N", "A", "Q"])


def make_world(
    seed: int,
    n_stocks: int = 300,
    n_months: int = 240,
    start: int = 196301,
    premium_sd: float = 0.0,
    idio_sd: float = 0.10,
    gap_prob: float = 0.01,
    premium_until: int | None = None,
) -> pd.DataFrame:
    """Return a monthly panel. n_months must be at least 24.

    premium_sd is the cross-sectional standard deviation of each stock's
    constant expected monthly return. Zero gives a world with no effect.
    premium_until, if given, is the last month (yyyymm) in which that
    difference exists; afterwards every stock has the same expected return.
    """
    rng = np.random.default_rng(seed)
    months = np.array(month_range(start, add_months(start, n_months - 1)))
    market = rng.normal(0.005, 0.04, n_months)
    frames = []
    for i in range(n_stocks):
        first = int(rng.integers(0, n_months // 4))
        last = n_months - 1
        if rng.random() < 0.15:
            last = int(rng.integers(first + 12, n_months))
        alpha = float(rng.normal(0.0, 1.0)) * premium_sd
        length = last - first + 1
        ret = alpha + market[first : last + 1] + rng.normal(0.0, idio_sd, length)
        if premium_until is not None:
            ret = ret - alpha * (months[first : last + 1] > premium_until)
        ret = np.clip(ret, -0.95, None)
        price = float(rng.uniform(5.0, 80.0)) * np.cumprod(1.0 + ret)
        keep = rng.random(length) >= gap_prob
        keep[0] = True
        keep[-1] = True
        common = rng.random() >= 0.05
        frame = pd.DataFrame(
            {
                "permno": 10001 + i,
                "yyyymm": months[first : last + 1],
                "mthret": ret,
                "mthprc": price,
                "shrout": float(rng.uniform(1_000.0, 200_000.0)),
                "primaryexch": str(rng.choice(EXCHANGES, p=[0.5, 0.1, 0.4])),
                "sharetype": "NS" if common else "AD",
                "securitytype": "EQTY",
                "securitysubtype": "COM",
                "usincflg": "Y",
                "issuertype": "CORP",
                "conditionaltype": "RW",
                "tradingstatusflg": "A",
            }
        )
        frames.append(frame[keep])
    panel = pd.concat(frames, ignore_index=True)
    panel["permno"] = panel["permno"].astype("int64")
    panel["yyyymm"] = panel["yyyymm"].astype("int64")
    return panel
