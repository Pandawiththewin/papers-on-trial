"""Downloads, and the copies kept on this computer.

Every file is kept in a folder of its source, with a small file beside it that says where it came from, when, and
what its SHA-256 and size were. A copy that is there is used again and never replaced. One whose bytes no longer
match that note is refused.
"""

import hashlib
import json
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path

from pot.public.layout import Section
from pot.public.sources import Source

CLIENT = "papers-on-trial/0.1"
TIMEOUT_SECONDS = 60
PAUSE_SECONDS = 1.0  # between two files of one source
MAX_BYTES = 100_000_000
NOTE = ".origin.json"
WALL_CODES = {401, 402, 403, 407, 429, 451}
WALL_WORDS = (b"captcha", b"access denied", b"are you a robot", b"unusual traffic", b"virus scan warning")


class StoreError(RuntimeError):
    """A file is absent, was changed after its download, or could not be had."""


class Wall(StoreError):
    """The provider asked for something only a person may give: proof of not being a robot, a login, a payment, consent."""


@dataclass(frozen=True)
class Copy:
    """One file on this computer, and where it came from."""

    source: str
    file: str
    address: str
    sha256: str
    size: int
    downloaded: str
    practice: bool = False


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _site(address: str) -> str:
    return ".".join((urllib.parse.urlsplit(address).hostname or "").split(".")[-2:])


def download(address: str) -> bytes:
    """One request under a plain client name. Anything that looks like a wall stops it."""
    request = urllib.request.Request(address, headers={"User-Agent": CLIENT})
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS) as answer:
            data, landed = answer.read(MAX_BYTES + 1), answer.geturl()
    except urllib.error.HTTPError as error:
        if error.code in WALL_CODES:
            raise Wall(f"the provider refused the request (code {error.code})") from None
        raise StoreError(f"the provider answered with code {error.code}") from None
    except OSError as error:
        raise StoreError(f"no connection: {type(error).__name__}") from None
    allowed = {_site(address)} | ({"googleusercontent.com"} if _site(address) == "google.com" else set())
    if not landed.startswith("https://") or _site(landed) not in allowed or "accounts." in landed:
        raise Wall("the address leads to another site")
    if len(data) > MAX_BYTES:
        raise StoreError("the file is too large")
    return data


def check_answer(file: str, data: bytes) -> None:
    """The file that was asked for, and not a page that stands in its way."""
    page = not file.endswith((".zip", ".xlsx"))
    if not page and not data.startswith(b"PK"):
        raise Wall("a page came back in place of the file")
    if page and any(word in data[:20_000].lower() for word in WALL_WORDS):
        raise Wall("the page asks for something only a person may give")


def _paths(folder: Path, source: str, file: str) -> tuple[Path, Path]:
    path = Path(folder) / source / file
    return path, path.with_name(file + NOTE)


def keep(folder, source: str, file: str, address: str, data: bytes, practice: bool = False) -> Copy:
    """Write a new file and its note. A file that is there is never replaced."""
    path, note = _paths(folder, source, file)
    if path.exists() or note.exists():
        raise StoreError(f"{source}/{file} is there already")
    path.parent.mkdir(parents=True, exist_ok=True)
    when = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    copy = Copy(source, file, address, _sha256(data), len(data), when, practice)
    note.write_text(json.dumps(asdict(copy), indent=2) + "\n", encoding="utf-8")
    path.write_bytes(data)
    return copy


def read(folder, source: str, file: str) -> tuple[Copy, bytes]:
    path, note = _paths(folder, source, file)
    if not path.is_file():
        raise StoreError(f"{source}/{file} is not on this computer")
    try:
        copy = Copy(**json.loads(note.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError):
        raise StoreError(f"{source}/{file} has no readable note of where it came from") from None
    data = path.read_bytes()
    if (copy.source, copy.file) != (source, file) or _sha256(data) != copy.sha256 or len(data) != copy.size:
        raise StoreError(f"{source}/{file} was changed after it was downloaded")
    return copy, data


def fetch(source: Source, folder, get: Callable[[str], bytes] = download, pause: float = PAUSE_SECONDS) -> int:
    """Download the files of a source that are not there yet. Gives back how many that were."""
    fetched = 0
    for file, address in source.files:
        if _paths(folder, source.name, file)[0].exists():
            continue
        if fetched:
            time.sleep(pause)
        data = get(address)
        check_answer(file, data)
        keep(folder, source.name, file, address, data)
        fetched += 1
    return fetched


def load(source: Source, folder) -> tuple[tuple[Copy, ...], dict[str, Section]]:
    """The copies of a source and its tables. No network."""
    if source.parse is None:
        raise StoreError(f"{source.name} has no parser")
    found = [read(folder, source.name, file) for file, _ in source.files]
    return tuple(copy for copy, _ in found), source.parse({copy.file: data for copy, data in found})


def compare(source: Source, folder, get: Callable[[str], bytes] = download, pause: float = PAUSE_SECONDS) -> dict[str, str]:
    """What the provider has today against the copies here: same, new packing or changed. Replaces nothing.

    A spreadsheet is packed anew at every download, so its bytes differ when nothing in it has changed. Then
    the tables are compared.
    """
    answers, fresh = {}, {}
    for number, (file, address) in enumerate(source.files):
        if number:
            time.sleep(pause)
        _, here = read(folder, source.name, file)
        fresh[file] = get(address)
        check_answer(file, fresh[file])
        answers[file] = "same" if fresh[file] == here else "changed"
    if "changed" in answers.values() and source.parse is not None:
        old, new = load(source, folder)[1], source.parse(fresh)
        if old.keys() == new.keys() and all(old[name].table.equals(new[name].table) for name in old):
            answers = {file: "new packing" if answer == "changed" else answer for file, answer in answers.items()}
    return answers
