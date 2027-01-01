"""Finding a paper in a saved batch of journal records, by first author, year and journal.

Nothing is guessed: unless exactly one work fits, the paper goes to the table of unmatched papers.
"""

import re
import unicodedata

# ISSNs of the journals, by the short names used in OSAP's table. A journal may have several.
JOURNALS = {
    "AER": ["0002-8282"],
    "AR": ["0001-4826"],
    "BAR": ["0890-8389"],
    "CAR": ["0823-9150"],
    "FAJ": ["0015-198X"],
    "JAE": ["0165-4101"],
    "JAR": ["0021-8456"],
    "JBFA": ["0306-686X"],
    "JEmpFin": ["0927-5398"],
    "JF": ["0022-1082"],
    "JFE": ["0304-405X"],
    "JFM": ["1386-4181"],
    "JFQA": ["0022-1090"],
    "JFR": ["0270-2592"],
    "JOIM": ["1545-9144"],
    "JPE": ["0022-3808"],
    "JPM": ["0095-4918"],
    "JWM": ["1520-4154"],
    "MS": ["0025-1909"],
    "QJE": ["0033-5533"],
    "RAS": ["1380-6653"],
    "RED": ["1094-2025"],
    "RFQA": ["0924-865X"],
    "RFS": ["0893-9454"],
    "ROF": ["1572-3097", "1382-6662"],
}
NOT_PAPERS = re.compile(r"\b(reply|comment|comments|erratum|corrigendum|correction|discussion|retracted|issue information)\b", re.I)


def fold(text: str) -> str:
    """Lower case, no accents, letters and digits only, one space between words."""
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", text.lower()).split())


def surnames(authors: str) -> tuple[list[str], bool]:
    """OSAP's author text as surnames, and whether it ends in 'et al.' (so more authors exist)."""
    text = re.sub(r"\bet\.? al\b\.?", "", authors)
    names = [fold(name) for name in re.split(r",|\band\b|&", text)]
    return [name for name in names if name], text != authors


def byline(work: dict) -> list[str]:
    return [fold(a.get("raw_author_name") or a["author"]["display_name"]) for a in work["authorships"]]


def has_surname(name: str, surname: str) -> bool:
    """True when whole words of the name end with the surname ('werner f m de bondt') or start with it ('de bondt werner')."""
    words = [word for word in name.split() if word not in ("jr", "sr", "ii", "iii")]
    joined = surname.replace(" ", "")
    ends = {"".join(words[start:]) for start in range(len(words))}
    return joined in ends or joined in {"".join(words[:stop]) for stop in range(1, len(words) + 1)}


def journal_of(work: dict) -> str:
    source = (work.get("primary_location") or {}).get("source") or {}
    return source.get("display_name") or ""


def candidates(authors: str, year: int, works: list[dict], title: str = "") -> list[dict]:
    """Works in the journal's batch whose first author and year (within one) agree, and whose other authors do not disagree.

    When the inputs give a title, the work's title must begin with it.
    """
    names, more = surnames(authors)
    fits = []
    for work in works:
        line = byline(work)
        if not line or abs(work["publication_year"] - year) > 1 or not has_surname(line[0], names[0]):
            continue
        if title and not fold(work["display_name"]).startswith(fold(title)):
            continue
        if NOT_PAPERS.search(work["display_name"] or ""):
            continue
        if len(line) < len(names) + more or (not more and len(line) != len(names)):
            continue
        if any(not any(has_surname(other, name) or any(word.startswith(name) for word in other.split()) for other in line[1:]) for name in names[1:]):
            continue
        fits.append(work)
    return fits
