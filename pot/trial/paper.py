"""Load and check a case's paper.yaml: the record of which copy of the paper was read.

The format is the one in docs/roles/librarian.md.
"""

import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import yaml

from pot.trial.spec import SpecError, exactly, filled_text, one_of

PAPER = "paper.yaml"
FIELDS = ("paper_id", "citation", "copy")
COPY_FIELDS = ("version", "source", "url", "fetched", "supplied_by", "pages", "sha256")
SOURCES = ("publisher", "author's page", "institution", "NBER", "SSRN", "working-paper series")
SUPPLIERS = ("librarian", "owner")
VERSION = re.compile(r"published|(working paper|later reprint), .*(?<![0-9])[0-9]{4}(?![0-9]).*")
URL = re.compile(r"https?://[^\s/]+\S*")
SHA256 = re.compile(r"[0-9a-fA-F]{64}")


@dataclass(frozen=True)
class Copy:
    """The file that was read."""

    version: str  # published; or working paper or later reprint, with its date
    source: str
    url: str
    fetched: date
    supplied_by: str
    pages: int
    sha256: str
    note: str


@dataclass(frozen=True)
class Paper:
    paper_id: str
    citation: str
    copy: Copy


def copy_version(value, name: str) -> str:
    """Which version of a paper a file is. targets.yaml uses the same words."""
    if not isinstance(value, str) or not VERSION.fullmatch(value):
        raise SpecError(f'{name} must be "published", or "working paper, " or "later reprint, " and a date with a four-digit year')
    return value


def _matching(value, pattern: re.Pattern, name: str, wanted: str) -> str:
    if not isinstance(value, str) or not pattern.fullmatch(value):
        raise SpecError(f"{name} must be {wanted}")
    return value


def _copy(raw) -> Copy:
    exactly(raw, COPY_FIELDS, "copy", optional=("note",))
    if type(raw["fetched"]) is not date:
        raise SpecError("fetched of the copy must be a date such as 2027-01-31, without quotes")
    if type(raw["pages"]) is not int or raw["pages"] < 1:
        raise SpecError("pages of the copy must be a whole number above 0")
    note = "" if raw.get("note") is None else raw["note"]
    if not isinstance(note, str):
        raise SpecError("note of the copy must be a text")
    return Copy(
        version=copy_version(raw["version"], "version of the copy"),
        source=one_of(raw["source"], SOURCES, "source of the copy"),
        url=_matching(raw["url"], URL, "url of the copy", "a web address that begins with https:// or http://"),
        fetched=raw["fetched"],
        supplied_by=one_of(raw["supplied_by"], SUPPLIERS, "supplied_by of the copy"),
        pages=raw["pages"],
        sha256=_matching(raw["sha256"], SHA256, "sha256 of the copy", "64 digits out of 0 to 9 and a to f"),
        note=note,
    )


def load_paper(path, paper_id: str) -> Paper:
    """paper_id: the one in the case's spec.yaml, or the name of the folder while there is no spec yet."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    exactly(raw, FIELDS, "paper")
    if str(raw["paper_id"]) != paper_id:
        raise SpecError(f"paper_id is {raw['paper_id']}, but the spec has {paper_id}")
    return Paper(paper_id=paper_id, citation=filled_text(raw["citation"], "citation"), copy=_copy(raw["copy"]))
