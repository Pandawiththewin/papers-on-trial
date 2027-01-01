"""The only part of the list tools that uses the network: OpenAlex, and Crossref for missing abstracts.

Nothing that identifies a person or this project is sent. Raw answers go to a folder outside the repository.
"""

import gzip
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

USER_AGENT = "citation-count-script/1.0"
PAUSE = 0.25  # seconds between requests: at most four a second
FIELDS = "id,doi,display_name,publication_year,cited_by_count,authorships,primary_location,type,biblio,open_access"
HOSTS = ("https://api.openalex.org/", "https://api.crossref.org/")


def get_json(url: str, tries: int = 5) -> dict:
    """One polite GET. Waits and retries when the service is busy; any other error is raised."""
    if not url.startswith(HOSTS):
        raise ValueError(f"not an allowed service: {url}")
    for attempt in range(tries):
        time.sleep(PAUSE)
        request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
        try:
            with urllib.request.urlopen(request, timeout=60) as answer:
                body = answer.read()
                if answer.headers.get("Content-Encoding") == "gzip":
                    body = gzip.decompress(body)
                return json.loads(body)
        except urllib.error.HTTPError as error:
            if error.code not in (429, 500, 502, 503, 504) or attempt == tries - 1:
                raise RuntimeError(f"HTTP {error.code} for {url}: {error.read()[:500]!r}") from error
        except urllib.error.URLError:
            if attempt == tries - 1:
                raise
        time.sleep(2 ** (attempt + 1))
    raise AssertionError("unreachable")


def cached(url: str, path: Path) -> dict:
    """The saved answer if there is one (so a broken refresh can be continued), else a fresh one."""
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    answer = get_json(url)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(answer), encoding="utf-8")
    return answer


def works_url(filters: str, **extra) -> str:
    return "https://api.openalex.org/works?" + urllib.parse.urlencode({"filter": filters, "per-page": 200, **extra}, safe=":|,*")


def journal_works(issn: str, years: list[int], raw: Path) -> list[dict]:
    """Every work OpenAlex has for one journal in the given years (200 per request)."""
    found, page = [], 1  # numbered pages: the service gives cursors only to registered users
    while True:
        url = works_url(f"locations.source.issn:{issn},publication_year:{'|'.join(map(str, years))}", select=FIELDS, sort="publication_date", page=page)
        answer = cached(url, raw / "journals" / f"{issn}_{years[0]}_{years[-1]}_{page:03d}.json")
        found += answer["results"]
        if len(answer["results"]) < 200:
            return found
        page += 1


def works_by_id(ids: list[str], raw: Path) -> list[dict]:
    """Works chosen by hand, by their OpenAlex ids."""
    found = []
    for start in range(0, len(ids), 50):
        part = ids[start : start + 50]
        found += cached(works_url("openalex:" + "|".join(part), select=FIELDS), raw / "ids" / f"{part[0]}_{len(part)}.json")["results"]
    return found


def abstracts(ids: list[str], raw: Path) -> dict[str, str]:
    """Abstract text by OpenAlex id, where OpenAlex has one. For reading only: never written to the repository."""
    texts = {}
    for start in range(0, len(ids), 50):
        part = ids[start : start + 50]
        url = works_url("openalex:" + "|".join(part), select="id,abstract_inverted_index")
        for work in cached(url, raw / "abstracts" / f"openalex_{part[0]}_{len(part)}.json")["results"]:
            words = [(place, word) for word, places in (work["abstract_inverted_index"] or {}).items() for place in places]
            if words:
                texts[short_id(work["id"])] = " ".join(word for _, word in sorted(words))
    return texts


def crossref_abstract(doi: str, raw: Path) -> str:
    url = "https://api.crossref.org/works/" + urllib.parse.quote(doi, safe="/")
    answer = cached(url, raw / "crossref" / (re.sub(r"[^\w.-]", "_", doi) + ".json"))
    return re.sub(r"<[^>]+>", " ", answer["message"].get("abstract", ""))


def short_id(openalex_id: str) -> str:
    return openalex_id.rsplit("/", 1)[-1]
