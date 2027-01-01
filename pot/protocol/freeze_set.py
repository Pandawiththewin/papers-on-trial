"""Which files the freeze holds, and the few numbers in them that may still be calibrated.

Both are read from protocol/freeze_set.yaml.
"""

import hashlib
import math
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

import yaml

from pot.trial.check_case import file_hash

SET_FILE = "protocol/freeze_set.yaml"
# What the freeze holds for version 1 (design, sections 13 and 23). A set that leaves one of these out is refused.
PARTS = (
    "scope",
    "verdict_rules_and_statistics",
    "window_definitions",
    "market_list",
    "market_rules",
    "gates",
    "release_rules",
    "fallback_rule",
    "no_replacement_rule",
    "disclosure",
)
MISSING = "missing"


class ProtocolError(ValueError):
    """Something about the frozen rules is not in order. The message says what."""


@dataclass(frozen=True)
class FreezeSet:
    parts: dict[str, tuple[str, ...]]  # the files and folders of each part
    calibration: dict[str, tuple[str, ...]]  # by file: the keys whose numbers may change
    disclosure_must_have: tuple[str, ...]  # headings
    open_points: tuple[str, ...]  # what no file holds yet

    @property
    def entries(self) -> tuple[str, ...]:
        """Every file and folder once, with the set itself."""
        return tuple(sorted({SET_FILE, *(path for paths in self.parts.values() for path in paths)}))


def read_text(path) -> str:
    """A text file with plain line ends, whatever git wrote on this computer."""
    return Path(path).read_bytes().decode("utf-8").replace("\r\n", "\n")


def read_yaml(root, file: str):
    try:
        return yaml.safe_load(read_text(Path(root) / file))
    except FileNotFoundError:
        raise ProtocolError(f"{file} does not exist") from None
    except (yaml.YAMLError, UnicodeDecodeError):
        raise ProtocolError(f"{file} is not valid YAML") from None


def is_plain_path(path) -> bool:
    """A path inside the repository, written one way only, so that two spellings cannot name one file."""
    if not isinstance(path, str) or not path or "\\" in path or ":" in path:
        return False
    bare = path.removesuffix("/")
    return not bare.startswith("/") and ".." not in bare.split("/") and str(PurePosixPath(bare)) == bare != "."


def _texts(value, what: str) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(item, str) and item.strip() for item in value):
        raise ProtocolError(f"{SET_FILE}: {what} must be a list of texts")
    return tuple(value)


def _section(value, what: str, allowed: set[str]) -> dict:
    if not isinstance(value, dict) or not set(value) <= allowed:
        raise ProtocolError(f"{SET_FILE}: {what} may hold only {', '.join(sorted(allowed))}")
    if not isinstance(value.get("why"), str) or not value["why"].strip():
        raise ProtocolError(f"{SET_FILE}: {what} does not say why")
    return value


def load_freeze_set(root) -> FreezeSet:
    raw = read_yaml(root, SET_FILE)
    wanted = {"version", "parts", "disclosure_must_have", "calibration"}
    if not isinstance(raw, dict) or set(raw) != wanted:
        raise ProtocolError(f"{SET_FILE} must hold exactly {', '.join(sorted(wanted))}")
    if not isinstance(raw["parts"], dict) or set(raw["parts"]) != set(PARTS):
        raise ProtocolError(f"{SET_FILE}: the parts must be exactly {', '.join(PARTS)}")
    parts, open_points = {}, []
    for name, part in raw["parts"].items():
        part = _section(part, name, {"why", "files", "open"})
        parts[name] = _texts(part.get("files"), f"files of {name}")
        opened = _texts(part.get("open"), f"open points of {name}")
        if not parts[name] and not opened:
            raise ProtocolError(f"{SET_FILE}: {name} names no file")
        open_points += [f"{name}: {text}" for text in opened]
    clause = _section(raw["calibration"], "calibration", {"why", "keys", "open"})
    calibration = {}
    for row in clause.get("keys") or []:
        if not isinstance(row, dict) or set(row) != {"file", "keys"} or row["file"] in calibration:
            raise ProtocolError(f"{SET_FILE}: calibration must name each file once, with its keys")
        calibration[row["file"]] = _texts(row["keys"], "calibration keys")
    open_points += [f"calibration: {text}" for text in _texts(clause.get("open"), "open points of calibration")]
    for path in (*(path for paths in parts.values() for path in paths), *calibration):
        if not is_plain_path(path):
            raise ProtocolError(f"{SET_FILE}: {path} is not a plain path inside the repository")
    return FreezeSet(parts, calibration, _texts(raw["disclosure_must_have"], "disclosure_must_have"), tuple(open_points))


def files_of(root, entry: str) -> list[str]:
    """The files behind one entry, as paths from the repository's root. Empty if there is none."""
    path = Path(root) / entry
    if not entry.endswith("/"):
        return [entry] if path.is_file() else []
    found = (file for file in path.rglob("*") if file.is_file())
    return sorted(
        file.relative_to(root).as_posix() for file in found if "__pycache__" not in file.parts and file.suffix != ".pyc"
    )


def hash_files(root, entries) -> dict[str, str]:
    """The SHA-256 of every file behind the entries, in the order of their paths."""
    files = sorted({file for entry in entries for file in files_of(root, entry)})
    return {file: file_hash(Path(root) / file) for file in files}


def hash_or_missing(root, file: str) -> str:
    return file_hash(Path(root) / file) if (Path(root) / file).is_file() else MISSING


def text_hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _is_number(value) -> bool:
    return type(value) in (int, float) and math.isfinite(value)


def _find(node, file: str, key: str):
    """The place of one value in a YAML text. A key written twice is refused: the loader would take the last one."""
    for name in key.split("."):
        pairs = node.value if isinstance(node, yaml.MappingNode) else []
        hits = [value for found, value in pairs if found.value == name]
        if len(hits) != 1:
            raise ProtocolError(f"{file}: the calibration clause names {key}, which is there {len(hits)} times")
        node = hits[0]
    return node


def calibrated_numbers(root, file: str, keys) -> tuple[dict, str]:
    """The numbers that may be calibrated in one file, and the hash of the file with those numbers blanked out.

    Two versions of a file with the same second part differ in nothing but these numbers, comments included.
    """
    path = Path(root) / file
    if not path.is_file():
        raise ProtocolError(f"{file} does not exist")
    try:
        text = read_text(path)
        tree, values = yaml.compose(text, Loader=yaml.SafeLoader), yaml.safe_load(text)
    except (yaml.YAMLError, UnicodeDecodeError):
        raise ProtocolError(f"{file} is not valid YAML") from None
    numbers, places = {}, []
    for key in keys:
        node, value = _find(tree, file, key), values
        for name in key.split("."):
            value = value[name]
        good = _is_number(value) or (isinstance(value, list) and value and all(map(_is_number, value)))
        if not good or node.start_mark.line != node.end_mark.line:
            raise ProtocolError(f"{file}: {key} must be a number or a list of numbers on one line")
        numbers[key] = value
        places.append((node.start_mark.index, node.end_mark.index))
    for start, end in sorted(places, reverse=True):
        text = text[:start] + "?" + text[end:]
    return numbers, text_hash(text)


def same_shape(old, new) -> bool:
    """A number stays a number, and a pair stays a pair."""
    if isinstance(old, list) and isinstance(new, list):
        return len(old) == len(new)
    return not isinstance(old, list) and not isinstance(new, list)
