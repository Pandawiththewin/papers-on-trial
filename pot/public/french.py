"""Ken French's files: zip archives with one text file, which holds one table or several under each other.

In the comma-separated files a table has a title line, then a line that starts with a comma and names the
columns, then one line per date. Returns are in percent, and -99.99 or -999 stands for "missing". The country
archive holds one text file per country, with columns set apart by blanks.
"""

import io
import re
import zipfile
from collections.abc import Callable
from pathlib import PurePosixPath

import pandas as pd

from pot.public.layout import LayoutError, Section, dated, from_percent

MAX_BYTES = 200_000_000  # unpacked
CSV_ROW = re.compile(r"\s*([0-9]{4}|[0-9]{6}|[0-9]{8})\s*,")
TEXT_ROW = re.compile(r"\s*([0-9]{4}|[0-9]{6})(\s+-?[0-9.]+)+\s*")
VALUE_WEIGHTED = re.compile(r"value[- ]weight(ed)?\b.*\breturns\b", re.IGNORECASE)


def unzip(data: bytes) -> dict[str, str]:
    """The text files of an archive, read in memory. Nothing is written to the disk."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = [item for item in archive.infolist() if not item.is_dir()]
            if sum(item.file_size for item in files) > MAX_BYTES:
                raise LayoutError("the archive is too large")
            return {item.filename: archive.read(item).decode("latin-1") for item in files}
    except zipfile.BadZipFile:
        raise LayoutError("the file is not a zip archive") from None


def _numbers(rows: list[list[str]], where: str) -> list[list[float]]:
    try:
        return [[float(value) for value in row] for row in rows]
    except ValueError:
        raise LayoutError(f"{where}: something in the columns is not a number") from None


def _table(title: str, columns: list[str], rows: list[list[str]]) -> Section:
    where = title or "first table"
    if len(set(columns)) != len(columns) or not all(columns):
        raise LayoutError(f"{where}: a column has no name, or two have the same")
    if any(len(row) != len(columns) + 1 for row in rows):
        raise LayoutError(f"{where}: a line has more or fewer values than there are columns")
    dates, _ = dated([row[0] for row in rows], where)
    return Section(title, pd.DataFrame(_numbers([row[1:] for row in rows], where), index=dates, columns=columns))


def csv_sections(text: str) -> list[Section]:
    """Every table of a comma-separated file, with its numbers as they stand in the file."""
    found, title, columns, rows, blank = [], "", None, [], True

    def close():
        nonlocal columns, rows
        if columns is not None and rows:
            found.append(_table(title, columns, rows))
        columns, rows = None, []

    for line in text.splitlines():
        if CSV_ROW.match(line):
            if columns is None:
                raise LayoutError("numbers stand where no line names the columns")
            rows.append([part.strip() for part in line.rstrip().rstrip(",").split(",")])
            continue
        if rows:
            close()
            title, blank = "", True
        if line.lstrip().startswith(","):
            columns = [name.strip() for name in line.strip().rstrip(",").split(",")[1:]]
        elif line.strip():  # a title may run over several lines
            title, columns = line.strip() if blank else f"{title} {line.strip()}", None
        blank = not line.strip()
    close()
    if not found:
        raise LayoutError("no table was found")
    return found


def kind_of(section: Section) -> str:
    """daily, monthly or annual, from the distance between the dates."""
    days = section.table.index.to_series().diff().dt.days.median()
    return "daily" if not days > 20 else "monthly" if days < 100 else "annual"


def _one(sections: list[Section], what: str) -> Section:
    if len(sections) != 1:
        raise LayoutError(f"{what}: {len(sections)} such tables, not one")
    return sections[0]


def _only_text(data: bytes) -> str:
    files = unzip(data)
    if len(files) != 1:
        raise LayoutError(f"the archive holds {len(files)} files, not one")
    return next(iter(files.values()))


def factors(frequency: str) -> Callable[[dict[str, bytes]], dict[str, Section]]:
    """A file of factors: its one daily or monthly table, which must hold the market and the bill rate."""

    def parse(files: dict[str, bytes]) -> dict[str, Section]:
        (data,) = files.values()
        section = _one([s for s in csv_sections(_only_text(data)) if kind_of(s) == frequency], f"{frequency} factors")
        absent = {"Mkt-RF", "RF"} - set(section.table.columns)
        if absent:
            raise LayoutError(f"no column {', '.join(sorted(absent))}")
        return {"factors": Section(section.name, from_percent(section.table, "factors"))}

    return parse


def portfolios(frequency: str, columns: int) -> Callable[[dict[str, bytes]], dict[str, Section]]:
    """A file of portfolios: its table of value-weighted returns, which must have this many columns."""

    def parse(files: dict[str, bytes]) -> dict[str, Section]:
        (data,) = files.values()
        wanted = [s for s in csv_sections(_only_text(data)) if kind_of(s) == frequency and VALUE_WEIGHTED.search(s.name)]
        section = _one(wanted, f"value-weighted {frequency} returns")
        if len(section.table.columns) != columns:
            raise LayoutError(f"{len(section.table.columns)} portfolios, not {columns}")
        return {"value weighted": Section(section.name, from_percent(section.table, "value weighted"))}

    return parse


def book_to_market(files: dict[str, bytes]) -> dict[str, Section]:
    """The monthly tables of book-to-market ratios in a file of portfolios. Ratios are not percent."""
    (data,) = files.values()
    found = {}
    for section in csv_sections(_only_text(data)):
        if kind_of(section) == "monthly" and re.search(r"BE(_FY\S*)?\s*/\s*ME", section.name):
            table = section.table.mask(section.table.isin((-99.99, -999.0)))
            found[f"ratio {len(found) + 1}"] = Section(section.name, table)
    if not found:
        raise LayoutError("no monthly table of book-to-market ratios")
    return found


# ---- countries ----


def _text_sections(text: str, where: str) -> list[tuple[list[str], list[list[str]]]]:
    """The tables of a country's file: the lines of words above each, and its lines of numbers."""
    found, heading, rows = [], [], []
    for line in text.splitlines():
        if TEXT_ROW.fullmatch(line):
            rows.append(line.split())
        elif line.strip():
            if rows:
                found.append((heading, rows))
                heading, rows = [], []
            heading.append(line.strip())
    if rows:
        found.append((heading, rows))
    if not found:
        raise LayoutError(f"{where}: no table was found")
    return found


def countries(files: dict[str, bytes]) -> dict[str, Section]:
    """The dollar return of each country's whole market, by the name of its file: one table for all countries.

    Each file has tables in dollars and in local money, and each of these for firms with all four ratios and for
    every firm with a book-to-market ratio. The second one in dollars is the wider market, and is the one taken.
    """
    (data,) = files.values()
    columns, heading_taken = {}, ""
    for name, text in unzip(data).items():
        country = PurePosixPath(name).stem
        wanted = []
        for heading, rows in _text_sections(text, country):
            words = " ".join(heading)
            if len(rows[0][0]) == 6 and VALUE_WEIGHTED.search(words) and re.search(r"dollar", words, re.IGNORECASE):
                wanted.append((heading, rows))
        wide = [item for item in wanted if re.search(r"\bnot\b|\bno\b", " ".join(item[0]), re.IGNORECASE)]
        if len(wide) != 1:
            raise LayoutError(f"{country}: {len(wide)} monthly tables in dollars for every firm, not one")
        heading, rows = wide[0]
        if not heading[-1].split()[0].lower().startswith("m"):
            raise LayoutError(f"{country}: the first column is not the market")
        dates, _ = dated([row[0] for row in rows], country)
        values = [row[0] for row in _numbers([row[1:2] for row in rows], country)]
        columns[country] = pd.Series(values, index=dates)
        heading_taken = " | ".join(heading)
    table = pd.DataFrame(columns).sort_index()
    return {"dollar market returns": Section(heading_taken, from_percent(table, "countries"))}
