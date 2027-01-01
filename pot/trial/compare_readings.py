"""Lay two readings of one paper side by side: readings/a and readings/b of a case, written to agreement.yaml.

docs/roles/settling.md describes the step. The comparison says where the two
differ. It never says which of them is right.
"""

import re
from pathlib import Path

import yaml

from pot.data.universe import EXCHANGES
from pot.market.spec import MarketSpec
from pot.trial.check_case import SPEC, file_problem, load_case_spec
from pot.trial.kept import AGREEMENT, DECISIONS, READINGS, TARGETS
from pot.trial.kind import MARKET, STOCK
from pot.trial.spec import CaseSpec
from pot.trial.targets import Claim, Targets, load_targets

READERS = ("a", "b")
NOTE = "# Written by python -m pot compare-readings from readings/a and readings/b. Do not edit: run it again.\n"

# The name of each field in spec.yaml, and where the loaded spec keeps it. The title, the rules and the open points
# are for people: the engine does not act on them.
STOCK_FIELDS = {
    "paper_id": "paper_id",
    "kind": "kind",
    "sample.start_year": "sample_start_year",
    "sample.end_year": "sample_end_year",
    "publication_year": "publication_year",
    "signal.name": "signal_name",
    "signal.sign": "sign",
    "universe.base": "universe",
    "universe.exchanges": "exchanges",
    "universe.exclude_financials": "exclude_financials",
    "universe.min_price": "min_price",
    "accounts.annual.timing": "accounts.timing",
    "accounts.annual.items": "accounts.annual",
    "accounts.quarterly.items": "accounts.quarterly",
    "portfolio.sort": "sort",
    "portfolio.n_quantiles": "n_quantiles",
    "portfolio.breakpoints": "breakpoints",
    "portfolio.long": "long_cut",
    "portfolio.short": "short_cut",
    "portfolio.weighting": "weighting",
    "portfolio.formation_months": "formation_months",
    "portfolio.holding_months": "holding_months",
}
MARKET_FIELDS = {
    "paper_id": "paper_id",
    "kind": "kind",
    "calendar": "calendar",
    "series": "series",
    "events": "events",
    "traded": "traded",
    "benchmark": "benchmark",
    "judged": "judged",
    "sample.start_year": "sample_start_year",
    "sample.end_year": "sample_end_year",
    "publication_year": "publication_year",
    "sign": "sign",
}
ANY_ORDER = ("accounts.annual", "accounts.quarterly", "events", "traded")  # lists of names whose order means nothing

# "p. 12", "pp. 12-13", "pp. 65 to 66" and "p. A-3": the letters before a page number, the page, and the last page of a range.
PAGES = re.compile(r"\bpp?\.\s*([A-Z]{0,3})[-.]?([0-9]+)(?:\s*(?:-|\u2013|to|and)\s*(?:[A-Z]{1,3}[-.]?)?([0-9]+))?")


class ReadingError(ValueError):
    """A file of a reading is missing or refused. The message has one line for each."""


def _kind(spec: CaseSpec | MarketSpec) -> str:
    return MARKET if isinstance(spec, MarketSpec) else STOCK


def _value(spec: CaseSpec | MarketSpec, path: str):
    """One field of a loaded spec in the shape it is written in. None where the spec has nothing there."""
    if path == "kind":
        return _kind(spec)
    value = spec
    for part in path.split("."):
        value = None if value is None else getattr(value, part)
    if value is None or value == ():
        return None
    if path == "exchanges":
        return [name for name in EXCHANGES if name in value]
    if path == "series":
        return {item.name: item.lag for item in sorted(value, key=lambda item: item.name)}
    if path == "benchmark":
        return dict(sorted(value))
    if path in ("long_cut", "short_cut"):
        return dict([value])
    if path in ANY_ORDER:
        return sorted(value)
    return list(value) if isinstance(value, tuple) else value


def engine_fields(spec: CaseSpec | MarketSpec) -> dict:
    """Everything in the spec that the engine acts on, by its name in spec.yaml, with every default filled in."""
    table = MARKET_FIELDS if _kind(spec) == MARKET else STOCK_FIELDS
    return {name: _value(spec, path) for name, path in table.items()}


def _compare_fields(a: CaseSpec | MarketSpec, b: CaseSpec | MarketSpec) -> dict:
    left, right = engine_fields(a), engine_fields(b)
    found = {}
    for name in [*left, *(name for name in right if name not in left)]:
        one = left.get(name) if name in left else f"no such field in a {_kind(a)} case"
        other = right.get(name) if name in right else f"no such field in a {_kind(b)} case"
        found[name] = {"agree": True} if one == other else {"agree": False, "a": one, "b": other}
    return found


def _number(claim: Claim) -> tuple:
    return claim.value, claim.t_statistic, claim.unit, claim.start, claim.end


def _pages(source: str) -> list[tuple[str, int, int]]:
    """The letters, the first and the last page of every reference. "pp. 881-98" counts as its first page."""
    return [(letters, int(first), max(int(first), int(last or first))) for letters, first, last in PAGES.findall(source)]


def _same_page(one: Claim, other: Claim) -> bool:
    """Whether the two sources share a page. Sources that name no page (made-up cases) must be the same text."""
    pages, others = _pages(one.source), _pages(other.source)
    if not pages or not others:
        return one.source == other.source
    return any(
        letters == more_letters and first <= more_last and more_first <= last
        for letters, first, last in pages
        for more_letters, more_first, more_last in others
    )


def _could_conflict(one: Claim, other: Claim) -> bool:
    return (one.unit, one.start, one.end) == (other.unit, other.start, other.end) and _same_page(one, other)


def _take_out_the_same(left: list[Claim], right: list[Claim]) -> int:
    """Remove every number that is in both lists, each matched once and the same page first. Returns how many."""
    before = len(left)
    for alike in (_same_page, lambda one, other: True):
        for claim in list(left):
            partner = next((other for other in right if _number(other) == _number(claim) and alike(claim, other)), None)
            if partner is not None:
                left.remove(claim)
                right.remove(partner)
    return before - len(left)


def _conflicts(left: list[Claim], right: list[Claim]) -> list[tuple[list[Claim], list[Claim]]]:
    """The claims that share a page, a unit and a sample but not the number, taken out of both lists.

    A table often holds several such numbers. Nothing tells which of them
    belong together, so they stay together in one entry.
    """
    groups = []
    for claim in list(left):
        if claim not in left:
            continue  # already in a group
        ours, theirs, grown = [claim], [], True
        while grown:
            size = len(ours) + len(theirs)
            theirs = [other for other in right if any(_could_conflict(one, other) for one in ours)]
            ours = [one for one in left if one is claim or any(_could_conflict(one, other) for other in theirs)]
            grown = len(ours) + len(theirs) > size
        if theirs:
            groups.append((ours, theirs))
            left[:] = [one for one in left if one not in ours]
            right[:] = [other for other in right if other not in theirs]
    return groups


def _ids(claims: list[Claim]) -> list[str]:
    return [claim.id for claim in claims]


def _compare_numbers(a: Targets, b: Targets) -> dict:
    left, right = list(a.claims), list(b.claims)
    same = _take_out_the_same(left, right)
    conflicts = _conflicts(left, right)
    return {
        "claims": {"a": len(a.claims), "b": len(b.claims)},
        "same_in_both": same,
        "in_conflict": len(conflicts),
        "conflicts": [
            {"a": _ids(ours), "b": _ids(theirs), "source_a": [c.source for c in ours], "source_b": [c.source for c in theirs]}
            for ours, theirs in conflicts
        ],
        "only_in_one": {"a": len(left), "b": len(right)},
        "ids_only_in_one": {"a": _ids(left), "b": _ids(right)},
        "same_primary_number": _number(a.primary) == _number(b.primary),
    }


def _load_reading(folder: Path) -> tuple[CaseSpec | MarketSpec | None, Targets | None, list[str]]:
    """The spec and the targets of one reading, and a line for every file that did not load."""
    spec = targets = None
    problems = []

    def refused(file: str, error: Exception) -> None:
        problems.append(f"{READINGS}/{folder.name}/{file}: {file_problem(error, file)}")

    try:
        spec = load_case_spec(folder)
    except Exception as error:
        refused(SPEC, error)
    try:
        if spec is not None or not (folder / TARGETS).is_file():
            targets = load_targets(folder / TARGETS, spec.paper_id if spec else "")
    except Exception as error:
        refused(TARGETS, error)
    try:
        (folder / DECISIONS).read_text(encoding="utf-8")
    except Exception as error:
        refused(DECISIONS, error)
    return spec, targets, problems


def compare_readings(case_dir) -> dict:
    """The comparison, ready to be written. Raises ReadingError when a file of either reading does not load."""
    (spec_a, targets_a, problems), (spec_b, targets_b, more) = (_load_reading(Path(case_dir) / READINGS / name) for name in READERS)
    if problems or more:
        raise ReadingError("\n".join(problems + more))
    fields = _compare_fields(spec_a, spec_b)
    return {
        "fields_agree": f"{sum(field['agree'] for field in fields.values())} of {len(fields)}",
        "fields": fields,
        "rules": {"a": len(spec_a.rules), "b": len(spec_b.rules)},
        "open_points": {"a": len(spec_a.ambiguities), "b": len(spec_b.ambiguities)},
        "numbers": _compare_numbers(targets_a, targets_b),
    }


class _Plain(yaml.SafeDumper):
    """Writes every value out in full, also one that comes twice."""

    def ignore_aliases(self, data) -> bool:
        return True


def run_compare_readings(case_dir) -> int:
    """The command: print the comparison and write it to agreement.yaml. Returns the exit code."""
    try:
        found = compare_readings(case_dir)
    except ReadingError as error:
        print(f"{error}\ncompare-readings: FAIL, nothing was written")
        return 1
    text = NOTE + yaml.dump(found, Dumper=_Plain, sort_keys=False, allow_unicode=False, width=120)
    with (Path(case_dir) / AGREEMENT).open("w", encoding="utf-8", newline="\n") as file:
        file.write(text)
    print(f"{text}compare-readings: wrote {AGREEMENT}")
    return 0
