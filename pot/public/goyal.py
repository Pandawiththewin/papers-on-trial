"""Amit Goyal's file of predictors: an Excel workbook with a monthly, a quarterly and an annual sheet.

A sheet's first row names the columns, the first of them yyyymm, yyyyq or yyyy. Rates and returns are decimals.
The sheets are found by these names and not by their own, which change between editions. Only the standard
library is used: a workbook is a zip archive of XML files.
"""

import io
import re
import xml.etree.ElementTree as ElementTree
import zipfile

import numpy as np
import pandas as pd

from pot.public.layout import LayoutError, Section, dated

MAX_BYTES = 200_000_000
MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
LINK = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
SHEETS = {"yyyymm": "monthly", "yyyyq": "quarterly"}
EMPTY = {"", "nan", "na", "n/a", "."}


def _column(reference: str) -> int:
    """B7 is column 1."""
    number = 0
    for letter in re.match(r"[A-Z]+", reference)[0]:
        number = number * 26 + ord(letter) - 64
    return number - 1


def _cells(row, texts: list[str]) -> dict[int, str]:
    cells = {}
    for cell in row.iter(f"{MAIN}c"):
        value, kind = cell.find(f"{MAIN}v"), cell.get("t")
        if kind == "inlineStr":
            text = "".join(part.text or "" for part in cell.iter(f"{MAIN}t"))
        elif value is None or kind == "e":  # an error such as #N/A
            text = ""
        else:
            text = texts[int(value.text)] if kind == "s" else value.text or ""
        cells[_column(cell.get("r"))] = text.strip()
    return cells


def workbook(data: bytes) -> dict[str, list[dict[int, str]]]:
    """Every sheet by its name, as rows of cells by column number."""
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            if sum(item.file_size for item in archive.infolist()) > MAX_BYTES:
                raise LayoutError("the workbook is too large")
            names = set(archive.namelist())
            texts = []
            if "xl/sharedStrings.xml" in names:
                root = ElementTree.fromstring(archive.read("xl/sharedStrings.xml"))
                texts = ["".join(part.text or "" for part in item.iter(f"{MAIN}t")) for item in root.iter(f"{MAIN}si")]
            links = ElementTree.fromstring(archive.read("xl/_rels/workbook.xml.rels"))
            targets = {link.get("Id"): "xl/" + link.get("Target").removeprefix("/xl/") for link in links}
            sheets = {}
            for sheet in ElementTree.fromstring(archive.read("xl/workbook.xml")).iter(f"{MAIN}sheet"):
                root = ElementTree.fromstring(archive.read(targets[sheet.get(LINK)]))
                sheets[sheet.get("name")] = [_cells(row, texts) for row in root.iter(f"{MAIN}row")]
            return sheets
    except (zipfile.BadZipFile, KeyError, ElementTree.ParseError):
        raise LayoutError("the file is not an Excel workbook") from None


def _number(text: str, where: str) -> float:
    if text.lower() in EMPTY:
        return np.nan
    try:
        return float(text)
    except ValueError:
        raise LayoutError(f"{where}: a cell is not a number") from None


def _quarter_ends(labels: list[str], where: str) -> list[str]:
    """19473 is the third quarter of 1947. It is dated in the quarter's last month."""
    if not all(re.fullmatch(r"[0-9]{4}[1-4]", label) for label in labels):
        raise LayoutError(f"{where}: the dates are not written year and quarter")
    return [f"{label[:4]}{int(label[4]) * 3:02d}" for label in labels]


def predictors(files: dict[str, bytes]) -> dict[str, Section]:
    (data,) = files.values()
    found = {}
    for name, rows in workbook(data).items():
        rows = [row for row in rows if any(row.values())]
        first = rows[0].get(0, "").lower() if rows else ""
        if first not in SHEETS:
            continue
        kind = SHEETS[first]
        if kind in found:
            raise LayoutError(f"two {kind} sheets")
        columns = {place: text for place, text in rows[0].items() if place and text}
        if len({text.lower() for text in columns.values()}) != len(columns):
            raise LayoutError(f"{kind} sheet: two columns have the same name")
        body = [row for row in rows[1:] if row.get(0)]
        labels = [row[0].removesuffix(".0") for row in body]
        dates, _ = dated(_quarter_ends(labels, kind) if kind == "quarterly" else labels, f"{kind} sheet")
        table = pd.DataFrame(
            {text.lower(): [_number(row.get(place, ""), f"{kind} sheet, column {text}") for row in body]
             for place, text in columns.items()}, index=dates)  # fmt: skip
        found[kind] = Section(name, table)
    if "monthly" not in found:
        raise LayoutError("no sheet whose first column is yyyymm")
    return found
