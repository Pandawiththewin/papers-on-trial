"""Made-up files in the layouts of the providers. Every number in them comes from a random generator."""

import io
import zipfile
from xml.sax.saxutils import escape

import numpy as np
import pandas as pd

from pot.public.sources import SOURCES
from pot.public.store import keep
from pot.synth.market import trading_calendar

START, END = 1960, 2026  # past the last month the project uses


def zipped(**files: str) -> bytes:
    """Members are given as name_ending=text."""
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w") as archive:
        for name, text in files.items():
            archive.writestr(name.replace("__", "."), text)
    return memory.getvalue()


def csv_table(title: str, columns, dates, values) -> str:
    lines = ([title] if title else []) + ["," + ",".join(columns)]
    lines += [f"{date}," + ",".join(f"{value:8.2f}" for value in row) for date, row in zip(dates, values)]
    return "\n".join(lines) + "\n"


def months(start=START, end=END) -> pd.DatetimeIndex:
    return pd.date_range(f"{start}-01-31", f"{end}-12-31", freq="ME")


def days(start=START, end=END) -> pd.DatetimeIndex:
    return trading_calendar(start, end)


def draws(seed: int, rows: int, columns: int, size: float, mean: float = 0.0) -> np.ndarray:
    return np.random.default_rng(seed).normal(mean, size, (rows, columns)).round(2)


def _yearly(columns, start=START, end=END) -> str:
    years = range(start, end)
    return csv_table(" Annual Factors: January-December ", columns, years, draws(99, len(years), len(columns), 15.0))


def factor_file(frequency: str, dates=None, market=None) -> bytes:
    """market: excess returns of the market in percent, in place of the random ones."""
    columns = ["Mkt-RF", "SMB", "HML", "RF"]
    daily = frequency == "daily"
    dates = (days() if daily else months()) if dates is None else dates
    values = draws(1 if daily else 2, len(dates), 4, 0.9 if daily else 4.2, 0.03 if daily else 0.6)
    values[:, 3] = 0.01 if daily else 0.3
    if market is not None:
        values[:, 0] = market
    text = "This file was created using made-up numbers.\nThe 1-month TBill rate data are made up.\n\n"
    text += csv_table("", columns, dates.strftime("%Y%m%d" if daily else "%Y%m"), values) + "\n"
    if not daily:
        text += _yearly(columns)
    return zipped(factors__csv=text + "\nCopyright made up\n")


def portfolio_file(frequency: str, columns: list[str], seed: int) -> bytes:
    daily = frequency == "daily"
    dates, word = (days(), "Daily") if daily else (months(), "Monthly")
    stamps = dates.strftime("%Y%m%d" if daily else "%Y%m")
    size = 1.2 if daily else 5.0
    text = "This file was created using made-up numbers.\nMissing data are indicated by -99.99 or -999.\n\n"
    weighted = draws(seed, len(dates), len(columns), size, 0.05 if daily else 0.9)
    text += csv_table(f"  Average Value Weighted Returns -- {word}", columns, stamps, weighted) + "\n\n"
    text += csv_table(f"  Average Equal Weighted Returns -- {word}", columns, stamps, draws(seed + 1, len(dates), len(columns), size)) + "\n\n"
    if not daily:
        years = range(START, END)
        text += csv_table("  Average Value Weighted Returns -- Annual", columns, years, draws(seed + 2, len(years), len(columns), 15.0)) + "\n\n"
        text += csv_table("  Number of Firms in Portfolios", columns, stamps, np.full((len(dates), len(columns)), 50.0)) + "\n\n"
    return zipped(portfolios__CSV=text + "\nCopyright made up\n")


DECILES = ["Lo PRIOR", *(f"PRIOR {n}" for n in range(2, 10)), "Hi PRIOR"]
COUNTRIES = {"Sweden": 1975, "Austrlia": 1975, "Ireland": 1991}
RATIOS = "           ---B/M---     ---E/P---\n"


def country_text(seed: int, start: int) -> str:
    dates = months(start).strftime("%Y%m")
    text = ""
    for number, title in enumerate(("Value-Weight Dollar Returns:      All 4 Data Items Reqd", "Value-Weight Dollar Returns:      Not Reqd",
                                    "Value-Weight Local Returns:       All 4 Data Items Reqd", "Value-Weight Local Returns:       Not Reqd")):  # fmt: skip
        values = draws(seed * 10 + number, len(dates), 3, 5.0, 0.8)
        text += f"\n {title}\n{RATIOS}       Mkt     High     Low\n"
        text += "".join(f"{date} " + " ".join(f"{value:8.2f}" for value in row) + "\n" for date, row in zip(dates, values))
    return text


def country_file() -> bytes:
    return zipped(**{f"{name}__Dat": country_text(number, start) for number, (name, start) in enumerate(COUNTRIES.items(), start=1)})


def _letters(number: int) -> str:
    text = ""
    number += 1
    while number:
        number, rest = divmod(number - 1, 26)
        text = chr(65 + rest) + text
    return text


def workbook(sheets: dict[str, list[list]]) -> bytes:
    """A small Excel workbook. Words go into the shared list, as Excel writes them; None is an absent cell."""
    words: list[str] = []
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    pages, entries, links = {}, "", ""
    for number, (name, rows) in enumerate(sheets.items(), start=1):
        body = ""
        for r, row in enumerate(rows, start=1):
            cells = ""
            for c, value in enumerate(row):
                if value is None:
                    continue
                if isinstance(value, str):
                    if value not in words:
                        words.append(value)
                    cells += f'<c r="{_letters(c)}{r}" t="s"><v>{words.index(value)}</v></c>'
                else:
                    cells += f'<c r="{_letters(c)}{r}"><v>{value!r}</v></c>'
            body += f'<row r="{r}">{cells}</row>'
        pages[f"xl/worksheets/sheet{number}.xml"] = f"<worksheet {main}><sheetData>{body}</sheetData></worksheet>"
        entries += f'<sheet name="{escape(name)}" sheetId="{number}" r:id="rId{number}"/>'
        links += f'<Relationship Id="rId{number}" Type="t" Target="worksheets/sheet{number}.xml"/>'
    related = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    packed = "http://schemas.openxmlformats.org/package/2006/relationships"
    pages["xl/workbook.xml"] = f'<workbook {main} xmlns:r="{related}"><sheets>{entries}</sheets></workbook>'
    pages["xl/_rels/workbook.xml.rels"] = f'<Relationships xmlns="{packed}">{links}</Relationships>'
    pages["xl/sharedStrings.xml"] = f"<sst {main}>" + "".join(f"<si><t>{escape(word)}</t></si>" for word in words) + "</sst>"
    return zipped(**pages)


GOYAL_COLUMNS = ["Index", "D12", "E12", "b/m", "tbl", "AAA", "BAA", "lty", "ntis", "Rfree", "infl", "ltr", "corpr", "svar", "CRSP_SPvw", "CRSP_SPvwx"]


def goyal_file(extra: tuple[str, ...] = ()) -> bytes:
    columns = [*GOYAL_COLUMNS, *extra]
    dates = months(END - 66, END - 1)
    values = draws(7, len(dates), len(columns), 2.0, 0.3) / 100
    monthly = [["yyyymm", *columns]] + [[int(date.strftime("%Y%m")), *map(float, row)] for date, row in zip(dates, values)]
    monthly[1][4] = "NaN"  # the first book-to-market value
    quarters = [int(f"{year}{quarter}") for year in range(1960, END) for quarter in range(1, 5)]
    quarterly = [["yyyyq", "Index", "ik"]] + [[q, 100.0, 0.03 + n / 1e5] for n, q in enumerate(quarters)]
    return workbook({"Monthly": monthly, "Quarterly": quarterly, "Annual": [["yyyy", "Index"], [1960, 1.0]]})


def old_fed_page(year: int, headings: list[str] | None = None) -> bytes:
    headings = headings or [f"{month} 20-21 Meeting - {year}" for month in
                            ("January", "March", "May", "June", "July", "September", "October", "December")]  # fmt: skip
    body = "".join(f'<div class="panel"><div class="panel-heading"><h5>{heading}</h5></div><p>Minutes (PDF)</p></div>' for heading in headings)
    return f"<html><body><h3>FOMC Historical Materials: {year}</h3>{body}</body></html>".encode()


def fed_calendar(years=range(2021, 2028), rows=None) -> bytes:
    rows = rows or [(month, "20-21*") for month in ("January", "March", "May", "June", "July", "September", "October", "December")]
    text = ""
    for year in years:
        text += f'<div class="panel panel-default"><div class="panel-heading"><h4><a id="1">{year} FOMC Meetings</a></h4></div>'
        for month, dates in rows:
            text += '<div class="row fomc-meeting"><div class="fomc-meeting__month col-xs-5"><strong>' + month + "</strong></div>"
            text += f'<div class="fomc-meeting__date col-xs-4">{dates}</div></div>'
        text += "</div>"
    return f"<html><body>{text}</body></html>".encode()


def release_page(year: int, rows=None) -> bytes:
    names = ("Employment Situation", "Producer Price Index", "Consumer Price Index")
    if rows is None:
        rows = []
        for month in range(1, 13):
            before = pd.Timestamp(year, month, 1) - pd.Timedelta(days=1)
            for place, name in enumerate(names):
                day = pd.Timestamp(year, month, 5 + 5 * place)
                day += pd.Timedelta(days=max(0, 7 - day.weekday()) if day.weekday() > 4 else 0)
                rows.append((f"{day:%A, %B %d, %Y}", "08:30 AM", f"<strong>{name}</strong> for {before:%B %Y}"))
                rows.append((f"{day:%A, %B %d, %Y}", "10:00 AM", f"<strong>Some Other Report</strong> for {before:%B %Y}"))
    body = "".join("<tr>" + "".join(f"<td>{cell}</td>" for cell in row) + "</tr>" for row in rows)
    return f"<html><body><table><tr><th>Date</th><th>Time</th><th>Release</th></tr>{body}</table></body></html>".encode()


def made_up(source: str) -> dict[str, bytes]:
    """Every file of a source, by its name."""
    files = [file for file, _ in SOURCES[source].files]
    if source == "fed_meetings":
        return {file: fed_calendar() if file == "fomccalendars.htm" else old_fed_page(int(file[14:18])) for file in files}
    if source == "bls_releases":
        return {file: release_page(int(file[8:12])) for file in files}
    one = {
        "french_monthly": lambda: factor_file("monthly"),
        "french_daily": lambda: factor_file("daily"),
        "french_developed_daily": lambda: factor_file("daily", days(1991)),
        "french_momentum_monthly": lambda: portfolio_file("monthly", DECILES, 20),
        "french_momentum_daily": lambda: portfolio_file("daily", DECILES, 30),
        "french_industries_30": lambda: portfolio_file("monthly", [f"I{n}" for n in range(30)], 40),
        "french_industries_38": lambda: portfolio_file("monthly", [f"I{n}" for n in range(38)], 50),
        "french_industries_49": lambda: portfolio_file("monthly", [f"I{n}" for n in range(49)], 60),
        "french_countries": country_file,
        "goyal": goyal_file,
        "goyal_all": lambda: goyal_file(("wtexas",)),
    }[source]()
    return {files[0]: one}


def practice_folder(folder, *sources: str):
    """The files of these sources, kept as practice files."""
    for source in sources:
        for file, data in made_up(source).items():
            keep(folder, source, file, "made up", data, practice=True)
    return folder
