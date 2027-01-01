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
TAG_FILE = "drill_tag.txt"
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


def write_canary_vault(vault, marks: Marks, **options) -> Path:
    """Fill a folder like a vault: raw/ with the fake licensed file and gate/ with the drill's tag."""
    vault = Path(vault)
    (vault / "raw").mkdir(parents=True, exist_ok=True)
    (vault / "gate").mkdir(exist_ok=True)
    path = vault / "raw" / RAW_FILE
    if path.exists():
        raise FileExistsError("the vault already holds a monthly file")
    canary_table(marks, **options).to_csv(path, index=False)
    (vault / "gate" / TAG_FILE).write_text(marks_to_text(marks), encoding="ascii")
    return path
