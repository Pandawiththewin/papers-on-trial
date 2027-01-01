"""Seeded made-up accounting tables and security histories that fit a panel from pot.synth.world.

Real column names, made-up everything else. Every awkward case is off unless
asked for, and changes only the stocks it is planted in.
"""

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from pot.data.months import month_index

ANNUAL_ITEMS = ("at", "lt", "seq", "ceq", "pstk", "pstkl", "pstkrv", "txditc", "ib")
QUARTERLY_ITEMS = ("atq", "ltq", "ceqq", "ibq")
STANDARD = {"consol": "C", "popsrc": "D", "datafmt": "STD", "indfmt": "INDL"}
# One changed flag each; the currency column has another name in each table.
SECOND_ROWS = ({"indfmt": "FS"}, {"consol": "P"}, {"popsrc": "I"}, {"datafmt": "SUMM_STD"}, {"currency": "CAD"})
OTHER_YEAR_ENDS = (3, 6, 9, 1)
YEARS_BEFORE_LISTING = 2
# The share of an extra item's values that are missing, zero and negative. Real tables have all three.
MISSING, ZERO, NEGATIVE = 0.06, 0.05, 0.05
LONG_LIFE = 120  # months a stock must live to carry a planted case

CASES = (
    "identifier_change",  # the stock's identifier changes; the company has the new one
    "share_classes",  # two stocks of one company; the company has the first one's identifier
    "identifier_reuse",  # an identifier one stock gave up is given to a later stock
    "no_match",  # the company's identifier belongs to no stock
    "duplicate_rows",  # second rows that the standard filters must remove
    "restated",  # a second row with restated values
    "mixed_year_ends",  # half of the other companies do not end their year in December
    "changed_year_end",  # from December to March, with a short year between
    "missing_announcement",  # every second quarter has no announcement date
    "late_accounts",  # accounts start five years after the stock
    "stopped_accounts",  # accounts stop half way, the stock trades on
    "successor_company",  # a new company takes over the stock, with a new identifier
)


@dataclass(frozen=True)
class Accounts:
    annual: pd.DataFrame
    quarterly: pd.DataFrame
    history: pd.DataFrame
    planted: dict[str, tuple[int, ...]]  # case to the stocks it was planted in


@dataclass
class _Company:
    gvkey: str
    identifier: str
    year_ends: list[int]  # month numbers
    gaps_in_announcements: bool = False
    second_rows: bool = False
    restated: bool = False


@dataclass
class _Stock:
    permno: int
    first: int  # month numbers
    last: int
    identifiers: list[str]
    permco: int
    changes: list[int] = field(default_factory=list)  # first month of each record after the first
    companies: list[_Company] = field(default_factory=list)

    @property
    def middle(self) -> int:
        """A January near the middle of the stock's life."""
        return (self.first + self.last) // 24 * 12


def company_id(permno: int) -> str:
    """The made-up company that goes with a stock."""
    return f"{800_000 + permno:06d}"


def _identifier(number: int, series: str = "Q", issue: str = "10") -> str:
    return f"{number:05d}{series}{issue}"


def _with_check_digit(identifier: str) -> str:
    total = 0
    for position, letter in enumerate(identifier):
        value = int(letter, 36) * (1 + position % 2)
        total += value // 10 + value % 10
    return identifier + str(-total % 10)


def _year_ends(first: int, last: int, month: int = 12) -> list[int]:
    """Year ends in the given calendar month, from month number first to last."""
    start = first + (month - 1 - first) % 12
    return list(range(start, last + 1, 12))


def _plain_stock(permno: int, first: int, last: int) -> _Stock:
    stock = _Stock(permno, first, last, [_identifier(permno)], permco=permno)
    if permno % 3 == 0:  # a second record with nothing new in the identifier, as real histories have
        stock.identifiers *= 2
        stock.changes = [stock.middle]
    ends = _year_ends(first - 12 * YEARS_BEFORE_LISTING, last)
    stock.companies = [_Company(company_id(permno), _identifier(permno), ends)]
    return stock


def _new_identifier(stock: _Stock, month: int, new: str) -> None:
    stock.identifiers = [stock.identifiers[0], new]
    stock.changes = [month]


def _plant(case: str, free: list[_Stock]) -> list[_Stock]:
    """Change the first free stocks to show the case. free holds long-lived stocks, oldest listing first."""
    needed = 2 if case in ("share_classes", "identifier_reuse") else 1
    if len(free) < needed + 1:
        raise ValueError(f"too few long-lived stocks to plant {case}")
    stock = free.pop(0)
    company = stock.companies[0]
    if case == "identifier_change":
        new = _identifier(stock.permno, "R")
        _new_identifier(stock, stock.middle, new)
        company.identifier = new
    elif case == "share_classes":
        second = free.pop(0)
        second.identifiers = [_identifier(stock.permno, issue="20")] * len(second.identifiers)
        second.permco, second.companies = stock.permco, []
        return [stock, second]
    elif case == "identifier_reuse":
        later = free.pop()  # the latest listing
        given_up = stock.first + 3
        if later.first <= given_up:
            raise ValueError(f"no stock is listed late enough to plant {case}")
        old = stock.identifiers[0]
        _new_identifier(stock, given_up, _identifier(stock.permno, "R"))
        company.identifier = stock.identifiers[1]
        later.identifiers = [old] * len(later.identifiers)
        later.companies[0].identifier = old
        later.companies[0].year_ends = _year_ends(later.first, later.last)
        return [stock, later]
    elif case == "no_match":
        company.identifier = _identifier(stock.permno, "X")
    elif case == "duplicate_rows":
        company.second_rows = True
    elif case == "restated":
        company.restated = True
    elif case == "changed_year_end":
        december = [end for end in company.year_ends if end < stock.middle]
        company.year_ends = december + _year_ends(stock.middle, stock.last, month=3)
    elif case == "missing_announcement":
        company.gaps_in_announcements = True
    elif case == "late_accounts":
        company.year_ends = _year_ends(stock.first + 60, stock.last)
    elif case == "stopped_accounts":
        company.year_ends = [end for end in company.year_ends if end < stock.middle]
    elif case == "successor_company":
        new = _identifier(stock.permno, "R")
        _new_identifier(stock, stock.middle, new)
        company.year_ends = [end for end in company.year_ends if end < stock.middle]
        successor = f"{900_000 + stock.permno:06d}"
        stock.companies.append(_Company(successor, new, _year_ends(stock.middle - 24, stock.last)))
    return [stock]


def _month_end(number: int) -> pd.Timestamp:
    return pd.Timestamp(year=number // 12, month=number % 12 + 1, day=1) + pd.offsets.MonthEnd(0)


def _month_start(number: int) -> pd.Timestamp:
    return pd.Timestamp(year=number // 12, month=number % 12 + 1, day=1)


def _fiscal_year(year_end: int) -> int:
    """Compustat's label: a year ending in January to May has the label of the calendar year before."""
    return year_end // 12 - (year_end % 12 < 5)


def _company_rows(company: _Company, rng: np.random.Generator) -> tuple[list[dict], list[dict]]:
    if not company.year_ends:
        return [], []
    quarter_ends = range(company.year_ends[0] - 9, company.year_ends[-1] + 1, 3)
    size = 100.0 * np.exp(np.cumsum(rng.normal(0.02, 0.06, len(quarter_ends))) + rng.normal(0.0, 1.0))
    annual, quarterly = [], []
    for number, (end, total) in enumerate(zip(quarter_ends, size, strict=True)):
        year_end = min(later for later in company.year_ends if later >= end)
        total = round(float(total), 3)
        debt, preferred = round(total * rng.uniform(0.3, 0.7), 3), round(total * rng.uniform(0.0, 0.05), 3)
        income, taxes = round(total * rng.normal(0.01, 0.02), 3), round(total * rng.uniform(0.0, 0.03), 3)
        wait, taxes_blank = int(rng.integers(20, 76)), rng.random() < 0.2
        equity = round(total - debt, 3)
        common = round(equity - preferred, 3)
        date = _month_end(end)
        quarterly.append(
            {
                "gvkey": company.gvkey, "datadate": date, "fyearq": _fiscal_year(year_end), "fqtr": 4 - (year_end - end) // 3,
                "rdq": pd.NaT if company.gaps_in_announcements and number % 2 else date + pd.Timedelta(days=wait),
                **STANDARD, "currency": "USD", "atq": total, "ltq": debt, "ceqq": common, "ibq": income,
            }
        )  # fmt: skip
        if end == year_end:
            annual.append(
                {
                    "gvkey": company.gvkey, "datadate": date, "fyear": _fiscal_year(end), "cusip": _with_check_digit(company.identifier),
                    **STANDARD, "currency": "USD", "at": total, "lt": debt, "seq": equity, "ceq": common, "pstk": preferred,
                    "pstkl": preferred, "pstkrv": preferred, "txditc": np.nan if taxes_blank else taxes, "ib": 4 * income,
                }
            )  # fmt: skip
    return annual, quarterly


def _extra_values(count: int, rng: np.random.Generator) -> list[float]:
    """A series that wanders like a company's sales, with some values missing, zero or negative."""
    size = 50.0 * np.exp(np.cumsum(rng.normal(0.02, 0.1, count)) + rng.normal(0.0, 1.0))
    draw = rng.random(count)
    size[draw < MISSING + ZERO + NEGATIVE] *= -1.0
    size[draw < MISSING + ZERO] = 0.0
    size[draw < MISSING] = np.nan
    return [round(float(value), 3) for value in size]


def _add_items(rows: list[dict], items: tuple[str, ...], table: str, key: list[int]) -> None:
    """Write a series for each item into the company's rows. key: the seed and the numbers of the company.

    Each item has random numbers of its own, drawn from the name of the table
    and of the item, so no other item and no order of asking can change it.
    """
    for item in items:
        rng = np.random.default_rng([*key, *f"{table}.{item}".encode()])
        for row, value in zip(rows, _extra_values(len(rows), rng), strict=True):
            row[item] = value


def _more_rows(company: _Company, rows: list[dict], items: tuple[str, ...]) -> list[dict]:
    """The company's rows, each followed by the second rows planted for it."""
    result = []
    for row in rows:
        result.append(row)
        if company.second_rows:
            wrong = {item: 100.0 * row[item] for item in items}
            result += [row | wrong | change for change in SECOND_ROWS] + [dict(row)]
        if company.restated:
            result.append(row | {item: 1.25 * row[item] for item in items} | {"datafmt": "SUMM_STD"})
    return result


def _history_rows(stock: _Stock) -> list[dict]:
    begins, ends = _month_start(stock.first) + pd.Timedelta(days=14), _month_end(stock.last)
    starts = [begins, *(_month_start(change) + pd.Timedelta(days=9) for change in stock.changes)]
    stops = [*(start - pd.Timedelta(days=1) for start in starts[1:]), ends]
    return [
        {
            "permno": stock.permno, "permco": stock.permco, "secinfostartdt": start, "secinfoenddt": stop,
            "securitybegdt": begins, "securityenddt": ends, "cusip": identifier,
        }
        for start, stop, identifier in zip(starts, stops, stock.identifiers, strict=True)
    ]  # fmt: skip


def make_accounts(panel: pd.DataFrame, seed: int, cases=(), annual_items=(), quarterly_items=()) -> Accounts:
    """Annual accounts, quarterly accounts and a security history for the panel's stocks.

    By default every stock has one company with December year ends, whose
    accounts start two years before the stock is listed. cases: names from
    CASES, each planted in stocks of its own (listed in Accounts.planted).

    annual_items and quarterly_items: what a case declares. An item that is
    not in ANNUAL_ITEMS or QUARTERLY_ITEMS gets a made-up series of its own,
    unrelated to every other item. The built-in items stay as they are.
    """
    cases = tuple(cases)
    if unknown := sorted(set(cases) - set(CASES)):
        raise ValueError(f"unknown cases: {unknown}")
    more_annual = tuple(item for item in annual_items if item not in ANNUAL_ITEMS)
    more_quarterly = tuple(item for item in quarterly_items if item not in QUARTERLY_ITEMS)
    lives = panel.groupby("permno")["yyyymm"].agg(["min", "max"])
    stocks = [_plain_stock(int(row.Index), month_index(row.min), month_index(row.max)) for row in lives.itertuples()]
    free = sorted((stock for stock in stocks if stock.last - stock.first >= LONG_LIFE), key=lambda stock: (stock.first, stock.permno))
    planted = {}
    for case in CASES:  # in this order, so that the order of the request does not matter
        if case in cases and case != "mixed_year_ends":
            planted[case] = tuple(stock.permno for stock in _plant(case, free))
    if "mixed_year_ends" in cases:
        taken = {permno for permnos in planted.values() for permno in permnos}
        mixed = [stock for stock in stocks if stock.permno not in taken][::2]
        for number, stock in enumerate(mixed):
            month = OTHER_YEAR_ENDS[number % len(OTHER_YEAR_ENDS)]
            stock.companies[0].year_ends = _year_ends(stock.first - 12 * YEARS_BEFORE_LISTING, stock.last, month)
        planted["mixed_year_ends"] = tuple(stock.permno for stock in mixed)

    annual, quarterly, history = [], [], []
    for stock in stocks:
        history += _history_rows(stock)
        for number, company in enumerate(stock.companies):
            key = [seed, stock.permno, number]
            years, quarters = _company_rows(company, np.random.default_rng(key))
            _add_items(years, more_annual, "annual", key)
            _add_items(quarters, more_quarterly, "quarterly", key)
            annual += _more_rows(company, years, ANNUAL_ITEMS + more_annual)
            quarterly += _more_rows(company, quarters, QUARTERLY_ITEMS + more_quarterly)
    return Accounts(
        annual=pd.DataFrame(annual).rename(columns={"currency": "curcd"}),
        quarterly=pd.DataFrame(quarterly).rename(columns={"currency": "curcdq"}),
        history=pd.DataFrame(history),
        planted=planted,
    )
