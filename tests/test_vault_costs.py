"""What a sealed release tells about trading costs."""

import copy
import dataclasses

import numpy as np
import pandas as pd
import pytest
from vault_engine import engine_tables, even_costs
from vault_reports import sealed_report

from pot.costs.rules import load_cost_rules
from pot.costs.turnover import net_returns
from pot.stats.params import load_params
from pot.stats.windows import IN_SAMPLE, POST_PUB
from pot.trial.judge import strategy_stats, window_stats
from pot.trial.spec import load_spec
from pot.vault.costs import Charged, CostConcentrated, spread_over_stocks
from pot.vault.fetch import monthly_returns
from pot.vault.release import GateError, RunIdentity, build_release, recheck
from pot.vault.report import ReportError, from_bytes, to_bytes, validate
from pot.vault.rules import load_rules

PARAMS, RULES, COST_RULES = load_params(), load_rules(), load_cost_rules()
IDENTITY = RunIdentity("toy_momentum", "r-20270203-210", "a" * 40, "b" * 64, "sealed")
TOY = load_spec("cases/toy_momentum/spec.yaml")

# --- One example by hand: six stocks a side, three calendar years, two windows ---------------------------------
# Own years 2001 and 2002, published in 2003. Long stocks are 1 to 6, short stocks 1001 to 1006.
SPEC = dataclasses.replace(TOY, sample_start_year=2001, sample_end_year=2002, publication_year=2003)
SMALL = dataclasses.replace(RULES, min_stocks=4, min_effective=3, min_months_for_statistics=3)
MONTHS = [200110, 200111, 200112, *range(200201, 200213), 200301, 200302]
START, A, B = [0.5, 0.5], [0.2, 0.2, 0.2, 0.2, 0.1, 0.1], [0.1, 0.1, 0.2, 0.2, 0.2, 0.2]


def by_hand(dear):
    """October 2001 holds two stocks a side and is not released. A until November, B in December, A in 2002, B in 2003.

    No price moves, so a stock trades only when its weight changes. Every half-spread is 0.01,
    except that stock 1 costs `dear` at the end of December 2001.
    """
    held = dict.fromkeys(MONTHS, A) | {200110: START, 200112: B, 200301: B, 200302: B}
    returns = {month: 0.01 if month % 2 else 0.02 for month in MONTHS}
    monthly, holdings = engine_tables({month: (weights, weights) for month, weights in held.items()}, returns)
    stocks = sorted(holdings["permno"].unique())
    half = pd.DataFrame(0.01, index=MONTHS, columns=stocks)
    half.loc[200112, 1] = dear
    source = pd.DataFrame("estimated", index=MONTHS, columns=stocks)
    source.loc[200112:] = "quotes"
    source.loc[200112, 1] = "filled"
    source.loc[200212, 1006] = "table"
    result = net_returns(monthly, holdings, half * 0.0, half, COST_RULES)
    return monthly, holdings, Charged(result, source)


@pytest.fixture
def small_sides(monkeypatch):
    """The report has no band for fewer than twenty stocks a side. The example is about the costs."""
    monkeypatch.setattr("pot.vault.release._stock_band", lambda *_: "20-49")


def release_by_hand(dear, rules=SMALL):
    monthly, holdings, charged = by_hand(dear)
    return build_release(SPEC, monthly, holdings, IDENTITY, rules, PARAMS, 200302, charged)


# Charged to November 2001 (from START to A), each side: stocks 1 and 2 sell 0.3, 3 and 4 buy 0.2, 5 and 6 buy 0.1.
#   Traded 1.2 a side, 2.4 in all. Cost 0.024: 0.003 for stocks 1, 2; 0.002 for 3, 4; 0.001 for 5, 6; the same short.
# Charged to December 2001 (A to B), each side: 1, 2 sell 0.1 and 5, 6 buy 0.1. Traded 0.4 a side. Cost 8 * 0.001 = 0.008.
# Charged to January 2002 (B to A): the same eight trades. Cost 7 * 0.001 + 0.1 * dear.
# Charged to January 2003 (A to B): the same eight trades. Cost 0.008.
# Year 2001: 0.032, and its largest share is (0.003 + 0.001) / 0.032 = 0.125.


@pytest.mark.usefixtures("small_sides")
def test_by_hand_one_total_per_year():
    """dear = 0.01: 2002 costs 0.008, an eighth for each of eight stocks. Every year is spread out."""
    costs = release_by_hand(0.01).report["costs"]
    assert costs["blocks"] == [
        {"first_month": 200111, "months": 2, "cost": 0.032},
        {"first_month": 200201, "months": 12, "cost": 0.008},
        {"first_month": 200301, "months": 2, "cost": 0.008},
    ]


@pytest.mark.usefixtures("small_sides")
def test_by_hand_a_year_that_hangs_on_one_stock():
    """dear = 0.07: 2002 costs 0.007 + 0.007 = 0.014, half of it stock 1, which is above 0.40.

    So the own years leave one total: 0.032 + 0.014 = 0.046. Stock 1 has (0.004 + 0.007) / 0.046 = 0.239 of it.
    Turnover, own years, 14 released months: (1.2 + 0.4 + 0.4) / 2 = 1.0 a side, 1 / 14 = 0.0714 a month.
    Spread paid: 0.046 / (1.0 + 1.0) = 0.023. The gap has two months, too few for averages.
    Traded in all: 2.4 + 3 * 0.8 = 4.8. Estimated 2.4 + 0.8 = 3.2, a share of 0.67. Filled 0.1 and table 0.1: 0.02 each.
    Quotes 0.7 + 0.7 = 1.4: 0.29.
    """
    report = release_by_hand(0.07).report
    assert report["costs"] == {
        "blocks": [{"first_month": 200111, "months": 14, "cost": 0.046}, {"first_month": 200301, "months": 2, "cost": 0.008}],
        "windows": {"own": {"turnover_long": 0.0714, "turnover_short": 0.0714, "spread_paid": 0.023}, "gap": None, "post": None},
        "sources": {"quotes": 0.29, "estimated": 0.67, "filled": 0.02, "table": 0.02},
    }
    recheck(from_bytes(to_bytes(report)), SPEC, SMALL, PARAMS)
    # Outside: an own month costs 0.046 / 14 = 0.003286, a month of the gap 0.008 / 2 = 0.004.
    table = monthly_returns(report).set_index("yyyymm")["ret_ls"]
    assert list(table.index) == MONTHS[1:]
    assert table[200111] == pytest.approx(0.01 - 0.046 / 14, abs=1e-15)
    assert table[200212] == pytest.approx(0.02 - 0.046 / 14, abs=1e-15)
    assert list(table.loc[200301:]) == pytest.approx([0.01 - 0.004, 0.02 - 0.004], abs=1e-15)


@pytest.mark.usefixtures("small_sides")
def test_by_hand_a_window_that_hangs_on_one_stock():
    """dear = 0.20: 2002 costs 0.027, and the own years 0.059, of which stock 1 has 0.024: a share of 0.407. Nothing leaves."""
    with pytest.raises(CostConcentrated):
        release_by_hand(0.20)
    # 0.19 is just fine: 0.023 / 0.058 = 0.397.
    assert release_by_hand(0.19).report["costs"]["blocks"][0]["cost"] == 0.058


@pytest.mark.usefixtures("small_sides")
def test_by_hand_what_the_ledger_keeps():
    """The released months only, both sides together, with the months of each total."""
    costs = release_by_hand(0.07).costs
    assert costs.blocks == (tuple(MONTHS[1:15]), (200301, 200302))
    assert set(costs.cells["yyyymm"]) == {200111, 200112, 200201, 200301}
    stock = costs.cells[costs.cells["permno"] == 1].set_index("yyyymm")
    assert list(stock["amount"]) == pytest.approx([0.3, 0.1, 0.1, 0.1])
    assert list(stock["cost"]) == pytest.approx([0.003, 0.001, 0.007, 0.001])
    assert costs.precision == 1e-4


# --- The rules one by one --------------------------------------------------------------------------------------


@pytest.mark.parametrize(
    "amounts,fine",
    [
        ([1.0] * 20, True),
        ([1.0] * 19, False),
        ([1.0] * 19 + [0.0], False),  # a stock that cost nothing does not count
        ([0.25] + [0.75 / 19] * 19, True),  # 1 / (0.0625 + 0.5625 / 19) = 10.9
        ([0.30] + [0.70 / 19] * 19, False),  # 1 / (0.09 + 0.49 / 19) = 8.6
        ([0.0] * 5, True),
        ([], True),
    ],
)
def test_what_counts_as_spread_over_stocks(amounts, fine):
    assert spread_over_stocks(pd.Series(amounts, dtype=float), RULES) is fine


def test_the_cap_on_one_stock_works_on_its_own():
    loose = dataclasses.replace(RULES, min_effective=1)
    assert spread_over_stocks(pd.Series([0.40] + [0.60 / 60] * 60), loose)
    assert not spread_over_stocks(pd.Series([0.41] + [0.59 / 59] * 59), loose)


YEARS = [year * 100 + month for year in range(1974, 1980) for month in range(1, 13)]  # own to 1975, gap 1976, then post


def even_run(months=YEARS, n=25):
    monthly, holdings = engine_tables({month: ([1.0] * n, [1.0] * n) for month in months})
    return monthly, holdings, even_costs(monthly, holdings)


def release(monthly, holdings, charged, rules=RULES):
    return build_release(TOY, monthly, holdings, IDENTITY, rules, PARAMS, YEARS[-1], charged)


def with_trades(charged, change):
    trades = charged.result.trades.copy()
    change(trades)
    return dataclasses.replace(charged, result=dataclasses.replace(charged.result, trades=trades))


@pytest.fixture(scope="module")
def even():
    return even_run()


@pytest.fixture(scope="module")
def even_report(even):
    return release(*even).report


def test_the_blocks_cover_the_released_months(even_report):
    """Each month: 50 stocks trade 0.1 at 0.005, so it costs 0.025 and turns over 50 * 0.1 / 4 = 1.25 a side."""
    costs = even_report["costs"]
    assert costs["blocks"] == [{"first_month": year * 100 + 1, "months": 12, "cost": 0.3} for year in range(1974, 1980)]
    window = {"turnover_long": 1.25, "turnover_short": 1.25, "spread_paid": 0.01}  # the full spread, twice the half
    assert costs["windows"] == {"own": window, "gap": None, "post": window}  # the gap has only 12 months
    assert costs["sources"] == {"quotes": 1.0, "estimated": 0.0, "filled": 0.0, "table": 0.0}


def test_a_bad_year_changes_its_own_window_only(even):
    monthly, holdings, charged = even

    def one_dear_stock(trades):
        trades.loc[(trades["permno"] == 3) & (trades["yyyymm"] // 100 == 1978), "cost"] = 0.03  # 0.36 of 0.654 in the year

    blocks = release(monthly, holdings, with_trades(charged, one_dear_stock)).report["costs"]["blocks"]
    assert [(block["first_month"], block["months"]) for block in blocks] == [(197401, 12), (197501, 12), (197601, 12), (197701, 36)]


def test_costs_of_nothing(even):
    """A record that never trades: every total is zero, and there is no spread and no source to tell about."""
    monthly, holdings, charged = even
    nothing = dataclasses.replace(charged, result=dataclasses.replace(charged.result, trades=charged.result.trades.iloc[:0]))
    report = release(monthly, holdings, nothing).report
    assert {block["cost"] for block in report["costs"]["blocks"]} == {0.0}
    assert report["costs"]["windows"]["own"] == {"turnover_long": 0.0, "turnover_short": 0.0, "spread_paid": None}
    assert report["costs"]["sources"] is None
    recheck(from_bytes(to_bytes(report)), TOY, RULES, PARAMS)


def test_trading_that_hangs_on_a_few_stocks_releases_nothing(even):
    """The attack: hold the same stocks for ever and swap one in and out. The turnover is then that stock's weight."""
    monthly, holdings, charged = even

    def only_five_trade(trades):
        trades.loc[(trades["side"] == "short") & (trades["permno"] > 1005), ["trade", "cost"]] = 0.0

    with pytest.raises(CostConcentrated):
        release(monthly, holdings, with_trades(charged, only_five_trade))


def test_trades_of_months_that_are_not_released_are_told_nowhere():
    months = YEARS[3:]
    monthly, holdings, charged = even_run(months)
    thin = holdings["yyyymm"].eq(months[0]) & holdings["side"].eq("long") & holdings["permno"].gt(10)
    holdings = holdings[~thin].copy()
    first = holdings["yyyymm"].eq(months[0]) & holdings["side"].eq("long")
    holdings.loc[first, "weight"] = 0.1
    monthly.loc[0, ["n_long", "n_eff_long", "max_weight_long"]] = [11, 10.0, 0.1]
    plain = release(monthly, holdings, charged).report
    assert plain["series"][0]["month"] == months[1]
    assert plain["costs"]["blocks"][0] == {"first_month": months[1], "months": 8, "cost": 0.2}

    def other_trades(trades):
        trades.loc[trades["yyyymm"] == months[0], ["trade", "cost"]] = [5.0, 0.9]

    charged.source.loc[months[0] - 1] = "table"
    assert release(monthly, holdings, with_trades(charged, other_trades)).report == plain


def test_costs_come_with_a_sealed_run_and_only_there(even):
    monthly, holdings, charged = even
    check = dataclasses.replace(IDENTITY, mode="check")
    with pytest.raises(GateError):
        release(monthly, holdings, None)
    with pytest.raises(GateError):
        build_release(TOY, monthly, holdings, check, RULES, PARAMS, YEARS[-1], charged)
    assert "costs" not in build_release(TOY, monthly, holdings, check, RULES, PARAMS, YEARS[-1]).report
    other = dataclasses.replace(charged, result=dataclasses.replace(charged.result, monthly=monthly[["yyyymm"]].iloc[1:]))
    with pytest.raises(GateError):
        release(monthly, holdings, other)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -0.001])
def test_impossible_costs_stop_the_gate(even, bad):
    monthly, holdings, charged = even
    with pytest.raises(ValueError):
        release(monthly, holdings, with_trades(charged, lambda trades: trades.__setitem__("cost", bad)))


def test_a_window_with_little_trading_is_known_more_finely_than_its_total():
    """Spread paid * turnover * months is the total again, and its error shrinks with the turnover."""
    monthly, holdings, _ = even_run()
    assert release(monthly, holdings, even_costs(monthly, holdings)).costs.precision == 1e-4
    quiet = release(monthly, holdings, even_costs(monthly, holdings, trade=0.0004)).costs
    # A turnover of 0.005 a side and a spread of 0.01 over the 24 own months: 24 * 0.0001 * (0.01 + 0.01).
    assert quiet.precision == pytest.approx(4.8e-5)


# --- The closed schema and the checks outside --------------------------------------------------------------------


def changed(report, change):
    report = copy.deepcopy(report)
    change(report["costs"])
    return report


def block(number, **values):
    return lambda costs: costs["blocks"][number].update(values)


def window(name, **values):
    return lambda costs: costs["windows"][name].update(values)


def merge(first, count):
    def change(costs):
        taken = costs["blocks"][first : first + count]
        together = {**taken[0], "months": sum(b["months"] for b in taken), "cost": round(sum(b["cost"] for b in taken), 4)}
        costs["blocks"][first : first + count] = [together]

    return change


BAD_SHAPES = {
    "a block too few": lambda costs: costs["blocks"].pop(),
    "a block too many": lambda costs: costs["blocks"].append({"first_month": 198001, "months": 1, "cost": 0.0}),
    "an empty block": lambda costs: costs["blocks"].append({"first_month": 198001, "months": 0, "cost": 0.0}),
    "no blocks": lambda costs: costs["blocks"].clear(),
    "another first month": block(1, first_month=197502),
    "a month short": block(1, months=11),
    "the wrong order": lambda costs: costs["blocks"].reverse(),
    "over the edge of a window": merge(1, 2),
    "two of three years": merge(3, 2),
    "all windows": merge(0, 6),
    "a negative cost": block(0, cost=-0.3),
    "a negative zero": block(0, cost=-0.0),
    "five decimals": block(0, cost=0.30001),
    "a whole number": block(0, cost=1),
    "a monthly cost": block(0, monthly=[0.025]),
    "a count of stocks": block(0, stocks=50),
    "a negative turnover": window("own", turnover_long=-0.1),
    "a net mean": window("own", net_mean=0.01),
    "no spread although it traded": window("own", spread_paid=None),
    "a spread above one": window("own", spread_paid=1.5),
    "a fourth window": lambda costs: costs["windows"].update(all=None),
    "shares that do not add up": lambda costs: costs["sources"].update(filled=0.03),
    "a share below zero": lambda costs: costs["sources"].update(quotes=1.01, filled=-0.01),
    "three decimals": lambda costs: costs["sources"].update(quotes=0.995, filled=0.005),
    "no sources although it cost something": lambda costs: costs.update(sources=None),
    "a fifth source": lambda costs: costs["sources"].update(other=0.0),
    "a note": lambda costs: costs.update(note="x"),
}


@pytest.mark.parametrize("name", BAD_SHAPES)
def test_a_wrong_costs_object_is_refused(even_report, name):
    validate(even_report)
    with pytest.raises(ReportError):
        validate(changed(even_report, BAD_SHAPES[name]))


def test_costs_cannot_be_left_out_or_put_in_a_check_report(even_report):
    report = copy.deepcopy(even_report)
    del report["costs"]
    with pytest.raises(ReportError):
        validate(report)


def test_rounded_shares_may_miss_one_by_their_rounding():
    for shares, fine in (((0.33, 0.33, 0.32, 0.0), True), ((0.26, 0.26, 0.26, 0.24), True), ((0.32, 0.33, 0.32, 0.0), False)):
        report = sealed_report()
        report["costs"]["sources"] = dict(zip(("quotes", "estimated", "filled", "table"), shares))
        if fine:
            validate(report)
        else:
            with pytest.raises(ReportError):
                validate(report)


BAD_SUMS = {
    "a total that the averages contradict": block(0, cost=0.35),
    "a turnover that the totals contradict": window("own", turnover_short=1.35),
    "a spread that the totals contradict": window("post", spread_paid=0.0102),
    "averages for a short window": lambda costs: costs["windows"].update(gap=costs["windows"]["own"]),
    "no averages for a long one": lambda costs: costs["windows"].update(post=None),
}


@pytest.mark.parametrize("name", BAD_SUMS)
def test_recheck_finds_averages_that_do_not_follow(even_report, name):
    report = changed(even_report, BAD_SUMS[name])
    validate(report)
    recheck(even_report, TOY, RULES, PARAMS)
    with pytest.raises(GateError):
        recheck(report, TOY, RULES, PARAMS)


def uneven_run(seed):
    """Every trade has its own size and spread, so every number is rounded."""
    monthly, holdings, charged = even_run()
    rng = np.random.default_rng(seed)
    n = len(charged.result.trades)
    size, half = rng.uniform(0.0, 0.08, n), rng.uniform(0.0005, 0.02, n)
    return monthly, holdings, with_trades(charged, lambda trades: trades.update(pd.DataFrame({"trade": size, "cost": size * half})))


def test_recheck_allows_for_rounding():
    for seed in range(5):
        recheck(release(*uneven_run(seed)).report, TOY, RULES, PARAMS)


def test_the_window_means_after_costs_are_the_true_ones_to_the_rounding():
    """Spreading a block's costs evenly over its months moves costs in time and leaves every window's average alone."""
    monthly, holdings, charged = uneven_run(7)
    report = release(monthly, holdings, charged).report
    by_month = charged.result.trades.groupby("yyyymm")["cost"].sum().reindex(monthly["yyyymm"]).to_numpy()
    for scale in (0.5, 1.0, 2.0):
        true = pd.DataFrame({"yyyymm": monthly["yyyymm"], "ret_ls": monthly["ret_ls"] - scale * by_month})
        outside = monthly_returns(report, scale)
        assert list(outside["yyyymm"]) == list(true["yyyymm"])
        for name in (IN_SAMPLE, POST_PUB):
            means = [window_stats(TOY, table, name, PARAMS).mean for table in (true, outside)]
            # Half a unit for each return, and half a unit for each yearly total, over its twelve months.
            assert abs(means[0] - means[1]) <= 0.00005 + scale * 0.00005 / 12 + 1e-12


def test_the_judge_takes_the_table(even_report):
    before, after = monthly_returns(even_report, 0.0), monthly_returns(even_report)
    assert list(before["ret_ls"]) == [row["ret"] for row in even_report["series"]]
    stats = strategy_stats(TOY, before, after, PARAMS)
    assert stats.basis == "net"
    assert stats.mean_pp == pytest.approx(window_stats(TOY, before, POST_PUB, PARAMS).mean - 0.025)


def test_only_a_sealed_release_has_monthly_returns(even_report):
    for report, scale in (({**even_report, "mode": "check"}, 1.0), ({**even_report, "status": "refused"}, 1.0),
                          (even_report, -1.0), (even_report, float("nan"))):  # fmt: skip
        with pytest.raises(ValueError):
            monthly_returns(report, scale)
