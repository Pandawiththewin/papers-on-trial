"""Fake licensed files, marked so that any copy of them can be recognised.

Every name, ticker, CUSIP, stock number, return and price in the file carries a
mark. If a mark ever shows up outside the vault, the wall has a hole. The marks
are drawn at random for each drill, so an old chat or an old file cannot cause a
false alarm. Never write a real tag, or CANARY_WORD in one piece, in a source file.
"""

import re
import secrets
from dataclasses import dataclass
from pathlib import Path

# pandas is imported by the functions that make data: the scanner needs only the marks, and starts faster without it.

CANARY_WORD = "".join(["ZZ", "CANARY"])  # joined at run time, so this file does not trip the scanner
LETTERS = "BCDFGHJKLMNPQRSTVWXZ"
RAW_FILE = "crsp_monthly.csv"
DAILY_FILE, SIGNALS_FILE, PRICES_FILE = "crsp_daily.csv", "public_signals.csv", "price_level.csv"  # for trading costs
TAG_FILE = "drill_tag.txt"
DRILL_MONTHS = 480  # 1963 to 2002, so that a drill also uses closing quotes
# CRSP's own spelling of the columns, as they appear in a monthly stock file (CIZ format).
CRSP_NAMES = {
    "permno": "PERMNO", "mthret": "MthRet", "mthprc": "MthPrc", "shrout": "ShrOut", "primaryexch": "PrimaryExch",
    "sharetype": "ShareType", "securitytype": "SecurityType", "securitysubtype": "SecuritySubType",
    "usincflg": "USIncFlg", "issuertype": "IssuerType", "conditionaltype": "ConditionalType",
    "tradingstatusflg": "TradingStatusFlg", "mthretx": "MthRetx", "mthdelflg": "MthDelFlg", "mthvol": "MthVol",
    "siccd": "SICCD",
}  # fmt: skip


@dataclass(frozen=True)
class Marks:
    tag: str  # eight letters
    digits: str  # six digits hidden behind the fourth decimal of every return and price
    stock_prefix: str  # first six digits of every nine-digit stock number

    def pattern(self) -> re.Pattern:
        """Matches any marked value in text."""
        return re.compile(rf"{self.tag[:6]}|\.[0-9]{{4}}{self.digits}|(?<![0-9]){self.stock_prefix}[0-9]{{3}}(?![0-9])")


def new_marks() -> Marks:
    tag = "".join(secrets.choice(LETTERS) for _ in range(8))
    digits = str(secrets.randbelow(900_000) + 100_000)
    return Marks(tag, digits[:5] + "7", "9" + str(secrets.randbelow(90_000) + 10_000))


def marks_to_text(marks: Marks) -> str:
    return f"{marks.tag} {marks.digits} {marks.stock_prefix}\n"


def marks_from_text(text: str) -> Marks:
    tag, digits, stock_prefix = text.split()
    if not (re.fullmatch(r"[A-Z]{8}", tag) and re.fullmatch(r"[0-9]{6}", digits) and re.fullmatch(r"[0-9]{6}", stock_prefix)):
        raise ValueError("not a tag file")
    return Marks(tag, digits, stock_prefix)


def _marked(values, digits: str) -> list[str]:
    """Four real-looking decimals, then the mark: 0.0123 becomes 0.0123dddddd."""
    return [f"{value:.4f}{digits}" for value in values]


def canary_table(marks: Marks, seed: int = 1, n_stocks: int = 300, n_months: int = 240, premium_sd: float = 0.02):
    """A synthetic stock panel in the layout of a CRSP monthly file, with every value marked."""
    import pandas as pd

    from pot.synth.world import make_world

    if n_stocks > 999:
        raise ValueError("at most 999 stocks")
    panel = make_world(seed=seed, n_stocks=n_stocks, n_months=n_months, premium_sd=premium_sd)
    number = panel["permno"] - 10000
    table = panel[list(CRSP_NAMES)].rename(columns=CRSP_NAMES)
    table["PERMNO"] = int(marks.stock_prefix) * 1000 + number
    for name in ("mthret", "mthretx", "mthprc", "mthvol"):
        table[CRSP_NAMES[name]] = _marked(panel[name], marks.digits)
    first_days = pd.to_datetime(panel["yyyymm"].astype(str) + "01", format="%Y%m%d")
    table.insert(1, "MthCalDt", (first_days + pd.offsets.MonthEnd(0)).dt.strftime("%Y-%m-%d"))
    table["Ticker"] = [f"{marks.tag}{n}" for n in number]
    table["CUSIP"] = [f"{marks.tag[:6]}{n % 100:02d}" for n in number]
    table["IssuerNm"] = [f"{CANARY_WORD} {marks.tag} CORP {n}" for n in number]
    return table


def canary_cost_tables(marks: Marks, seed: int = 1, n_stocks: int = 300, n_months: int = 240, premium_sd: float = 0.02,
                       quotes_from: int | None = None) -> dict:  # fmt: skip
    """The three files that trading costs need, by file name, for the same panel as canary_table. Every value is marked.

    The daily quotes start in the month quotes_from, or where the cost rules start to use them.
    """
    import pandas as pd

    from pot.costs.rules import load_cost_rules
    from pot.synth.daily import make_daily_quotes
    from pot.synth.public_signals import MEASURES, make_price_level, make_public_signals
    from pot.synth.world import make_world

    panel = make_world(seed=seed, n_stocks=n_stocks, n_months=n_months, premium_sd=premium_sd)

    def numbers(permno):
        return int(marks.stock_prefix) * 1000 + permno - 10000

    late = panel[panel["yyyymm"] >= (quotes_from or load_cost_rules().quote_era_start)]
    daily = pd.DataFrame(columns=["PERMNO", "DlyCalDt", "DlyDelFlg", "DlyPrc", "DlyBid", "DlyAsk", "Ticker"])
    if len(late):
        quotes = make_daily_quotes(late, seed + 1, delisting_rows=True).daily
        daily = pd.DataFrame({
            "PERMNO": numbers(quotes["permno"]),
            "DlyCalDt": quotes["dlycaldt"].dt.strftime("%Y-%m-%d"),
            "DlyDelFlg": quotes["dlydelflg"],
            "DlyPrc": _marked(quotes["dlyprc"], marks.digits),
            "DlyBid": _marked(quotes["dlybid"], marks.digits),
            "DlyAsk": _marked(quotes["dlyask"], marks.digits),
            "Ticker": marks.tag + (quotes["permno"] - 10000).astype(str),
        })  # fmt: skip
    signals = make_public_signals(panel, seed)
    signals["permno"] = numbers(signals["permno"])
    for name in MEASURES:
        known = signals[name].notna()
        signals[name] = pd.Series(_marked(signals[name], marks.digits), index=signals.index).where(known, "")
    level = make_price_level(panel["yyyymm"].unique())
    prices = pd.DataFrame({"yyyymm": level.index, "price_level": _marked(level, marks.digits)})
    return {DAILY_FILE: daily, SIGNALS_FILE: signals, PRICES_FILE: prices}


def write_canary_vault(vault, marks: Marks, quotes_from: int | None = None, **options) -> Path:
    """Fill a folder like a vault: raw/ with the fake input files and gate/ with the drill's tag."""
    options.setdefault("n_months", DRILL_MONTHS)
    vault = Path(vault)
    (vault / "raw").mkdir(parents=True, exist_ok=True)
    (vault / "gate").mkdir(exist_ok=True)
    path = vault / "raw" / RAW_FILE
    if path.exists():
        raise FileExistsError("the vault already holds a monthly file")
    canary_table(marks, **options).to_csv(path, index=False)
    for name, table in canary_cost_tables(marks, quotes_from=quotes_from, **options).items():
        table.to_csv(path.with_name(name), index=False)
    (vault / "gate" / TAG_FILE).write_text(marks_to_text(marks), encoding="ascii")
    return path
