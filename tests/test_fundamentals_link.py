"""Hand-made links. Identifiers are one letter repeated, so they cannot be mistaken for real ones."""

import pandas as pd
import pytest

from pot.data.months import month_range
from pot.fundamentals.link import build_link, company_periods, link_diagnostics
from pot.fundamentals.rules import load_fundamentals_rules

RULES = load_fundamentals_rules()
MONTHS = month_range(197001, 197612)


def security(permno, life, *records):
    """records: (letter, first day, last day) in order."""
    first, last = life
    return pd.DataFrame(
        {
            "permno": permno,
            "secinfostartdt": pd.to_datetime([start for _, start, _ in records]),
            "secinfoenddt": pd.to_datetime([end for _, _, end in records]),
            "securitybegdt": pd.Timestamp(first),
            "securityenddt": pd.Timestamp(last),
            "cusip": [letter and letter * 8 for letter, _, _ in records],
        }
    )


def simple(permno, letter, first="1969-01-15", last="1976-12-31"):
    return security(permno, (first, last), (letter, first, last))


def company(gvkey, letter, first_year=1968, last_year=1976):
    dates = pd.to_datetime([f"{year}-12-31" for year in range(first_year, last_year + 1)])
    return pd.DataFrame({"gvkey": gvkey, "datadate": dates, "cusip": letter * 8 + "0"})


def link(securities, companies, months=MONTHS, permnos=None):
    history = pd.concat(securities)
    permnos = sorted(set(history["permno"])) if permnos is None else permnos
    return build_link(history, company_periods(pd.concat(companies)), months, permnos, RULES)


def months_of(found, permno, gvkey):
    column = found.wide()[permno]
    return list(column.index[column == gvkey])


def test_wide_has_one_row_per_month_and_one_column_per_asked_stock():
    wide = link([simple(1, "A"), simple(2, "B")], [company("g1", "A")], permnos=[1, 2, 3]).wide()
    assert list(wide.index) == MONTHS and list(wide.columns) == [1, 2, 3]
    assert (wide[1] == "g1").all()
    assert wide[[2, 3]].isna().all(axis=None)


def test_a_company_is_matched_to_an_old_and_to_a_new_identifier_of_the_stock():
    changed = security(1, ("1969-01-15", "1976-12-31"), ("A", "1969-01-15", "1972-03-09"), ("B", "1972-03-10", "1976-12-31"))
    assert months_of(link([changed], [company("g1", "B")]), 1, "g1") == MONTHS
    assert months_of(link([changed], [company("g1", "A")]), 1, "g1") == MONTHS


def test_the_link_is_used_only_inside_the_dates_of_the_security():
    found = link([simple(1, "A", "1971-03-15", "1973-06-08")], [company("g1", "A")])
    assert months_of(found, 1, "g1") == month_range(197103, 197306)


def test_the_link_starts_with_the_first_accounts_and_ends_28_months_after_the_last():
    found = link([simple(1, "A")], [company("g1", "A", 1970, 1972)])
    # December 1972 plus 28 months is April 1975.
    assert months_of(found, 1, "g1") == month_range(197012, 197504)


def test_a_gap_in_the_accounts_longer_than_the_window_breaks_the_link():
    found = link([simple(1, "A")], [company("g1", "A", 1968, 1970), company("g1", "A", 1974, 1976)])
    assert months_of(found, 1, "g1") == month_range(197001, 197304) + month_range(197412, 197612)


def test_the_second_share_class_of_a_company_stays_unlinked():
    found = link([simple(1, "A"), simple(2, "B")], [company("g1", "A")])
    assert months_of(found, 1, "g1") == MONTHS
    assert found.wide()[2].isna().all()


def test_an_identifier_reused_after_the_first_stock_died():
    found = link(
        [simple(1, "A", "1965-01-15", "1971-05-28"), simple(2, "A", "1973-02-01", "1976-12-31")],
        [company("g_old", "A", 1964, 1970), company("g_new", "A", 1973, 1976)],
    )
    assert months_of(found, 1, "g_old") == month_range(197001, 197105)
    # The old company's accounts still count until April 1973, before the new company has any.
    assert months_of(found, 2, "g_old") == month_range(197302, 197304)
    assert months_of(found, 2, "g_new") == month_range(197312, 197612)


def test_two_companies_for_one_stock_follow_the_identifier_in_force():
    successor = security(1, ("1969-01-15", "1976-12-31"), ("A", "1969-01-15", "1972-03-09"), ("B", "1972-03-10", "1976-12-31"))
    found = link([successor], [company("g_a", "A"), company("g_b", "B")])
    # March 1972 ends under the new identifier.
    assert months_of(found, 1, "g_a") == month_range(197001, 197202)
    assert months_of(found, 1, "g_b") == month_range(197203, 197612)
    assert len(found.dropped) == 0


def test_two_companies_with_the_same_identifier_are_both_dropped_and_counted():
    found = link([simple(1, "A")], [company("g_a", "A"), company("g_b", "A", 1972, 1976)])
    assert months_of(found, 1, "g_a") == month_range(197001, 197211)
    assert found.wide().loc[197212:, 1].isna().all()
    assert link_diagnostics(found).by_year["stock_months_ambiguous"].to_dict() == {
        1970: 0, 1971: 0, 1972: 1, 1973: 12, 1974: 12, 1975: 12, 1976: 12,
    }  # fmt: skip


def moved_identifier(second_record):
    """Stock 1 gives up identifier A in 1971; stock 2 has it from 1973."""
    return [
        security(1, ("1969-01-15", "1976-12-31"), ("A", "1969-01-15", "1971-12-31"), ("B", "1972-01-01", "1976-12-31")),
        security(2, ("1973-01-02", "1976-12-31"), ("A", "1973-01-02", "1974-12-31"), (second_record, "1975-01-01", "1976-12-31")),
    ]


def test_two_stocks_for_one_company_follow_the_identifier_in_force():
    found = link(moved_identifier("A"), [company("g1", "A")])
    assert months_of(found, 1, "g1") == month_range(197001, 197212)
    assert months_of(found, 2, "g1") == month_range(197301, 197612)


def test_two_stocks_for_one_company_with_neither_in_force_are_both_dropped():
    found = link(moved_identifier("C"), [company("g1", "A")])
    assert months_of(found, 2, "g1") == month_range(197301, 197412)
    assert found.wide().loc[197501:].isna().all(axis=None)


def test_a_competing_stock_counts_even_when_it_was_not_asked_for():
    found = link(moved_identifier("A"), [company("g1", "A")], permnos=[1])
    assert months_of(found, 1, "g1") == month_range(197001, 197212)


def test_no_stock_month_and_no_company_month_is_linked_twice():
    table = link(moved_identifier("A"), [company("g1", "A"), company("g2", "B")]).table
    assert not table.duplicated(["permno", "yyyymm"]).any()
    assert not table.duplicated(["gvkey", "yyyymm"]).any()


def test_the_link_up_to_a_month_does_not_depend_on_later_accounts():
    securities = moved_identifier("A")
    accounts = pd.concat([company("g1", "A"), company("g2", "B", 1970, 1976)])
    full = link(securities, [accounts]).wide()
    for cut in (197106, 197301, 197512):
        part = link(securities, [accounts[accounts["datadate"].dt.year * 100 + accounts["datadate"].dt.month <= cut]]).wide()
        pd.testing.assert_frame_equal(part.loc[:cut], full.loc[:cut])


def test_company_periods_use_the_latest_identifier_and_tidy_it():
    accounts = pd.concat([company("g1", "A", 1970, 1971), company("g1", "b", 1972, 1972), company("g2", "C", 1970, 1970)])
    accounts["cusip"] = " " + accounts["cusip"]
    periods = company_periods(accounts)
    assert set(zip(periods["gvkey"], periods["cusip8"], strict=True)) == {("g1", "B" * 8), ("g2", "C" * 8)}
    assert len(periods) == 4


def test_company_periods_add_quarters_when_given():
    quarters = company("g1", "A", 1973, 1973).drop(columns="cusip")
    periods = company_periods(company("g1", "A", 1970, 1970), quarters)
    assert sorted(periods["month"] // 12) == [1970, 1973]
    assert set(periods["cusip8"]) == {"A" * 8}


def test_an_identifier_of_the_wrong_length_is_never_matched_and_is_counted():
    short = company("g1", "A").assign(cusip="A" * 7)
    blank = company("g2", "B").assign(cusip=None)
    found = link([simple(1, "A")], [short, blank, company("g3", "C")])
    assert found.wide().isna().all(axis=None)
    report = link_diagnostics(found)
    assert (report.companies, report.companies_without_identifier, report.companies_never_linked) == (3, 2, 3)


def test_diagnostics_are_counts_and_shares_only():
    found = link([simple(987654, "A"), simple(987655, "B", "1976-07-01")], [company("g1", "A")])
    by_year = link_diagnostics(found).by_year
    assert by_year.loc[1976].to_dict() == {
        "stocks_listed": 2, "stocks_linked": 1, "share_of_stocks_linked": 0.5,
        "stock_months_listed": 18, "stock_months_linked": 12, "share_of_stock_months_linked": pytest.approx(12 / 18),
        "stock_months_ambiguous": 0, "company_months_refused_tier_2": 0,
        "stocks_linked_tier_1": 1, "stocks_linked_tier_2": 0, "stock_months_linked_tier_1": 12, "stock_months_linked_tier_2": 0,
    }  # fmt: skip
    text = link_diagnostics(found).by_year.to_csv() + repr(link_diagnostics(found))
    assert "9876" not in text and "g1" not in text and "AAAA" not in text


def test_months_must_be_an_unbroken_run():
    with pytest.raises(ValueError, match="unbroken"):
        link([simple(1, "A")], [company("g1", "A")], months=[197001, 197003])
