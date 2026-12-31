import numpy as np
import pandas as pd
import pytest
from vault_reports import check_report, sealed_report

from pot.vault.differencing import Release, exposes_a_stock
from pot.vault.ledger import Ledger
from pot.vault.rules import load_rules

RULES = load_rules()
MONTHS = range(1, 61)


def release(long, short=None, months=MONTHS, precision=1e-4):
    """The same equal-weighted portfolio every month. long and short are stock numbers."""
    short = range(5001, 5001 + 40) if short is None else short
    row = [(stock, 1.0 / len(long)) for stock in long] + [(stock, -1.0 / len(short)) for stock in short]
    cells = [(month, stock, weight) for month in months for stock, weight in row]
    return Release(pd.DataFrame(cells, columns=["yyyymm", "permno", "weight"]), precision)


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
    before, after = release(range(1, 31), months=range(1, 31)), release(range(1, 30), months=range(1, 61))
    assert not exposes_a_stock(after, [before], RULES)
    assert exposes_a_stock(after, [before], RULES, monthly=True)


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
    ledger.add({**sealed_report(), "run_id": "r-20270204-000000"}, first)
    assert ledger.sealed("toy_momentum").run_id == "r-20270204-000000"
    assert ledger.entries("other_paper") == []


def test_the_ledger_counts_runs_and_never_forgets_one(tmp_path):
    ledger = Ledger(tmp_path / "ledger")
    assert ledger.runs("toy_momentum") == []
    ledger.start("toy_momentum", "r-20270203-192210")
    ledger.start("toy_momentum", "r-20270203-192211")
    assert ledger.runs("toy_momentum") == ["r-20270203-192210", "r-20270203-192211"]
    assert ledger.runs("other_paper") == [] and ledger.entries("toy_momentum") == []
    with pytest.raises(FileExistsError):
        ledger.start("toy_momentum", "r-20270203-192210")


def test_a_release_is_never_overwritten(tmp_path):
    ledger = Ledger(tmp_path / "ledger")
    ledger.add(check_report(), release(range(1, 31)))
    with pytest.raises(FileExistsError):
        ledger.add(check_report(), release(range(1, 31)))
