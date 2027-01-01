"""DEVIATIONS.md: the changes made to frozen files after the freeze. Entries are only ever added.

The record beside the frozen files keeps the hash of each entry and of the
files it names, as they were when the entry was recorded.
"""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from pot.protocol.freeze_set import MISSING, ProtocolError, hash_or_missing, is_plain_path, read_text, read_yaml, text_hash

DEVIATIONS = "DEVIATIONS.md"
RECORD = "protocol/deviations_record.yaml"
RECORD_NOTE = (
    "# Written by python -m pot verify-protocol --record: the SHA-256 of each entry in DEVIATIONS.md\n"
    "# and of the files it names, when it was recorded. Do not edit.\n"
)
FIELDS = ("Date", "Files", "What changed", "Why", "Sealed run before this")
RECORD_COMMAND = "python -m pot verify-protocol --record"


@dataclass(frozen=True)
class Deviations:
    rules_sha256: str  # of the text above the first entry
    entries: dict[int, str]  # the hash of each entry, by number
    files: dict[int, tuple[str, ...]]  # the files each entry names


def is_date(text) -> bool:
    if not isinstance(text, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
        return False
    try:
        date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _entry_files(number: int, text: str) -> tuple[str, ...]:
    """Check one entry's form and return the files it names."""
    values = {}
    for field in FIELDS:
        found = re.findall(rf"^- {field}:(.*(?:\n(?!- |#).*)*)", text, re.MULTILINE)
        if len(found) != 1 or not found[0].strip():
            raise ProtocolError(f'{DEVIATIONS}: entry {number} must have one filled line "- {field}:"')
        values[field] = found[0].strip()
    if not is_date(values["Date"]):
        raise ProtocolError(f"{DEVIATIONS}: the date of entry {number} must be written year-month-day")
    if not re.match(r"(yes|no)\b", values["Sealed run before this"], re.IGNORECASE):
        raise ProtocolError(f"{DEVIATIONS}: entry {number} must say yes or no to a sealed run before it")
    files = tuple(re.findall(r"`([^`]*)`", values["Files"]))
    if not files or not all(is_plain_path(file) and not file.endswith("/") for file in files):
        raise ProtocolError(f"{DEVIATIONS}: entry {number} must name its files between backquotes, by their full paths")
    return files


def read_deviations(root) -> Deviations:
    path = Path(root) / DEVIATIONS
    if not path.is_file():
        raise ProtocolError(f"{DEVIATIONS} does not exist")
    try:
        top, *parts = re.split(r"^(?=## )", read_text(path), flags=re.MULTILINE)
    except UnicodeDecodeError:
        raise ProtocolError(f"{DEVIATIONS} is not plain text") from None
    entries, files = {}, {}
    for number, part in enumerate(parts, start=1):
        if not re.match(rf"## {number}\. \S", part):
            raise ProtocolError(f'{DEVIATIONS}: the heading of entry {number} must start with "## {number}. "')
        entries[number], files[number] = text_hash(part.rstrip()), _entry_files(number, part)
    return Deviations(text_hash(top.rstrip()), entries, files)


def read_record(root) -> dict[int, dict]:
    """By entry number: sha256, the hash of the entry, and files, the hash of each file it names."""
    if not (Path(root) / RECORD).is_file():
        return {}
    raw = read_yaml(root, RECORD)
    good = isinstance(raw, dict) and list(raw) == list(range(1, len(raw) + 1)) and all(
        isinstance(row, dict) and set(row) == {"sha256", "files"} and isinstance(row["files"], dict) for row in raw.values()
    )
    if not good:
        raise ProtocolError(f"{RECORD} is damaged: it must hold every entry in order, with its hash and its files")
    return raw


def altered_entries(now: Deviations, rules_sha256: str, known: dict[int, str]) -> list[str]:
    """What was changed or removed since the hashes in known were taken."""
    problems = [] if now.rules_sha256 == rules_sha256 else [f"{DEVIATIONS}: the text above the first entry changed since the freeze"]
    for number, sha256 in known.items():
        if number not in now.entries:
            problems.append(f"{DEVIATIONS}: entry {number} was removed")
        elif now.entries[number] != sha256:
            problems.append(f"{DEVIATIONS}: entry {number} was altered")
    return problems


def write_record(root, now: Deviations, record: dict[int, dict], frozen_files) -> list[int]:
    """Add the entries that are not in the record yet. Returns their numbers."""
    new = [number for number in now.entries if number not in record]
    for number in new:
        files = {file: hash_or_missing(root, file) for file in now.files[number]}
        unknown = [file for file, sha256 in files.items() if sha256 == MISSING and file not in frozen_files]
        if unknown:
            raise ProtocolError(f"{DEVIATIONS}: entry {number} names {unknown[0]}, which does not exist and was never frozen")
        record = {**record, number: {"sha256": now.entries[number], "files": files}}
    if new:
        text = RECORD_NOTE + yaml.safe_dump(record, sort_keys=False)
        (Path(root) / RECORD).write_text(text, encoding="utf-8", newline="\n")
    return new
