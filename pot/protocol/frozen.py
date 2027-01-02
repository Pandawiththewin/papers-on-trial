"""Writing a frozen file, and checking that the rules are still what it says.

A frozen file, protocol/FROZEN-v1.0.yaml, holds the SHA-256 of every file in
the freeze set. It guards against a changed rule, not against somebody who
rewrites the frozen file as well: for that there is the published tag.
"""

from pathlib import Path

import yaml

from pot.protocol.blockers import count_papers, freeze_blockers
from pot.protocol.deviations import (
    DEVIATIONS,
    RECORD,
    RECORD_COMMAND,
    Deviations,
    altered_entries,
    is_date,
    read_deviations,
    read_record,
    write_record,
)
from pot.protocol.freeze_set import (
    MISSING,
    ProtocolError,
    calibrated_numbers,
    hash_files,
    hash_or_missing,
    load_freeze_set,
    read_yaml,
    same_shape,
)
from pot.trial.check_case import file_hash

REPOSITORY = Path(__file__).resolve().parents[2]
FIRST, CALIBRATED = "v1.0", "v1.1"
VERSIONS = (FIRST, CALIBRATED)
NOTE = "# Written by python -m pot freeze-protocol. verify-protocol compares the files with it. Do not edit.\n"
KEYS = ("version", "date", "papers", "calibration", "deviations", "files")
CALIBRATED_KEYS = (*KEYS, "previous", "changed", "covered")


def frozen_path(version: str) -> str:
    return f"protocol/FROZEN-{version}.yaml"


def _versions(root: Path) -> list[str]:
    """The versions that have a frozen file, oldest first."""
    found = {path.name for path in (root / "protocol").glob("FROZEN-*")}
    known = [version for version in VERSIONS if Path(frozen_path(version)).name in found]
    if len(known) != len(found):
        raise ProtocolError("protocol/ holds a frozen file of an unknown version")
    if known and known[0] != FIRST:
        raise ProtocolError(f"{frozen_path(CALIBRATED)} exists, but {frozen_path(FIRST)} does not")
    return known


def _load_frozen(root: Path, version: str) -> dict:
    file = frozen_path(version)
    raw = read_yaml(root, file)
    keys = KEYS if version == FIRST else CALIBRATED_KEYS
    good = isinstance(raw, dict) and set(raw) == set(keys) and raw["version"] == version
    good = good and all(isinstance(raw[key], dict) for key in ("papers", "calibration", "deviations", "files")) and raw["files"]
    good = good and set(raw["deviations"]) == {"rules_sha256", "entries"} and isinstance(raw["deviations"]["entries"], dict)
    good = good and all(isinstance(row, dict) and set(row) == {"numbers", "rest_sha256"} for row in raw["calibration"].values())
    if not good:
        raise ProtocolError(f"{file} is damaged")
    return raw


def _covering_entries(old: dict, new: dict, record: dict[int, dict]) -> dict[str, int]:
    """By file: the entry made between two frozen versions that explains the file as the newer one holds it.

    The last entry that names a file counts, and only if the file did not change again after it.
    """
    last = {}
    for number, row in record.items():
        if number in new["deviations"]["entries"] and number not in old["deviations"]["entries"]:
            last.update({file: (number, sha256) for file, sha256 in row["files"].items()})
    return {file: number for file, (number, sha256) in last.items() if sha256 == new["files"].get(file, MISSING)}


def _differences(old: dict, new: dict, record: dict[int, dict]) -> tuple[list[dict], list[dict], list[str]]:
    """What changed from one frozen version to the next: the calibrated numbers, the other changes
    that a recorded entry covers, and every change that is not allowed."""
    changed, covered, refused = [], [], []
    entries = _covering_entries(old, new, record)
    for file in sorted({*old["files"], *new["files"]}):
        before, after = old["files"].get(file), new["files"].get(file)
        if before == after:
            continue
        was, now = old["calibration"].get(file), new["calibration"].get(file)
        problems = []
        if before is None or after is None:
            problems.append(f"{'added' if before is None else 'removed'} since {old['version']}")
        elif was is None or now is None:
            problems.append(f"changed since {old['version']}, the calibration clause does not name it")
        else:
            if was["rest_sha256"] != now["rest_sha256"] or set(was["numbers"]) != set(now["numbers"]):
                problems.append(f"something besides the numbers in the calibration clause changed since {old['version']}")
            for key in (key for key in was["numbers"] if key in now["numbers"]):
                number, number_now = was["numbers"][key], now["numbers"][key]
                if not same_shape(number, number_now):
                    problems.append(f"{key} must stay a number, or a list of as many numbers")
                elif number != number_now:
                    changed.append({"file": file, "key": key, "old": number, "new": number_now})
        if problems and file in entries:
            covered.append({"file": file, "entry": entries[file]})
        else:
            refused += [f"{file}: {text}, and no recorded entry in {DEVIATIONS} covers it" for text in problems]
    return changed, covered, refused


def _unrecorded(now: Deviations, record: dict[int, dict], frozen: dict) -> list[str]:
    return [
        f"{DEVIATIONS}: entry {number} is not recorded yet: run {RECORD_COMMAND}"
        for number in now.entries if number not in record and number not in frozen["deviations"]["entries"]
    ]  # fmt: skip


def _deviation_problems(root: Path, frozen: dict, now: Deviations, record: dict[int, dict]) -> list[str]:
    known = {**frozen["deviations"]["entries"], **{number: row["sha256"] for number, row in record.items()}}
    return altered_entries(now, frozen["deviations"]["rules_sha256"], known)


def _snapshot(root: Path, version: str, day: str | None) -> dict:
    """What a frozen file says about the rules as they are now."""
    held, now = load_freeze_set(root), read_deviations(root)
    calibration = {}
    for file, keys in held.calibration.items():
        numbers, rest = calibrated_numbers(root, file, keys)
        calibration[file] = {"numbers": numbers, "rest_sha256": rest}
    return {
        "version": version,
        "date": day,
        "papers": count_papers(root),
        "calibration": calibration,
        "deviations": {"rules_sha256": now.rules_sha256, "entries": now.entries},
        "files": hash_files(root, held.entries),
    }


def freeze(root, version: str, day: str | None = None) -> dict:
    """Write the frozen file of a version and return what it holds. Refused while anything blocks the freeze."""
    root = Path(root)
    if version not in VERSIONS:
        raise ProtocolError(f"the version must be {' or '.join(VERSIONS)}")
    if day is not None and not is_date(day):
        raise ProtocolError("the date must be written year-month-day")
    existing = _versions(root)
    if version in existing:
        raise ProtocolError(f"{frozen_path(version)} exists already, and a frozen file is never written again")
    if version == CALIBRATED and FIRST not in existing:
        raise ProtocolError(f"{version} needs {frozen_path(FIRST)}, which does not exist")
    blockers = freeze_blockers(root)
    if blockers:
        raise ProtocolError("\n".join(blockers))
    new = _snapshot(root, version, day)
    if version == CALIBRATED:
        old = _load_frozen(root, FIRST)
        now, record = read_deviations(root), read_record(root)
        changed, covered, problems = _differences(old, new, record)
        problems += _deviation_problems(root, old, now, record) + _unrecorded(now, record, old)
        if problems:
            raise ProtocolError("\n".join(problems))
        previous = {"version": FIRST, "sha256": file_hash(root / frozen_path(FIRST))}
        new = {**new, "previous": previous, "changed": changed, "covered": covered}
    with (root / frozen_path(version)).open("x", encoding="utf-8", newline="\n") as file:
        file.write(NOTE + yaml.dump(new, Dumper=_PlainDumper, sort_keys=False))
    return new


class _PlainDumper(yaml.SafeDumper):
    """Writes a value out again where it appears twice, instead of pointing back to the first place."""

    def ignore_aliases(self, data):
        return True


def _version_problems(root: Path, newest: dict, record: dict[int, dict]) -> list[str]:
    """Whether v1.1 follows from v1.0 as the calibration clause and the recorded entries allow."""
    if newest["version"] == FIRST:
        return []
    old = _load_frozen(root, FIRST)
    changed, covered, problems = _differences(old, newest, record)
    if newest["previous"] != {"version": FIRST, "sha256": file_hash(root / frozen_path(FIRST))}:
        problems.append(f"{frozen_path(FIRST)} is not the file that {newest['version']} was made from")
    if newest["changed"] != changed:
        problems.append(f"{frozen_path(newest['version'])} does not name the numbers that changed")
    if newest["covered"] != covered:
        problems.append(f"{frozen_path(newest['version'])} does not name the changes that an entry in {DEVIATIONS} covers")
    return problems


def _changed_files(root: Path, frozen: dict) -> dict[str, tuple[str, str]]:
    """The frozen files that are not what they were, each with its hash now and what happened to it."""
    held = dict(frozen["files"])
    try:
        entries = load_freeze_set(root).entries
    except ProtocolError:
        entries = ()  # the set is a frozen file itself, so a damaged one is reported as changed
    changed = {}
    for file in sorted({*held, *hash_files(root, entries)}):
        now = hash_or_missing(root, file)
        if now != held.get(file):
            what = "was added to the frozen files" if file not in held else "is missing" if now == MISSING else "changed"
            changed[file] = (now, what)
    return changed


def _uncovered(root: Path, frozen: dict, record: dict[int, dict]) -> list[str]:
    """Changed files that no entry made after this version explains. The last entry that names a file counts."""
    explained = {}
    for number, row in record.items():
        if number not in frozen["deviations"]["entries"]:
            explained.update(row["files"])
    problems = []
    for file, (now, what) in _changed_files(root, frozen).items():
        if file not in explained:
            problems.append(f"{file} {what} since {frozen['version']}, and no recorded entry in {DEVIATIONS} names it")
        elif explained[file] != now:
            problems.append(f"{file} changed again after the entry in {DEVIATIONS} that names it")
    return problems


def _check(root: Path) -> tuple[str | None, list[str]]:
    """The newest frozen version, if any, and everything that is wrong with it."""
    versions = _versions(root)
    if not versions:
        if (root / RECORD).exists():
            raise ProtocolError(f"{RECORD} exists, but no frozen file does")
        return None, []
    frozen = _load_frozen(root, versions[-1])
    now, record = read_deviations(root), read_record(root)
    problems = _version_problems(root, frozen, record) + _deviation_problems(root, frozen, now, record)
    problems += _unrecorded(now, record, frozen)
    return versions[-1], problems + _uncovered(root, frozen, record)


def protocol_problems(root=REPOSITORY) -> list[str]:
    """Everything that differs from the frozen rules without an explanation. Empty while nothing is frozen."""
    try:
        return _check(Path(root))[1]
    except ProtocolError as error:
        return [str(error)]


def frozen_version(root=REPOSITORY) -> str | None:
    """The version at which the rules are frozen, such as "v1.0", or None while they are not.

    Every frozen file is checked first. ProtocolError if one changed without an
    entry in DEVIATIONS.md: the rules are then not the frozen ones, whatever the version says.
    """
    version, problems = _check(Path(root))
    if problems:
        raise ProtocolError("\n".join(problems))
    return version


def record_deviations(root) -> list[int]:
    """Record the new entries of DEVIATIONS.md with the files they name. Refused if an earlier entry changed."""
    root = Path(root)
    versions = _versions(root)
    if not versions:
        raise ProtocolError("the rules are not frozen yet, so there is nothing to deviate from")
    frozen, now, record = _load_frozen(root, versions[-1]), read_deviations(root), read_record(root)
    problems = _deviation_problems(root, frozen, now, record)
    if problems:
        raise ProtocolError("\n".join(problems))
    return write_record(root, now, record, frozen["files"])
