"""A made-up world in which company accounts predict returns.

It starts from a finished world and finished accounts that have nothing to do
with each other, and only then changes the returns. What is planted:

- At the end of every month t, each stock has two numbers. Its asset growth is
  the total assets usable in month t over those usable twelve months before,
  less one, under the June rule. Its earnings yield is the newest announced
  quarterly income over the stock's market value at the end of month t.
- Each number is turned into the stock's rank among all stocks that have it,
  scaled to an average of zero and a standard deviation of one. A stock
  without the number gets zero.
- The return of month t+1 gets a premium: premium_sd / sqrt(2) times the
  scaled yield, less premium_sd / sqrt(2) times the scaled growth. The two
  numbers are nearly unrelated, so the premium differs between stocks by a
  standard deviation of about premium_sd.
- Returns after the month premium_until, if given, get none.

So the accounts are never made from returns, and a return depends only on what
was known a month before. Prices then follow the new returns, as they do in
make_world, and every dividend stays the same share of the price before it.
A month without a row gets no premium. Nothing else in the panel changes.
"""

import numpy as np
import pandas as pd

from pot.data.accounts import AccountsSource, CaseAccounts
from pot.data.view import PanelView
from pot.fundamentals.timing import by_announcement, june_rule

LOWEST_RETURN = -0.95  # as in make_world
EFFECT = "low asset growth and a high earnings yield"
HELP = (
    f"Stock cases that declare accounts run on a made-up world in which {EFFECT} are followed by high returns; "
    "--premium-sd sets the size of that effect as well."
)


def _scaled_ranks(values: np.ndarray) -> np.ndarray:
    """The ranks of one month's values with average 0 and standard deviation 1; 0 where there is no value."""
    ranks = pd.Series(values).rank()
    spread = ranks.std(ddof=0)
    return ((ranks - ranks.mean()) / spread).fillna(0.0).to_numpy() if spread > 0 else np.zeros(len(values))


def plant_accounts_effect(
    panel: pd.DataFrame, source: AccountsSource, premium_sd: float, premium_until: int | None = None
) -> pd.DataFrame:
    """The panel with the effect described above. source: accounts prepared for this panel.

    premium_until is the last month (yyyymm) whose return still has a premium.
    """
    if premium_sd == 0:
        return panel.copy()
    items = {
        "at": june_rule(source.annual, source.link, "at"),
        "ibq": by_announcement(source.quarterly, source.link, "ibq", source.rules),
    }
    accounts = CaseAccounts(items, source.link.wide())
    growth = (accounts.value("at") / accounts.value("at", months_ago=12) - 1).to_numpy()
    income = accounts.value("ibq").to_numpy()

    view = PanelView(panel, accounts)
    old_ret, old_price = view.wide("mthret").to_numpy(), view.wide("mthprc").to_numpy()
    shares = view.wide("shrout").to_numpy()
    ret = old_ret.copy()
    drift = np.ones(ret.shape)  # the new price over the old one
    for month in range(1, len(view.months)):
        before = month - 1
        if premium_until is None or view.months[month] <= premium_until:
            market_value = old_price[before] * drift[before] * shares[before] / 1000.0  # millions, as the income is
            scores = _scaled_ranks(income[before] / market_value) - _scaled_ranks(growth[before])
            ret[month] = np.maximum(old_ret[month] + premium_sd / np.sqrt(2.0) * scores, LOWEST_RETURN)
        change = (1.0 + ret[month]) / (1.0 + old_ret[month])
        drift[month] = drift[before] * np.where(np.isnan(change), 1.0, change)

    places = pd.Index(view.months).get_indexer(panel["yyyymm"]), accounts.companies.columns.get_indexer(panel["permno"])
    new_ret = ret[places]
    return panel.assign(
        mthret=new_ret,
        mthretx=new_ret - (panel["mthret"] - panel["mthretx"]),
        mthprc=panel["mthprc"] * drift[places],
    )
