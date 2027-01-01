"""Four stocks over 1971 to 1973 with accounts small enough to follow by hand. The dates are worked out in test_case_accounts.py."""

from dataclasses import replace
from pathlib import Path

import pandas as pd

from pot.data.accounts import case_accounts, prepare_accounts
from pot.data.view import PanelView
from pot.fundamentals.rules import load_fundamentals_rules
from pot.synth.world import make_world
from pot.trial.spec import AccountsSpec, load_spec

RULES = load_fundamentals_rules()
TOY = load_spec(Path("cases/toy_momentum/spec.yaml"))
FLAGS = {"consol": "C", "popsrc": "D", "datafmt": "STD", "indfmt": "INDL"}


def spec_with(timing=None, annual=(), quarterly=()):
    return replace(TOY, accounts=AccountsSpec(timing, tuple(annual), tuple(quarterly)))


def example_panel():
    """One made-up stock's 36 months, given to stocks 1, 2 and 3, and to stock 4 from September 1971."""
    world = make_world(seed=1, n_stocks=40, n_months=36, start=197101, gap_prob=0.0)
    months = world.groupby("permno")["yyyymm"].size()
    whole = world[world["permno"] == months.index[months == 36][0]]
    panel = pd.concat([whole.assign(permno=permno) for permno in (1, 2, 3, 4)], ignore_index=True)
    return panel[(panel["permno"] != 4) | (panel["yyyymm"] >= 197109)].reset_index(drop=True)


def _annual(gvkey, letter, years):
    """years: {fiscal year end: total assets}"""
    dates = pd.to_datetime(list(years))
    rows = {"gvkey": gvkey, "datadate": dates, "fyear": dates.year, "cusip": letter * 8 + "0", **FLAGS, "curcd": "USD"}
    return pd.DataFrame({**rows, "at": [float(value) for value in years.values()]})


def _quarterly(gvkey, quarters):
    """quarters: {quarter end: (day it was announced, income)}"""
    dates = pd.to_datetime(list(quarters))
    told, income = zip(*quarters.values(), strict=True)
    rows = {"gvkey": gvkey, "datadate": dates, "fyearq": dates.year, "fqtr": dates.quarter, "rdq": pd.to_datetime(list(told))}
    return pd.DataFrame({**rows, **FLAGS, "curcdq": "USD", "ibq": [float(value) for value in income]})


def _security(permno, first, *records):
    """records: (letter, first day, last day)"""
    letters, starts, ends = zip(*records, strict=True)
    dates = {"secinfostartdt": pd.to_datetime(list(starts)), "secinfoenddt": pd.to_datetime(list(ends))}
    life = {"securitybegdt": pd.Timestamp(first), "securityenddt": pd.Timestamp("1973-12-31")}
    return pd.DataFrame({"permno": permno, **dates, **life, "cusip": [letter * 8 for letter in letters]})


ANNUAL = pd.concat(
    [
        _annual("g_a", "A", {"1969-06-30": 100, "1970-06-30": 110, "1971-06-30": 121, "1972-06-30": 150}),
        _annual("g_b", "B", {"1969-12-31": 200, "1970-12-31": 220, "1971-12-31": 240}),
        _annual("g_c", "C", {"1971-12-31": 500, "1972-12-31": 600}),
        _annual("g_d", "D", {"1971-03-31": 50, "1972-03-31": 60, "1973-03-31": 66}),
    ],
    ignore_index=True,
)
QUARTERLY = _quarterly(
    "g_a", {"1971-03-31": ("1971-04-20", 10), "1971-06-30": ("1971-10-05", 11), "1971-09-30": ("1971-11-15", 12)}
)
HISTORY = pd.concat(
    [
        _security(1, "1969-01-15", ("A", "1969-01-15", "1973-12-31")),
        _security(2, "1969-01-15", ("B", "1969-01-15", "1972-03-09"), ("C", "1972-03-10", "1973-12-31")),
        _security(3, "1969-01-15", ("X", "1969-01-15", "1973-12-31")),
        _security(4, "1971-09-10", ("D", "1971-09-10", "1973-12-31")),
    ],
    ignore_index=True,
)
PANEL = example_panel()
SOURCE = prepare_accounts(ANNUAL, QUARTERLY, HISTORY, PANEL, RULES, tiers=(1,))


def example_view(spec):
    bare = PanelView(PANEL)
    return PanelView(PANEL, case_accounts(spec, SOURCE, bare.months, bare.wide("mthret").columns))
