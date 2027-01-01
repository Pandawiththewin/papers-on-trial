"""Load and check a case's targets.yaml: the numbers the paper itself reports.

The format is the one in docs/roles/reader.md. The coder never sees this file.
"""

import re
from dataclasses import dataclass
from pathlib import Path

import yaml

from pot.trial.spec import SpecError, entries, exactly, filled_text, is_number, one_of, page_source

FIELDS = ("paper_id", "version_read", "evidence", "primary", "claims")
CLAIM_FIELDS = ("id", "text", "source", "sample", "value", "unit", "t_statistic", "matches_spec", "note")
EVIDENCE = ("portfolio", "regression", "event_study")
UNITS = ("monthly_return", "annual_return", "slope")
MATCHES = ("exact", "close", "no")
LARGEST_RETURN = {"monthly_return": 0.5, "annual_return": 6.0}  # above this in size, it is a percent by mistake
VERSION = re.compile(r"published|working paper, .*[0-9]{4}.*")
MONTH = re.compile(r"[1-9][0-9]{3}(0[1-9]|1[0-2])")


@dataclass(frozen=True)
class Claim:
    """One number of the paper."""

    id: str
    text: str
    source: str
    start: int  # yyyymm, the first and the last month the number covers
    end: int
    value: float  # a decimal, never a percent
    unit: str
    t_statistic: float | None  # None when the paper gives none
    matches_spec: str  # exact, close or no
    note: str


@dataclass(frozen=True)
class Targets:
    paper_id: str
    version_read: str
    evidence: str
    primary: Claim  # the claim a rebuild is compared with
    claims: tuple[Claim, ...]


def _month(value, name: str) -> int:
    if type(value) is not int or not MONTH.fullmatch(str(value)):
        raise SpecError(f"{name} must be a month written as yyyymm")
    return value


def _value(row: dict, where: str) -> float:
    value, unit = row["value"], one_of(row["unit"], UNITS, f"unit of {where}")
    if not is_number(value):
        raise SpecError(f"value of {where} must be a number, without quotes or a percent sign")
    if abs(value) > LARGEST_RETURN.get(unit, abs(value)):
        raise SpecError(f"value of {where} is too large for a decimal: it looks like a percent")
    return float(value)


def _claim(row: dict, where: str) -> Claim:
    exactly(row["sample"], ("start", "end"), f"sample of {where}")
    start = _month(row["sample"]["start"], f"sample start of {where}")
    end = _month(row["sample"]["end"], f"sample end of {where}")
    if start > end:
        raise SpecError(f"sample of {where} ends before it starts")
    t_statistic = row["t_statistic"]
    if t_statistic is not None and not is_number(t_statistic):
        raise SpecError(f"t_statistic of {where} must be a number, or null when the paper gives none")
    # YAML reads the bare word no as false.
    matches = "no" if row["matches_spec"] is False else row["matches_spec"]
    note = "" if row["note"] is None else row["note"]
    if not isinstance(note, str):
        raise SpecError(f"note of {where} must be a text")
    return Claim(
        id=row["id"],
        text=filled_text(row["text"], f"text of {where}"),
        source=page_source(row["source"], f"source of {where}"),
        start=start,
        end=end,
        value=_value(row, where),
        unit=row["unit"],
        t_statistic=None if t_statistic is None else float(t_statistic),
        matches_spec=one_of(matches, MATCHES, f"matches_spec of {where}"),
        note=note,
    )


def load_targets(path, paper_id: str) -> Targets:
    """paper_id: the one in the case's spec.yaml. The two files must belong together."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    exactly(raw, FIELDS, "targets")
    if str(raw["paper_id"]) != paper_id:
        raise SpecError(f"paper_id is {raw['paper_id']}, but the spec has {paper_id}")
    if not isinstance(raw["version_read"], str) or not VERSION.fullmatch(raw["version_read"]):
        raise SpecError('version_read must be "published" or "working paper, " and its date')
    claims = tuple(_claim(row, where) for row, where in entries(raw["claims"], "claims", "claim", "T", CLAIM_FIELDS))
    primary = next((claim for claim in claims if claim.id == raw["primary"]), None)
    if primary is None:
        raise SpecError("claims must hold at least one" if not claims else "primary must be the id of a claim")
    if primary.matches_spec != "exact" and not primary.note.strip():
        raise SpecError(f"note of claim {primary.id} must explain why the primary claim is {primary.matches_spec}, not exact")
    return Targets(
        paper_id=paper_id,
        version_read=raw["version_read"],
        evidence=one_of(raw["evidence"], EVIDENCE, "evidence"),
        primary=primary,
        claims=claims,
    )
