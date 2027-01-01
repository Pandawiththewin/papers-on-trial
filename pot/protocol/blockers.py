"""What still stands in the way of a freeze, one line each."""

import re
from pathlib import Path

from pot.protocol.deviations import read_deviations
from pot.protocol.freeze_set import FreezeSet, ProtocolError, calibrated_numbers, files_of, load_freeze_set, read_text, read_yaml

LISTS = {"stock": "protocol/lists/stock_papers.yaml", "market": "protocol/lists/market_papers.yaml"}
DISCLOSURE = "protocol/disclosure.md"
DRAFT = re.compile(r"^[#>*_\s]*(?:status|version)[*_]*[ \t]*:[*_\"' \t]*draft\b", re.IGNORECASE | re.MULTILINE)
WAITING = re.compile(r"\bawaiting\b|\bwaiting for\b|\bneeds a human look\b|\bstill has to be confirmed\b|^pending\b", re.IGNORECASE)
UNFILLED = re.compile(r"\bto be filled in\b|\bto be written\b|\bTBD\b|\bTODO\b", re.IGNORECASE)


def _drafts(root: Path, files: list[str]) -> list[str]:
    """Rule files and lists say "draft" in a status or a version line. Code has no such line."""
    found = []
    for file in files:
        if file.endswith((".yaml", ".md")):
            text = read_text(root / file)
            lines = [str(text.count("\n", 0, hit.end()) + 1) for hit in DRAFT.finditer(text)]
            if lines:
                found.append(f"{file}: still marked draft (line {', '.join(lines)})")
    return found


def _waiting(value, place: str) -> list[str]:
    """Every text in a list file that waits for a person, with the paper it is about."""
    if isinstance(value, dict):
        place = f"{place} {value['id']}," if "id" in value else place
        return [line for key, part in value.items() for line in _waiting(part, f"{place} {key}")]
    if isinstance(value, list):
        return [line for part in value for line in _waiting(part, place)]
    return [f"{place}: {value}"] if isinstance(value, str) and WAITING.search(value) else []


def count_papers(root) -> dict[str, dict[str, int]]:
    """How many papers and how many reserves each list holds."""
    counts = {}
    for name, file in LISTS.items():
        raw = read_yaml(root, file)
        parts = [raw.get(part) if isinstance(raw, dict) else None for part in ("papers", "reserves")]
        if not all(isinstance(part, list) for part in parts) or not parts[0]:
            raise ProtocolError(f"{file}: no papers or no reserves")
        counts[name] = {"papers": len(parts[0]), "reserves": len(parts[1])}
    return counts


def _waiting_lines(root: Path) -> list[str]:
    return [line for file in LISTS.values() if (root / file).is_file() for line in _waiting(read_yaml(root, file), f"{file}:")]


def _only_errors(read, root: Path) -> list[str]:
    """For a file that only has to be readable: the caller reports the error that reading it raises."""
    read(root)
    return []


def _disclosure_lines(root: Path, wanted: tuple[str, ...]) -> list[str]:
    if not (root / DISCLOSURE).is_file():
        return []  # the set names it, so it is reported as missing there
    _, *parts = re.split(r"^## +", read_text(root / DISCLOSURE), flags=re.MULTILINE)
    sections = dict(part.split("\n", 1) if "\n" in part else (part, "") for part in parts)
    lines = [f'{DISCLOSURE}: no part "{words}"' for words in wanted if not any(name.startswith(words) for name in sections)]
    for name, text in sections.items():
        if not text.strip() or UNFILLED.search(text):
            lines.append(f'{DISCLOSURE}: the part "{name.strip()}" is not filled in')
    return lines


def _set_lines(root: Path, held: FreezeSet) -> tuple[list[str], list[str]]:
    """The files of the set, and what is wrong with the set itself."""
    files, lines = [], [f"open in the freeze set: {text}" for text in held.open_points]
    for entry in held.entries:
        found = files_of(root, entry)
        files += found
        if not found:
            lines.append(f"{entry}: named in the freeze set, but does not exist")
    files = sorted(set(files))
    for needed in (*LISTS.values(), DISCLOSURE):
        if needed not in files and (root / needed).is_file():
            lines.append(f"{needed}: not in the freeze set")
    for file in files:
        if file.endswith(".yaml"):
            try:
                read_yaml(root, file)
            except ProtocolError as error:
                lines.append(str(error))
    for file, keys in held.calibration.items():
        if file not in files:
            lines.append(f"{file}: named in the calibration clause, but not among the files of the freeze set")
            continue
        try:
            calibrated_numbers(root, file, keys)
        except ProtocolError as error:
            lines.append(str(error))
    return files, lines


def freeze_blockers(root) -> list[str]:
    """Everything that blocks a freeze today. Empty when the rules can be frozen."""
    root = Path(root)
    try:
        held = load_freeze_set(root)
    except ProtocolError as error:
        return [str(error)]
    files, lines = _set_lines(root, held)
    for check in (
        lambda: _drafts(root, files),
        lambda: _waiting_lines(root),
        lambda: _only_errors(count_papers, root),
        lambda: _disclosure_lines(root, held.disclosure_must_have),
        lambda: _only_errors(read_deviations, root),
    ):
        try:
            lines += check()
        except ProtocolError as error:
            lines.append(str(error))
        except UnicodeDecodeError:
            lines.append("a rule file is not plain text")
    return list(dict.fromkeys(lines))
