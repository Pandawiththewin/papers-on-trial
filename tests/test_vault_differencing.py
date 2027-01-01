import numpy as np
import pandas as pd
import pytest
from vault_reports import check_report, sealed_report

from pot.vault.differencing import CostRelease, Release, costs_expose_a_stock, exposes_a_stock
from pot.vault.ledger import Ledger
from pot.vault.rules import load_rules

RULES = load_rules()
MONTHS = range(1, 61)
COSTS = CostRelease(  # for the small sealed report: one total for its two months
    pd.DataFrame({"yyyymm": [196501, 196502], "permno": [1, 2], "amount": [0.5, 0.25], "cost": [0.01, 0.0015]}), ((196501, 196502),), 1e-4
)


def release(long, short=None, months=MONTHS, precision=1e-4, monthly=False):
    """The same equal-weighted portfolio every month. long and short are stock numbers."""
    short = range(5001, 5001 + 40) if short is None else short
    row = [(stock, 1.0 / len(long)) for stock in long] + [(stock, -1.0 / len(short)) for stock in short]
    cells = [(month, stock, weight) for month in months for stock, weight in row]
    return Release(pd.DataFrame(cells, columns=["yyyymm", "permno", "weight"]), precision, monthly)


def test_the_first_release_has_nothing_to_be_compared_with():
    assert not exposes_a_stock(release(range(1, 31)), [], RULES)


def test_the_same_portfolio_again_is_harmless():
    assert not exposes_a_stock(release(range(1, 31)), [release(range(1, 31))], RULES)


def test_dropping_one_stock_from_a_small_side_would_expose_it():
    before, after = release(range(1, 31)), release(range(1, 30))
    # The attack: 30 * mean(before) - 29 * mean(after) is stock 30's return.
    returns = np.random.default_rng(5).normal(0.01, 0.1, 31)
    recovered = 30 * round(returns[1:31].mean(), 4) - 29 * round(returns[1:30].mean(), 4)
    assert abs(recovered - returns[30]) < 0.004
    assert exposes_a_stock(after, [before], RULES)


def test_swapping_a_few_stocks_in_a_small_side_is_stopped():
    assert exposes_a_stock(release([*range(1, 28), 101, 102, 103]), [release(range(1, 31))], RULES)


def test_a_really_different_portfolio_is_fine():
    assert not exposes_a_stock(release(range(16, 46)), [release(range(1, 31))], RULES)


def test_rounding_hides_a_one_stock_change_in_a_large_side():
    many = range(6001, 6301)
    before, after = release(range(1, 301), many), release(range(1, 300), many)
    # One stock of 300 moves the mean by a three-hundredth of its return: 0.0001 of rounding is 3 points of return.
    assert not exposes_a_stock(after, [before], RULES)
    # With two more decimals the same change would be readable.
    assert exposes_a_stock(release(range(1, 300), many, precision=1e-6), [before], RULES)


def test_a_change_in_a_single_month_is_hidden_by_averaging():
    before = release(range(1, 31))
    cells = before.cells.copy()
    cells.loc[(cells["yyyymm"] == 7) & (cells["permno"] == 30), "permno"] = 99
    assert not exposes_a_stock(Release(cells, 1e-4), [before], RULES)


def test_an_extra_month_exposes_a_portfolio_and_not_a_stock():
    assert not exposes_a_stock(release(range(1, 31)), [release(range(1, 31), months=range(1, 60))], RULES)


def test_extra_months_do_not_hide_a_difference_when_every_month_is_published():
    before = release(range(1, 31), months=range(1, 31))
    assert not exposes_a_stock(release(range(1, 30), months=range(1, 61)), [before], RULES)
    after = release(range(1, 30), months=range(1, 61), monthly=True)
    assert exposes_a_stock(after, [before], RULES)
    assert exposes_a_stock(before, [after], RULES)  # and the other way round, now that papers are compared


def test_the_same_portfolio_with_the_opposite_sign_is_no_disguise():
    before, short = release(range(1, 31)), range(5001, 5041)
    assert not exposes_a_stock(release(short, range(1, 31)), [before], RULES)
    assert exposes_a_stock(release(short, range(1, 30)), [before], RULES)


@pytest.mark.parametrize("monthly", [False, True], ids=["averages", "series"])
def test_a_single_month_counts_when_both_publish_every_month(monthly):
    before = release(range(1, 31), monthly=monthly)
    cells = before.cells.copy()
    cells.loc[(cells["yyyymm"] == 7) & (cells["permno"] == 30), "permno"] = 99
    assert exposes_a_stock(Release(cells, 1e-4, monthly), [before], RULES) == monthly


def test_two_different_series_are_fine():
    before = release(range(1, 31), monthly=True)
    assert not exposes_a_stock(release(range(16, 46), range(5021, 5061), monthly=True), [before], RULES)
    assert not exposes_a_stock(release(range(1, 31), monthly=True), [before], RULES)


def test_three_series_that_isolate_a_stock_together_in_one_month():
    short, others = range(5001, 5041), [month for month in MONTHS if month != 7]
    a, b = release(range(1, 31), short, monthly=True), release(range(31, 61), short, monthly=True)
    usual, odd = release(range(101, 160), short, others), release(range(1, 60), short, [7])
    c = Release(pd.concat([usual.cells, odd.cells]), 1e-4, True)
    assert not exposes_a_stock(c, [a], RULES) and not exposes_a_stock(c, [b], RULES)
    assert exposes_a_stock(c, [a, b], RULES)


def test_rounding_errors_of_many_months_average_out():
    # Each month hides the one stock of 300; the average of 600 published months does not.
    many, months = range(6001, 6301), range(1, 601)
    before = release(range(1, 301), many, months, monthly=True)
    assert exposes_a_stock(release(range(1, 300), many, months, monthly=True), [before], RULES)


def test_three_releases_that_only_together_isolate_a_stock():
    # A = 1..30, B = 31..60, C = A and B without stock 60. No two are close: 60 A-B stocks against 59.
    short = range(5001, 5041)
    a, b, c = release(range(1, 31), short), release(range(31, 61), short), release(range(1, 60), short)
    assert not exposes_a_stock(c, [a], RULES)
    assert not exposes_a_stock(c, [b], RULES)
    assert exposes_a_stock(c, [a, b], RULES)


def test_the_ledger_remembers_releases(tmp_path):
    ledger = Ledger(tmp_path / "ledger")
    assert ledger.entries("toy_momentum") == []
    first = release(range(1, 31))
    data = ledger.add(check_report(), first)
    (entry,) = ledger.checks("toy_momentum")
    assert entry.report == data
    assert entry.release.precision == first.precision
    pd.testing.assert_frame_equal(entry.release.cells, first.cells)
    assert ledger.sealed("toy_momentum") is None
    ledger.add({**sealed_report(), "run_id": "r-20270204-000"}, first, COSTS)
    assert ledger.sealed("toy_momentum").run_id == "r-20270204-000"
    assert ledger.entries("other_paper") == []


def test_the_ledger_remembers_the_costs_of_a_sealed_release(tmp_path):
    ledger = Ledger(tmp_path / "ledger")
    with pytest.raises(ValueError):
        ledger.add(sealed_report(), release(range(1, 31)))
    with pytest.raises(ValueError):
        ledger.add(check_report(), release(range(1, 31)), COSTS)
    assert ledger.all_entries() == []
    ledger.add(sealed_report(), release(range(1, 31)), COSTS)
    saved = ledger.sealed("toy_momentum").costs
    pd.testing.assert_frame_equal(saved.cells, COSTS.cells)
    assert (saved.blocks, saved.precision) == (COSTS.blocks, COSTS.precision)


def traded(stocks, years=(2001, 2002, 2003), amount=0.05, half_spread=0.01, whole=False, thin=None):
    """Every stock traded in every month. thin: (stock, amount, half-spread) of one more. whole: one total for all years."""
    rows = [(stock, amount, half_spread) for stock in stocks] + ([thin] if thin else [])
    months = [year * 100 + month for year in years for month in range(1, 13)]
    cells = [(month, stock, size, size * half) for month in months for stock, size, half in rows]
    blocks = (tuple(months),) if whole else tuple(tuple(months[start : start + 12]) for start in range(0, len(months), 12))
    return CostRelease(pd.DataFrame(cells, columns=["yyyymm", "permno", "amount", "cost"]), blocks, 1e-4)


THIN = (999, 0.009, 0.04)  # less than a hundredth of the portfolio, so its return stays hidden, but dear to trade


@pytest.mark.parametrize("whole", [(False, False), (True, True), (True, False), (False, True)], ids=str)
def test_two_papers_whose_costs_differ_by_one_stock(whole):
    """The attack: the difference of two yearly totals, divided by what was traded of the stock, is its half-spread."""
    old, new = traded(range(300), whole=whole[0]), traded(range(300), whole=whole[1], thin=THIN)
    told = [round(release.cells["cost"].sum(), 4) for release in (old, new)]
    assert (told[1] - told[0]) / (36 * 0.009) == pytest.approx(0.04, abs=0.0005)
    assert costs_expose_a_stock(new, [old], RULES)
    assert costs_expose_a_stock(old, [new], RULES)


def test_one_year_in_common_is_enough():
    old, new = traded(range(300), years=(2003, 2004)), traded(range(300), thin=THIN)
    assert costs_expose_a_stock(new, [old], RULES)
    # With one total for all years the common year cannot be taken out of it.
    assert not costs_expose_a_stock(traded(range(300), thin=THIN, whole=True), [old], RULES)


def test_costs_that_do_not_expose_a_stock():
    old = traded(range(300))
    assert not costs_expose_a_stock(old, [], RULES)
    assert not costs_expose_a_stock(old, [old, old], RULES)  # the same numbers again
    assert not costs_expose_a_stock(traded(range(200, 500)), [old], RULES)  # really different
    assert not costs_expose_a_stock(traded(range(300), years=(2011, 2012), thin=THIN), [old], RULES)  # no common month
    hidden = (999, 0.0002, 0.04)  # 0.0024 traded in a year: a unit of rounding is four points of half-spread
    assert not costs_expose_a_stock(traded(range(300), years=(2001,), thin=hidden), [traded(range(300), years=(2001,))], RULES)


def test_a_mix_of_three_totals_that_leaves_one_stock():
    """A = X + Y, B = X, C = Y + the thin stock: neither pair is close, but C - A + B is the stock alone."""
    both, first, second = traded(range(400)), traded(range(200)), traded(range(200, 400), thin=THIN)
    for new, earlier in ((second, [both, first]), (both, [first, second])):
        assert not any(costs_expose_a_stock(new, [old], RULES) for old in earlier)
        assert costs_expose_a_stock(new, earlier, RULES)


def test_the_ledger_lists_the_releases_of_every_paper(tmp_path):
    ledger = Ledger(tmp_path / "ledger")
    assert ledger.all_entries() == []
    ledger.start("a_paper_that_never_released", "r-20270203-001")
    ledger.add(check_report(), release(range(1, 31)))
    ledger.add({**sealed_report(), "paper_id": "other_paper", "run_id": "r-20270204-000"}, release(range(1, 31)), COSTS)
    found = {(entry.mode, entry.release.monthly) for entry in ledger.all_entries()}
    assert found == {("check", False), ("sealed", True)}


def test_the_ledger_counts_runs_and_never_forgets_one(tmp_path):
    ledger = Ledger(tmp_path / "ledger")
    assert ledger.runs("toy_momentum") == []
    ledger.start("toy_momentum", "r-20270203-210")
    ledger.start("toy_momentum", "r-20270203-211")
    assert ledger.runs("toy_momentum") == ["r-20270203-210", "r-20270203-211"]
    assert ledger.runs("other_paper") == [] and ledger.entries("toy_momentum") == []
    with pytest.raises(FileExistsError):
        ledger.start("toy_momentum", "r-20270203-210")


def test_a_release_is_never_overwritten(tmp_path):
    ledger = Ledger(tmp_path / "ledger")
    ledger.add(check_report(), release(range(1, 31)))
    with pytest.raises(FileExistsError):
        ledger.add(check_report(), release(range(1, 31)))
