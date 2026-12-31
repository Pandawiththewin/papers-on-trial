"""Look for licensed-looking content in ordinary folders.

A second net, not the main control. It finds marked drill data reliably, and
CUSIPs, tables of stock rows and data files usually. It cannot tell a stock
number or a short ticker from any other number or word, and it does not look
inside compressed files. It reports rule names and counts, never content. A file name can
hold a value as well, so what is printed identifies a file by a hash unless the owner asks.
"""

import hashlib
import os
import re
from dataclasses import dataclass
from pathlib import Path

from pot.synth.canary import CANARY_WORD, Marks

# Folders that are never published: version control, installed packages, and the build
# agents' own checkouts under .claude (each is scanned from inside itself). All are git-ignored.
SKIP_FOLDERS = {".git", ".venv", "venv", "env", "node_modules", ".claude"}
DATA_SUFFIXES = (
    ".parquet", ".feather", ".arrow", ".sas7bdat", ".xpt", ".dta", ".sav", ".dbf", ".h5", ".hdf5", ".rds", ".rdata",
    ".npz", ".npy", ".pkl", ".pickle", ".db", ".sqlite", ".zip", ".gz", ".7z", ".bz2", ".xz", ".zst", ".tar", ".xls",
    ".xlsx", ".vhd", ".vhdx",
)  # fmt: skip
DATA_STARTS = (b"PAR1", b"ARROW1", b"PK\x03\x04", b"\x1f\x8b", b"7z\xbc\xaf", b"\x89HDF", b"SQLite format 3", b"\x93NUMPY")
MAX_BYTES = 50_000_000
HEADER = re.compile(
    r"(?<![a-z0-9_])(permno|permco|gvkey|cusip|ncusip|hdrcusip|ticker|tic|conm|comnam|issuernm|securitynm|cik)(?![a-z0-9_])",
    re.IGNORECASE,
)
NUMBER = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:e[+-]?[0-9]+)?%?", re.IGNORECASE)
DATE = re.compile(r"[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?|(?:19|20)[0-9]{4}(?:[0-9]{2})?|[0-9]{2}/[0-9]{2}/[0-9]{4}")
STOCK_NUMBER = re.compile(r"[1-9][0-9]{4}")
CUSIP = re.compile(r"(?<![0-9A-Za-z])[0-9]{3}[0-9A-Z]{5}[0-9](?![0-9A-Za-z])")
PRINTED_TABLE = re.compile(r"\[\s*[0-9]+\s+rows\s+x\s+[0-9]+\s+columns\s*\]", re.IGNORECASE)


@dataclass(frozen=True, order=True)
class Finding:
    path: str
    rule: str
    count: int


def describe_line(number: int, what: str, count: int, path: str, show_names: bool) -> str:
    """One printed line about a file. path is relative; it is shown as a short hash unless names are asked for."""
    mark = hashlib.sha256(path.encode("utf-8", "surrogatepass")).hexdigest()[:8]
    return f"{number}: {what} ({count}) path {mark}" + (f" {path}" if show_names else "")


def is_cusip(text: str) -> bool:
    """The standard check digit of a nine-character CUSIP."""
    total = 0
    for position, letter in enumerate(text[:8]):
        value = int(letter, 36) * (2 if position % 2 else 1)
        total += value // 10 + value % 10
    return (10 - total % 10) % 10 == int(text[8])


def _fields(line: str) -> list[str]:
    line = line.strip().strip("|")
    for separator in ("\t", ",", "|"):
        if separator in line:
            return [field.strip().strip('"') for field in line.split(separator) if field.strip()]
    return line.split()


def text_rules(text: str) -> dict[str, int]:
    """Rule name to number of hits, for text that looks like licensed rows."""
    hits = {"printed-table": len(PRINTED_TABLE.findall(text))}
    candidates = set(CUSIP.findall(text))
    valid = sum(is_cusip(candidate) for candidate in candidates)
    # Real CUSIPs always pass the check digit; other nine-character words pass one time in ten.
    hits["cusips"] = valid if valid >= 3 and valid >= 0.8 * len(candidates) else 0
    header_width = rows = stock_rows = 0
    for line in text.splitlines():
        fields = _fields(line)
        numbers = sum(NUMBER.fullmatch(field) is not None for field in fields)
        if len(fields) < 3 or numbers < 2:
            if line.strip("|:- \t"):  # the ruler under a Markdown header does not end the table; other text does
                header_width = len(fields) if len(fields) >= 3 and HEADER.search(line) else 0
            continue
        # A row has as many fields as its header, or one more when pandas prints the row number.
        rows += header_width > 0 and len(fields) - header_width in (0, 1)
        dates = [field for field in fields if DATE.fullmatch(field)]
        stock_rows += bool(dates) and any(STOCK_NUMBER.fullmatch(field) for field in fields)
    hits["rows-under-an-identifier-header"] = rows if rows >= 2 else 0
    hits["rows-with-a-stock-number-and-a-date"] = stock_rows if stock_rows >= 3 else 0
    return {rule: count for rule, count in hits.items() if count}


def scan_file(path, name: str, marks: Marks | None = None, canaries_only: bool = False) -> list[Finding]:
    path = Path(path)
    try:
        if path.stat().st_size > MAX_BYTES:
            return [Finding(name, "too-large-to-scan", 1)]
        data = path.read_bytes()
    except OSError:
        return [Finding(name, "unreadable", 1)]
    text = data.decode("latin-1")
    hits = {"canary": 0}
    if marks is None or not canaries_only:
        hits["canary"] = text.upper().count(CANARY_WORD)
    if marks is not None:  # one drill's marks are on every value, so old mentions of the word need not count
        hits["canary"] += len(marks.pattern().findall(text)) + len(marks.pattern().findall(name))
    if not canaries_only:
        hits["data-file"] = int(path.suffix.lower() in DATA_SUFFIXES or data.startswith(DATA_STARTS))
        if b"\x00" not in data:
            hits |= text_rules(text)
    return [Finding(name, rule, count) for rule, count in hits.items() if count]


def scan_tree(root, marks: Marks | None = None, canaries_only: bool = False) -> list[Finding]:
    """Findings in every file below a folder, except version control and installed packages."""
    root = Path(root)
    if not root.is_dir():
        raise NotADirectoryError("the folder to scan does not exist")
    found = []
    for folder, subfolders, files in os.walk(root):
        subfolders[:] = sorted(name for name in subfolders if name not in SKIP_FOLDERS)
        for file in sorted(files):
            path = Path(folder) / file
            found += scan_file(path, path.relative_to(root).as_posix(), marks, canaries_only)
    return found
