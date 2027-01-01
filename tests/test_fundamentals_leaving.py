"""The form of the two aggregate reports that may leave a locked area: bands and rounded shares, never an exact count."""

import json

import numpy as np
import pandas as pd
import pytest
from test_fundamentals_link import company, link, simple
from test_fundamentals_validate import reference_from

from pot.data.months import month_range
from pot.fundamentals.leaving import UNDER_SMALLEST, band
from pot.fundamentals.link import link_diagnostics
from pot.fundamentals.rules import load_fundamentals_rules
from pot.fundamentals.validate import compare_with_reference
from pot.vault.report import STOCK_BANDS

RULES = load_fundamentals_rules()
BANDS = {*STOCK_BANDS.values(), UNDER_SMALLEST}


@pytest.mark.parametrize(
    ("count", "expected"),
    [(0, "under 20"), (19, "under 20"), (20, "20-49"), (49, "20-49"), (50, "50-99"), (999, "500-999"), (1000, "1000+"), (10**7, "1000+")],
)
def test_bands(count, expected):
    assert band(count) == expected


def leaves(value, path=()):
    if isinstance(value, dict):
        for key, inner in value.items():
            yield from leaves(inner, (*path, key))
    else:
        yield path, value


def assert_fit_to_leave(released):
    """Every value is a band, a share with two decimals, a yes or no, or nothing. Only the years left out are counted."""
    assert json.loads(json.dumps(released)) == released
    for path, value in leaves(released):
        if path == ("years_left_out",):
            assert type(value) is int
        elif type(value) is float:
            assert 0 <= value <= 1 and value == round(value, 2), path
        else:
            assert value is None or type(value) is bool or value in BANDS, path


def letters(number):
    return chr(65 + number // 26) + chr(65 + number % 26)


@pytest.fixture(scope="module")
def diagnostics():
    """23 linked and 7 unlinked stocks from 1970; 8 of the linked ones end in 1973, so 15 are left from 1974."""
    stocks, firms = [], []
    for number in range(30):
        code = letters(number) * 4
        last = "1973-12-31" if number < 8 else "1976-12-31"
        stocks.append(simple(987001 + number, "x", last=last).assign(cusip=code))
        firms.append(company(f"g{number:02d}", "x").assign(cusip=(code if number < 23 else "QQQQ" + code[:4]) + "0"))
    return link_diagnostics(link(stocks, firms))


def test_link_diagnostics_fit_to_leave(diagnostics):
    released = diagnostics.for_release()
    assert_fit_to_leave(released)
    assert diagnostics.by_year["stocks_linked"].to_dict() == {1970: 23, 1971: 23, 1972: 23, 1973: 23, 1974: 15, 1975: 15, 1976: 15}
    assert list(released["years"]) == ["1970", "1971", "1972", "1973"] and released["years_left_out"] == 3
    assert released["years"]["1970"] == {
        "stocks_listed": "20-49", "stocks_linked": "20-49", "share_of_stocks_linked": 0.77,
        "stock_months_listed": "200-499", "stock_months_linked": "200-499", "share_of_stock_months_linked": 0.77,
        "stock_months_ambiguous": "under 20", "company_months_refused_tier_2": "under 20",
        "stocks_linked_tier_1": "20-49", "stocks_linked_tier_2": "under 20",
        "stock_months_linked_tier_1": "200-499", "stock_months_linked_tier_2": "under 20",
    }  # fmt: skip
    assert (released["companies"], released["companies_never_linked"]) == ("20-49", "under 20")


def test_no_exact_count_and_no_identifier_survives(diagnostics):
    text = json.dumps(diagnostics.for_release())
    for count in (23, 30, 276, 360, 7):  # the exact counts in the full report
        assert f" {count}," not in text and f" {count}}}" not in text
    assert "9870" not in text and "g0" not in text and letters(0) * 4 not in text


def report_on(n_stocks, n_late):
    """A reference on n_stocks in 1976 and n_late of them in 1977; ours lacks one stock and disagrees on another."""
    months = pd.Index(month_range(197601, 197712), name="yyyymm")
    reference = pd.DataFrame(0.1, index=months, columns=pd.RangeIndex(987001, 987001 + n_stocks, name="permno"))
    reference.iloc[12:, n_late:] = np.nan
    own = reference.copy()
    own.iloc[:, 0], own.iloc[:, 1] = np.nan, 0.5
    return compare_with_reference(own, reference_from(reference), RULES)


def test_validation_report_fit_to_leave():
    report = report_on(n_stocks=31, n_late=20)
    assert report.by_year["reference_stocks"].to_dict() == {1976: 31, 1977: 20}
    assert report.by_year["common_stocks"].to_dict() == {1976: 30, 1977: 19}
    assert (report.reference_stocks, report.common_stocks) == (31, 30)
    released = report.for_release()
    assert_fit_to_leave(released)
    assert released == {
        "passed": False, "coverage_ok": True, "agreement_ok": False, "coverage": 0.96, "agreement": 0.96,
        "reference_stocks": "20-49", "common_stocks": "20-49", "reference_months": "500-999", "common_months": "500-999",
        "agreeing_months": "500-999", "own_only_months": "under 20",
        "years": {
            "1976": {
                "reference_months": "200-499", "common_months": "200-499", "agreeing_months": "200-499", "own_only_months": "under 20",
                "reference_stocks": "20-49", "common_stocks": "20-49", "coverage": 0.97, "agreement": 0.97,
            }
        },
        "years_left_out": 1,
    }  # fmt: skip


def test_shares_over_fewer_than_twenty_stocks_do_not_leave():
    released = report_on(n_stocks=20, n_late=20).for_release()
    assert_fit_to_leave(released)
    assert (released["coverage"], released["agreement"], released["years"], released["years_left_out"]) == (None, None, {}, 2)
