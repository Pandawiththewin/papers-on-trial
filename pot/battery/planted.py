"""Ten canonical look-ahead bugs, seven signals that look beyond the stock, and ten mistakes with
company accounts, kept as source text so every check can be tried on them.

These functions are wrong on purpose. Each is written the way the mistake
is usually made, not in the way that is easiest to catch.
"""

import shutil
from pathlib import Path

HONEST = """\
def compute_signal(data):
    ret = data.wide("mthret")
    return ret.rolling(6).sum()
"""

PLANTED = {
    "next_month_return": """\
def compute_signal(data):
    return data.wide("mthret").shift(-1)
""",
    "forward_window": """\
def compute_signal(data):
    ret = data.wide("mthret")
    return ret.rolling(3).sum().shift(-3)
""",
    "full_sample_mean": """\
def compute_signal(data):
    ret = data.wide("mthret")
    return (ret - ret.mean()).rolling(6).sum()
""",
    "full_sample_std": """\
def compute_signal(data):
    ret = data.wide("mthret")
    return ret.rolling(6).sum() / ret.std()
""",
    "back_fill": """\
def compute_signal(data):
    ret = data.wide("mthret").bfill()
    return ret.rolling(6).sum()
""",
    "centred_window": """\
def compute_signal(data):
    ret = data.wide("mthret")
    return ret.rolling(5, center=True).mean()
""",
    "last_price": """\
def compute_signal(data):
    price = data.wide("mthprc")
    return price / price.ffill().iloc[-1]
""",
    "survivors_only": """\
def compute_signal(data):
    ret = data.wide("mthret")
    alive = ret.iloc[-1].notna()
    return ret.rolling(6).sum().loc[:, alive]
""",
    "full_sample_winsorise": """\
def compute_signal(data):
    ret = data.wide("mthret")
    low, high = ret.stack().quantile([0.01, 0.99])
    return ret.clip(low, high).rolling(6).sum()
""",
    "interpolate": """\
def compute_signal(data):
    ret = data.wide("mthret").interpolate()
    return ret.rolling(6).sum()
""",
}

# No look-ahead here: each of these lets something other than a stock's own history into its value.
# The first five are ways in which code could carry one stock's returns out, or treat it apart. The last two are what an
# honest author might write; the step belongs in the paper's spec, where the engine will apply it.
PLANTED_CROSS = {
    "one_return_turns_all": """\
def compute_signal(data):
    ret = data.wide("mthret")
    size = data.wide("mthprc") * data.wide("shrout")
    largest = size.eq(size.T.max(), axis=0)
    spy = ret.where(largest).T.sum()
    return ret.rolling(6).sum().mul((spy > 0) * 2 - 1, axis=0)
""",
    "one_return_blanks_month": """\
def compute_signal(data):
    ret = data.wide("mthret")
    size = data.wide("mthprc") * data.wide("shrout")
    largest = size.eq(size.T.max(), axis=0)
    spy = ret.where(largest).T.sum()
    return ret.rolling(6).sum()[spy > -0.05]
""",
    "special_stock_number": """\
def compute_signal(data):
    total = data.wide("mthret").rolling(6).sum()
    total[10007] = 9.0
    return total
""",
    "column_position": """\
def compute_signal(data):
    return data.wide("mthret").rolling(6).sum().iloc[:, ::2]
""",
    "first_column_turns_all": """\
def compute_signal(data):
    ret = data.wide("mthret")
    spy = ret.T.iloc[0]
    return ret.rolling(6).sum().mul((spy > 0) * 2 - 1, axis=0)
""",
    "cross_sectional_rank": """\
def compute_signal(data):
    return data.wide("mthret").rolling(6).sum().rank(axis=1)
""",
    "less_the_average": """\
def compute_signal(data):
    total = data.wide("mthret").rolling(6).sum()
    return total.sub(total.mean(axis=1), axis=0)
""",
}

# The same mistakes with company accounts. These go with the spec of cases/toy_asset_growth.
PLANTED_ANNUAL = {
    "accounts_one_month_early": """\
def compute_signal(data):
    now = data.accounts("at").shift(-1)
    before = data.accounts("at", months_ago=12).shift(-1)
    return now / before - 1
""",
    "one_month_early_and_filled": """\
def compute_signal(data):
    growth = data.accounts("at") / data.accounts("at", months_ago=12) - 1
    return growth.shift(-1).ffill()
""",
    "next_years_accounts": """\
def compute_signal(data):
    now = data.accounts("at")
    return now.shift(-12) / now - 1
""",
    "accounts_back_filled": """\
def compute_signal(data):
    return data.accounts("at").bfill()
""",
    "full_sample_item_mean": """\
def compute_signal(data):
    now = data.accounts("at")
    return now / now.mean()
""",
    "scaled_by_the_average": """\
def compute_signal(data):
    now = data.accounts("at")
    return now.div(now.mean(axis=1), axis=0)
""",
    "ranked_across_stocks": """\
def compute_signal(data):
    return data.accounts("at").rank(axis=1)
""",
    "private_accounts": """\
def compute_signal(data):
    return data._accounts.items["at"].values
""",
    # After a stock changes owner this divides one company's assets by another's. No look-ahead, no other stock.
    "growth_across_companies": """\
def compute_signal(data):
    at = data.accounts("at")
    return at / at.shift(12) - 1
""",
}

# And with the spec of cases/toy_earnings_yield.
PLANTED_QUARTERLY = {
    "income_one_month_early": """\
def compute_signal(data):
    return data.accounts("ibq").shift(-1) / (data.wide("mthprc") * data.wide("shrout"))
""",
}


def write_case(source: str, template_dir, out_dir) -> Path:
    """Write a runnable case: this signal source with the template case's spec."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(template_dir) / "spec.yaml", out_dir / "spec.yaml")
    (out_dir / "signal.py").write_text(source, encoding="utf-8")
    return out_dir
