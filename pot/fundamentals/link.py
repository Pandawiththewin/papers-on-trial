# Built and tested on made-up data. Not part of version 1.
"""The link between stocks and companies, by identifier (design spec, section 9).

A company's identifier (Compustat keeps only the latest one) is matched to
ANY identifier a stock ever had. The match is then used only

- in months inside that stock's own first and last date, and
- while the company reports: one of its periods ended in the last
  accounts_window_months months. This looks back only, and it keeps a dead
  company, or one that does not exist yet, from competing for a stock.

Several matches in one month. Where a stock matches several companies, or a
company several stocks, the match whose identifier is the stock's identifier
in force at the end of that month wins. If there is no such match, or more
than one, all of them are dropped for that month and counted. Prices, sizes,
returns and accounting values are never looked at.

That is tier 1, the full identifier. Tier 2 is off unless asked for. It
uses the six-character issuer part, under the same date rules, for a company
that tier 1 did not match in that month. It links only if exactly one stock
that ever had the issuer part is alive in the month, exactly one reporting
company has it, and that stock had no tier 1 match either. Stocks and
companies that tier 1 linked still count as having the issuer part. All else
stays unlinked and is counted. Tier 2 never changes what tier 1 did, and never
reopens a month that tier 1 found ambiguous.

Known hindsight, which no rule here removes: a company's identifier is
today's, so a stock is linked before the identifier existed.
"""

from dataclasses import dataclass

import pandas as pd

from pot.data.months import month_index, month_range
from pot.fundamentals.calendar import month_numbers, one_row_per_month, to_yyyymm
from pot.fundamentals import leaving
from pot.fundamentals.filters import standard_history
from pot.fundamentals.rules import TIER_ORDERS, FundamentalsRules

ISSUER_LENGTH = 6


@dataclass(frozen=True)
class Link:
    """table has one row per linked stock-month: permno, yyyymm, gvkey, tier.

    It starts accounts_window_months before the first month asked for, so
    that the timing step can see which stock a company had at the end of an
    earlier period.
    """

    table: pd.DataFrame
    months: list[int]
    permnos: list[int]
    dropped: pd.DataFrame  # permno, yyyymm: a tier 1 match existed, but it was ambiguous
    refused: pd.DataFrame  # gvkey, yyyymm: tier 2 found a stock with the issuer part, but the company stays unlinked
    listed: pd.DataFrame  # permno, yyyymm: inside the stock's own dates
    companies: int
    companies_without_identifier: int

    def wide(self) -> pd.DataFrame:
        """The company id of every stock in every month; missing where there is none."""
        table = self.table.pivot(index="yyyymm", columns="permno", values="gvkey")
        return table.reindex(index=self.months, columns=self.permnos)


@dataclass(frozen=True)
class LinkDiagnostics:
    """Exact counts and shares, for use inside the locked area. Only for_release() may leave it."""

    companies: int
    companies_without_identifier: int
    companies_never_linked: int
    by_year: pd.DataFrame

    def for_release(self) -> dict:
        """Bands and rounded shares. Years with fewer than 20 listed or linked stocks are left out and counted."""
        totals = ("companies", "companies_without_identifier", "companies_never_linked")
        return {name: leaving.band(getattr(self, name)) for name in totals} | leaving.years(
            self.by_year, ["stocks_listed", "stocks_linked"]
        )


def _identifier(column: pd.Series, length: int) -> pd.Series:
    """Upper case, first eight characters; missing unless the text has the expected length."""
    text = column.astype("string").str.strip().str.upper()
    return text.where(text.str.len() == length).str[:8]


def company_periods(annual: pd.DataFrame, quarterly: pd.DataFrame | None = None) -> pd.DataFrame:
    """One row per company and month in which one of its periods ended: gvkey, cusip8, month (a month number).

    The identifier is the one on the company's latest row that has any.
    Quarters are optional; the quarterly table need not have an identifier.
    """
    tables = [annual] if quarterly is None else [annual, quarterly]
    rows = pd.concat([table.reindex(columns=["gvkey", "datadate", "cusip"]) for table in tables], ignore_index=True)
    latest = rows.dropna(subset="cusip").sort_values("datadate", kind="stable").drop_duplicates("gvkey", keep="last")
    identifiers = _identifier(latest.set_index("gvkey")["cusip"], length=9)
    periods = pd.DataFrame({"gvkey": rows["gvkey"], "month": month_numbers(rows["datadate"]).astype("int64")}).drop_duplicates()
    return periods.assign(cusip8=periods["gvkey"].map(identifiers).astype("string")).reset_index(drop=True)


def _reporting_spans(periods: pd.DataFrame, window: int) -> pd.DataFrame:
    """Unbroken runs of months in which a company had a period end at most window months before."""
    rows = periods.sort_values(["gvkey", "month"])
    new_run = rows["month"] - rows.groupby("gvkey")["month"].shift() > window + 1
    runs = rows.groupby(["gvkey", new_run.cumsum().rename("run")], as_index=False).agg(
        cusip8=("cusip8", "first"), span_first=("month", "min"), span_last=("month", "max")
    )
    runs = runs.assign(span_last=runs["span_last"] + window, issuer=runs["cusip8"].str[:ISSUER_LENGTH])
    return runs.drop(columns="run").dropna(subset="cusip8")


def _records(history: pd.DataFrame) -> pd.DataFrame:
    """Each security record with its months in force: from its first month until the next record's first month."""
    rows = history.sort_values(["permno", "secinfostartdt"], kind="stable")
    first = month_numbers(rows["secinfostartdt"])
    cusip8 = _identifier(rows["cusip"], length=8)
    following = first.groupby(rows["permno"]).shift(-1)
    return pd.DataFrame(
        {
            "permno": rows["permno"],
            "cusip8": cusip8,
            "issuer": cusip8.str[:ISSUER_LENGTH],
            "force_first": first,
            "force_last": month_numbers(rows["secinfoenddt"]).clip(upper=following.sub(1).fillna(10**9)).astype("int64"),
            "life_first": month_numbers(rows["securitybegdt"]),
            "life_last": month_numbers(rows["securityenddt"]),
        }
    ).reset_index(drop=True)


def _matches(records: pd.DataFrame, spans: pd.DataFrame, key: str, first: int, last: int) -> pd.DataFrame:
    """Every stock, company and month in which both are live and share the key: permno, gvkey, month and the key."""
    pairs = records.dropna(subset=key)[["permno", key, "life_first", "life_last"]].drop_duplicates()
    pairs = pairs.merge(spans[["gvkey", key, "span_first", "span_last"]], on=key)
    pairs["first"] = pairs[["life_first", "span_first"]].max(axis=1).clip(lower=first)
    pairs["last"] = pairs[["life_last", "span_last"]].min(axis=1).clip(upper=last)
    return one_row_per_month(pairs, "first", "last")[["permno", "gvkey", key, "month"]]


def _contains(table: pd.DataFrame, rows: pd.DataFrame, columns: list[str]) -> pd.Series:
    """True for each of the rows whose values in the columns are also in the table."""
    return pd.Series(pd.MultiIndex.from_frame(rows[columns]).isin(pd.MultiIndex.from_frame(table[columns])), index=rows.index)


def _settled(matches: pd.DataFrame, side: str) -> pd.Series:
    """True where a match is the only one of its stock (or company) that month, or the only one in force."""
    groups = matches.groupby([side, "month"])["in_force"]
    return (groups.transform("size") == 1) | (matches["in_force"] & (groups.transform("sum") == 1))


def _tier_1(records: pd.DataFrame, spans: pd.DataFrame, first: int, last: int) -> tuple[pd.DataFrame, pd.Series]:
    """All matches by full identifier, and which of them are kept."""
    matches = _matches(records, spans, "cusip8", first, last)
    known = records[records["cusip8"].isin(set(matches["cusip8"]))].reset_index(drop=True)
    in_force = one_row_per_month(known, "force_first", "force_last")[["permno", "cusip8", "month"]].drop_duplicates()
    matches = matches.merge(in_force.assign(in_force=True), on=["permno", "cusip8", "month"], how="left")
    matches["in_force"] = matches["in_force"].notna()
    return matches, _settled(matches, "permno") & _settled(matches, "gvkey")


def _tier_2(records: pd.DataFrame, spans: pd.DataFrame, first: int, last: int, tier_1: pd.DataFrame) -> tuple[pd.DataFrame, pd.Series]:
    """All matches by issuer part, and which of them are kept. tier_1: every full match, kept or not."""
    matches = _matches(records, spans, "issuer", first, last)
    only_pair = matches.groupby(["issuer", "month"])["permno"].transform("size") == 1  # one stock times one company
    untouched = ~_contains(tier_1, matches, ["permno", "month"]) & ~_contains(tier_1, matches, ["gvkey", "month"])
    kept = only_pair & untouched
    # A stock that changed issuer can be wanted through both parts.
    return matches, kept & (kept.groupby([matches["permno"], matches["month"]]).transform("sum") == 1)


def build_link(
    history: pd.DataFrame, periods: pd.DataFrame, months, permnos, rules: FundamentalsRules, tiers: tuple[int, ...] = (1,)
) -> Link:
    """Link stocks to companies in every month asked for.

    history: the raw security history. periods: from company_periods.
    months and permnos: the rows and columns of the monthly panel, for
    example view.months and the columns of view.wide("mthret").
    tiers: (1,) or (1, 2). Which one a real run uses is not a free choice;
    see pot.fundamentals.validate.choose_link.
    """
    if tuple(tiers) not in TIER_ORDERS:
        raise ValueError("tiers must be (1,) or (1, 2)")
    months, permnos = [int(month) for month in months], [int(permno) for permno in permnos]
    if not months or months != month_range(months[0], months[-1]):
        raise ValueError("months must be an unbroken run of months")
    first, last = month_index(months[0]) - rules.accounts_window_months, month_index(months[-1])
    records = _records(standard_history(history))
    lives = records[["permno", "life_first", "life_last"]].drop_duplicates()

    spans = _reporting_spans(periods, rules.accounts_window_months)
    matches, kept = _tier_1(records, spans, first, last)
    linked = [matches[kept].assign(tier=1)]
    refused = matches.iloc[:0]
    if 2 in tiers:
        by_issuer, kept_2 = _tier_2(records, spans, first, last, matches)
        linked.append(by_issuer[kept_2].assign(tier=2))
        left = by_issuer[by_issuer["permno"].isin(permnos)]
        refused = left[~_contains(pd.concat(linked), left, ["gvkey", "month"])].drop_duplicates(["gvkey", "month"])

    def asked(rows: pd.DataFrame, columns: list[str]) -> pd.DataFrame:
        rows = rows[rows["permno"].isin(permnos)]
        return rows.assign(yyyymm=to_yyyymm(rows["month"]))[columns]

    table = asked(pd.concat(linked), ["permno", "yyyymm", "gvkey", "tier"]).sort_values(["permno", "yyyymm"], ignore_index=True)
    matched = asked(matches, ["permno", "yyyymm"]).drop_duplicates(ignore_index=True)
    lives = lives[lives["permno"].isin(permnos)].reset_index(drop=True)
    lives = lives.assign(life_first=lives["life_first"].clip(lower=month_index(months[0])), life_last=lives["life_last"].clip(upper=last))
    listed = one_row_per_month(lives, "life_first", "life_last")
    identifiers = periods.drop_duplicates("gvkey")["cusip8"]
    return Link(
        table=table,
        months=months,
        permnos=permnos,
        dropped=matched[~_contains(table, matched, ["permno", "yyyymm"])].reset_index(drop=True),
        refused=asked(refused, ["gvkey", "yyyymm"]).reset_index(drop=True),
        listed=listed[["permno"]].assign(yyyymm=to_yyyymm(listed["month"])),
        companies=len(identifiers),
        companies_without_identifier=int(identifiers.isna().sum()),
    )


def link_diagnostics(link: Link) -> LinkDiagnostics:
    """Totals over the companies, and counts of the asked stocks by calendar year."""

    def by_year(rows: pd.DataFrame, column: str = "permno"):
        rows = rows[rows["yyyymm"] >= link.months[0]]
        return rows.groupby(rows["yyyymm"] // 100)[column]

    tiers = {number: by_year(link.table[link.table["tier"] == number]) for number in (1, 2)}

    years = range(link.months[0] // 100, link.months[-1] // 100 + 1)
    counts = pd.DataFrame(
        {
            "stocks_listed": by_year(link.listed).nunique(),
            "stocks_linked": by_year(link.table).nunique(),
            "stock_months_listed": by_year(link.listed).size(),
            "stock_months_linked": by_year(link.table).size(),
            "stock_months_ambiguous": by_year(link.dropped).size(),
            "company_months_refused_tier_2": by_year(link.refused, "gvkey").size(),
            **{f"stocks_linked_tier_{number}": rows.nunique() for number, rows in tiers.items()},
            **{f"stock_months_linked_tier_{number}": rows.size() for number, rows in tiers.items()},
        },
        index=pd.Index(years, name="year"),
    )
    counts = counts.fillna(0).astype("int64")
    counts.insert(2, "share_of_stocks_linked", counts["stocks_linked"] / counts["stocks_listed"])
    counts.insert(5, "share_of_stock_months_linked", counts["stock_months_linked"] / counts["stock_months_listed"])
    return LinkDiagnostics(
        companies=link.companies,
        companies_without_identifier=link.companies_without_identifier,
        companies_never_linked=link.companies - link.table.loc[link.table["yyyymm"] >= link.months[0], "gvkey"].nunique(),
        by_year=counts,
    )
