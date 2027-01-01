"""The second link tier, by the six-character issuer part. Issuer parts are one letter repeated."""

import inspect
from dataclasses import replace

import numpy as np
import pandas as pd
import pytest
from test_fundamentals_checks import MADE, PANEL, VIEW
from test_fundamentals_link import MONTHS, company, moved_identifier, security
from test_fundamentals_validate import reference_from

from pot.data.months import month_range
from pot.fundamentals import validate
from pot.fundamentals.filters import standard_annual
from pot.fundamentals.link import build_link, company_periods, link_diagnostics
from pot.fundamentals.rules import load_fundamentals_rules
from pot.fundamentals.validate import asset_growth, choose_link

RULES = load_fundamentals_rules()


def stock(permno, *codes, first="1969-01-15", last="1976-12-31"):
    """A stock with one record per code, changing on 1 January 1973."""
    if len(codes) == 1:
        return security(permno, (first, last), (codes[0], first, last)).assign(cusip=codes[0])
    records = ("x", first, "1972-12-31"), ("x", "1973-01-01", last)
    return security(permno, (first, last), *records).assign(cusip=list(codes))


def firm(gvkey, code, first_year=1968, last_year=1976):
    return company(gvkey, "x", first_year, last_year).assign(cusip=code + "0")


def link(securities, companies, tiers=(1, 2), permnos=None):
    history = pd.concat(securities)
    permnos = sorted(set(history["permno"])) if permnos is None else permnos
    return build_link(history, company_periods(pd.concat(companies)), MONTHS, permnos, RULES, tiers=tiers)


def months_by_tier(found, permno, gvkey):
    rows = found.table[(found.table["permno"] == permno) & (found.table["gvkey"] == gvkey) & (found.table["yyyymm"] >= MONTHS[0])]
    return {tier: list(part["yyyymm"]) for tier, part in rows.groupby("tier")}


def refused(found):
    return link_diagnostics(found).by_year["company_months_refused_tier_2"].to_dict()


NONE_REFUSED = dict.fromkeys(range(1970, 1977), 0)
ALL_REFUSED = dict.fromkeys(range(1970, 1977), 12)


def test_tier_2_is_off_unless_asked_for():
    history, periods = stock(1, "AAAAAA10"), company_periods(firm("g1", "AAAAAA20"))
    assert build_link(history, periods, MONTHS, [1], RULES).table.empty


def test_one_stock_and_one_company_with_the_issuer_part_are_linked():
    found = link([stock(1, "AAAAAA10")], [firm("g1", "AAAAAA20")])
    assert months_by_tier(found, 1, "g1") == {2: MONTHS}
    assert refused(found) == NONE_REFUSED


def test_a_tier_1_link_is_marked_as_one():
    assert months_by_tier(link([stock(1, "AAAAAA10")], [firm("g1", "AAAAAA10")]), 1, "g1") == {1: MONTHS}


def test_the_issuer_part_may_be_an_old_one():
    assert months_by_tier(link([stock(1, "AAAAAA10", "BBBBBB10")], [firm("g1", "AAAAAA20")]), 1, "g1") == {2: MONTHS}


def test_two_share_classes_of_one_issuer_stay_unlinked():
    found = link([stock(1, "AAAAAA10"), stock(2, "AAAAAA20")], [firm("g1", "AAAAAA30")])
    assert found.table.empty and refused(found) == ALL_REFUSED


def test_the_second_class_stays_unlinked_when_the_first_has_the_company():
    found = link([stock(1, "AAAAAA10"), stock(2, "AAAAAA20")], [firm("g1", "AAAAAA10")])
    assert months_by_tier(found, 1, "g1") == {1: MONTHS}
    assert set(found.table["permno"]) == {1} and refused(found) == NONE_REFUSED


def test_an_issuer_part_shared_by_two_companies_stays_unlinked():
    found = link([stock(1, "AAAAAA10")], [firm("g1", "AAAAAA20"), firm("g2", "AAAAAA30")])
    assert found.table.empty and refused(found) == dict.fromkeys(range(1970, 1977), 24)


def test_a_linked_company_still_counts_as_sharing_the_issuer_part():
    found = link([stock(1, "AAAAAA10")], [firm("g1", "AAAAAA10"), firm("g2", "AAAAAA20")])
    assert months_by_tier(found, 1, "g1") == {1: MONTHS}
    assert set(found.table["gvkey"]) == {"g1"} and refused(found) == ALL_REFUSED


def test_only_stocks_alive_and_companies_reporting_in_the_month_count():
    found = link(
        [stock(1, "AAAAAA10"), stock(2, "AAAAAA20", first="1974-02-15")], [firm("g1", "AAAAAA30"), firm("g2", "AAAAAA40", 1972, 1972)]
    )
    # The second company reports from December 1972, and the second stock is listed in February 1974.
    assert months_by_tier(found, 1, "g1") == {2: month_range(197001, 197211)}


def test_tier_2_keeps_to_the_dates_of_the_stock_and_the_company():
    found = link([stock(1, "AAAAAA10", first="1971-03-15", last="1975-06-10")], [firm("g1", "AAAAAA20", 1968, 1971)])
    assert months_by_tier(found, 1, "g1") == {2: month_range(197103, 197404)}


def test_tier_2_never_takes_a_stock_that_tier_1_linked():
    found = link([stock(1, "AAAAAA10", "BBBBBB10")], [firm("g1", "BBBBBB10"), firm("g2", "AAAAAA20")])
    assert months_by_tier(found, 1, "g1") == {1: MONTHS}
    assert months_by_tier(found, 1, "g2") == {} and refused(found) == ALL_REFUSED


def test_one_stock_wanted_by_two_companies_through_two_issuer_parts_stays_unlinked():
    found = link([stock(1, "AAAAAA10", "BBBBBB10")], [firm("g1", "AAAAAA20"), firm("g2", "BBBBBB20")])
    assert found.table.empty and refused(found) == dict.fromkeys(range(1970, 1977), 24)


def test_a_month_tier_1_found_ambiguous_is_not_opened_again():
    # After 1974 neither stock has the company's identifier in force, and tier 1 drops both.
    found = link(moved_identifier("C"), [company("g1", "A")])
    assert found.wide().loc[197501:].isna().all(axis=None)
    # Here one stock matches two companies in full, and neither identifier is in force after 1972.
    records = ("A", "1969-01-15", "1970-06-30"), ("B", "1970-07-01", "1972-12-31"), ("C", "1973-01-01", "1976-12-31")
    stuck = security(1, ("1969-01-15", "1976-12-31"), *records)
    found = link([stuck], [company("g1", "A"), company("g2", "B")])
    assert found.wide().loc[197301:].isna().all(axis=None)


def test_tier_1_is_the_same_with_and_without_tier_2():
    periods = company_periods(standard_annual(MADE.annual))
    one, both = (build_link(MADE.history, periods, VIEW.months, VIEW.wide("mthret").columns, RULES, tiers=tiers) for tiers in ((1,), (1, 2)))
    first = both.table[both.table["tier"] == 1].reset_index(drop=True)
    pd.testing.assert_frame_equal(first, one.table)
    pd.testing.assert_frame_equal(both.dropped, one.dropped)
    for side in ("permno", "gvkey"):
        assert not both.table.duplicated([side, "yyyymm"]).any()


def test_tier_2_up_to_a_month_does_not_depend_on_later_accounts():
    securities = [stock(1, "AAAAAA10"), stock(2, "AAAAAA20", first="1974-02-15")]
    accounts = pd.concat([firm("g1", "AAAAAA30"), firm("g2", "AAAAAA40", 1972, 1972)])
    full = link(securities, [accounts]).wide()
    for cut in (197106, 197301, 197512):
        kept = accounts["datadate"].dt.year * 100 + accounts["datadate"].dt.month <= cut
        pd.testing.assert_frame_equal(link(securities, [accounts[kept]]).wide().loc[:cut], full.loc[:cut])


def test_diagnostics_by_tier():
    found = link([stock(1, "AAAAAA10"), stock(2, "BBBBBB10")], [firm("g1", "AAAAAA10"), firm("g2", "BBBBBB20", 1974, 1976)])
    year = link_diagnostics(found).by_year.loc[1974]
    assert (year["stocks_linked_tier_1"], year["stocks_linked_tier_2"]) == (1, 1)
    assert (year["stock_months_linked_tier_1"], year["stock_months_linked_tier_2"]) == (12, 1)
    assert (year["stocks_linked"], year["stock_months_linked"]) == (2, 13)


@pytest.mark.parametrize("tiers", [(), (2,), (2, 1), (1, 1), (1, 3)])
def test_tiers_out_of_order_are_refused(tiers):
    with pytest.raises(ValueError, match="tiers"):
        link([stock(1, "AAAAAA10")], [firm("g1", "AAAAAA10")], tiers=tiers)


# The fixed order: tier 1 alone first, tier 2 only if a floor is missed

EARLY = replace(RULES, validation_after_year=1965)
ANNUAL = standard_annual(MADE.annual)
MONTHS_ASKED, STOCKS = VIEW.months, list(VIEW.wide("mthret").columns)
PLAIN_LINK = build_link(MADE.history, company_periods(ANNUAL), MONTHS_ASKED, STOCKS, EARLY)
REFERENCE = reference_from(asset_growth(ANNUAL, PLAIN_LINK, EARLY))


def with_codes(change, every=2):
    """Change the identifier of every second linked company; the accounts themselves stay right."""
    companies = sorted(set(PLAIN_LINK.table["gvkey"]))[::every]
    chosen = ANNUAL["gvkey"].isin(companies)
    return ANNUAL.assign(cusip=ANNUAL["cusip"].mask(chosen, ANNUAL["cusip"].map(change)))


def choose(annual, rules=EARLY, reference=REFERENCE):
    return choose_link(MADE.history, annual, reference, MONTHS_ASKED, STOCKS, rules)


def other_issue(code):
    return code[:6] + "77" + code[8:]


def other_issuer(code):
    return "ZZ" + code[2:]


def test_tier_2_is_never_tried_when_tier_1_passes(monkeypatch):
    tried = []
    monkeypatch.setattr(validate, "build_link", lambda *args, tiers, **more: tried.append(tiers) or build_link(*args, tiers=tiers, **more))
    choice = choose(ANNUAL)
    assert choice.tiers == (1,) and choice.passed and tried == [(1,)]
    assert list(choice.reports) == list(choice.diagnostics) == [(1,)]
    pd.testing.assert_frame_equal(choice.link.table, PLAIN_LINK.table)


def test_tier_2_is_used_when_only_it_passes():
    choice = choose(with_codes(other_issue))
    assert choice.tiers == (1, 2) and choice.passed
    assert not choice.reports[(1,)].coverage_ok and choice.reports[(1, 2)].passed
    assert set(choice.link.table["tier"]) == {1, 2}


def test_no_link_is_returned_when_both_fail():
    choice = choose(with_codes(other_issuer))
    assert (choice.tiers, choice.link, choice.passed) == (None, None, False)
    assert list(choice.reports) == [(1,), (1, 2)]


def test_a_missed_agreement_floor_also_calls_for_tier_2():
    wrong = REFERENCE.assign(reference=REFERENCE["reference"] + 1.0)
    choice = choose(ANNUAL, reference=wrong)
    assert choice.reports[(1,)].coverage_ok and list(choice.reports) == [(1,), (1, 2)] and not choice.passed


def test_tier_2_is_not_tried_when_the_rules_leave_it_out():
    choice = choose(with_codes(other_issue), replace(EARLY, link_tiers=(1,)))
    assert choice.tiers is None and list(choice.reports) == [(1,)]


def test_the_choice_takes_no_returns():
    assert list(inspect.signature(choose_link).parameters) == ["history", "annual", "reference", "months", "permnos", "rules", "quarterly"]
    assert np.isfinite(REFERENCE["reference"]).all() and "mthret" in PANEL
