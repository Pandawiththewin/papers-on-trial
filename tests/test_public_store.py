import hashlib
import json
import urllib.error
from types import SimpleNamespace

import pytest

import public_files as made
from pot.cli import main
from pot.public import commands, store
from pot.public.layout import LayoutError
from pot.public.sources import SOURCES

MONTHLY = SOURCES["french_monthly"]


def serving(*sources, calls=None):
    """A provider that has the made-up files of these sources at their real addresses."""
    pages = {address: made.made_up(source)[file] for source in sources for file, address in SOURCES[source].files}

    def get(address):
        if calls is not None:
            calls.append(address)
        return pages[address]

    return get


def test_a_file_is_downloaded_once_with_a_note_beside_it(tmp_path):
    calls = []
    assert store.fetch(MONTHLY, tmp_path, serving("french_monthly", calls=calls)) == 1
    assert store.fetch(MONTHLY, tmp_path, serving("french_monthly", calls=calls)) == 0
    assert len(calls) == 1
    (copy,), tables = store.load(MONTHLY, tmp_path)
    data = (tmp_path / "french_monthly" / copy.file).read_bytes()
    assert (copy.size, copy.sha256, copy.practice) == (len(data), hashlib.sha256(data).hexdigest(), False)
    assert copy.downloaded.endswith("Z") and "factors" in tables


def test_a_file_changed_after_its_download_is_refused(tmp_path):
    store.fetch(MONTHLY, tmp_path, serving("french_monthly"))
    path = tmp_path / "french_monthly" / MONTHLY.files[0][0]
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(store.StoreError, match="changed after"):
        store.load(MONTHLY, tmp_path)


def test_a_file_without_a_note_or_no_file_is_refused(tmp_path):
    with pytest.raises(store.StoreError, match="not on this computer"):
        store.load(MONTHLY, tmp_path)
    store.fetch(MONTHLY, tmp_path, serving("french_monthly"))
    (tmp_path / "french_monthly" / (MONTHLY.files[0][0] + store.NOTE)).unlink()
    with pytest.raises(store.StoreError, match="no readable note"):
        store.load(MONTHLY, tmp_path)


def test_a_copy_is_never_replaced(tmp_path):
    store.keep(tmp_path, "s", "f.zip", "a", b"PK1")
    with pytest.raises(store.StoreError, match="there already"):
        store.keep(tmp_path, "s", "f.zip", "a", b"PK2")
    assert (tmp_path / "s" / "f.zip").read_bytes() == b"PK1"


def test_a_page_in_place_of_a_file_is_a_wall():
    with pytest.raises(store.Wall):
        store.check_answer("x.zip", b"<html>please sign in</html>")
    with pytest.raises(store.Wall):
        store.check_answer("x.htm", b"<html>Solve this CAPTCHA</html>")
    store.check_answer("x.htm", b"<html>meetings</html>")


def _answers(monkeypatch, landed="https://mba.tuck.dartmouth.edu/x.zip", code=None):
    seen = []

    class Answer:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def read(self, size):
            return b"PK"

        def geturl(self):
            return landed

    def urlopen(request, timeout):
        seen.append(request)
        if code:
            raise urllib.error.HTTPError(request.full_url, code, "no", {}, None)
        return Answer()

    monkeypatch.setattr(store.urllib.request, "urlopen", urlopen)
    return seen


def test_a_request_names_a_plain_client_and_nothing_else(monkeypatch):
    seen = _answers(monkeypatch)
    assert store.download("https://mba.tuck.dartmouth.edu/x.zip") == b"PK"
    assert seen[0].headers == {"User-agent": "papers-on-trial/0.1"}


@pytest.mark.parametrize("code, kind", [(403, store.Wall), (429, store.Wall), (404, store.StoreError)])
def test_a_refused_request(monkeypatch, code, kind):
    _answers(monkeypatch, code=code)
    with pytest.raises(kind) as error:
        store.download("https://www.bls.gov/x.htm")
    assert type(error.value) is kind


def test_an_answer_from_another_site_or_a_login_is_a_wall(monkeypatch):
    for landed in ("https://elsewhere.com/x.zip", "https://accounts.google.com/signin", "http://docs.google.com/x"):
        _answers(monkeypatch, landed=landed)
        with pytest.raises(store.Wall):
            store.download("https://docs.google.com/x")
    _answers(monkeypatch, landed="https://doc-0.googleusercontent.com/x")
    store.download("https://docs.google.com/x")


def test_compare_reports_a_changed_file_and_keeps_the_copy(tmp_path):
    source = SOURCES["goyal"]
    (file, address), before = source.files[0], made.goyal_file()
    store.keep(tmp_path, "goyal", file, address, before)
    assert store.compare(source, tmp_path, lambda _: before) == {file: "same"}
    assert store.compare(source, tmp_path, lambda _: before + b"\0") == {file: "new packing"}
    other = made.goyal_file(("more",))
    assert store.compare(source, tmp_path, lambda _: other) == {file: "changed"}
    assert (tmp_path / "goyal" / file).read_bytes() == before


def check(tmp_path, get, *names, action="check"):
    return commands.run(SimpleNamespace(action=action, sources=list(names), folder=tmp_path), get)


READABLE = [name for name, source in SOURCES.items() if source.parse and name != "french_book_to_market"]


def test_check_prints_facts_and_no_value(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(store.time, "sleep", lambda seconds: None)
    assert check(tmp_path, serving(*READABLE), *READABLE) == 0
    out = capsys.readouterr().out
    assert "mkt (monthly), rf (monthly)" in out and "oil (monthly)" in out and "country_* (3 series)" in out
    assert "Sweden: 1975-01-31 to 2026-12-31" in out and "NOT found" not in out
    values = {f"{abs(x):.2f}" for x in made.draws(20, len(made.months()), 10, 5.0, 0.9).ravel()[:50]}
    assert not any(f"{value} " in out or f"{float(value) / 100:.4f}" in out for value in values)


def test_check_goes_on_after_a_wall_and_says_so(tmp_path, capsys):
    def get(address):
        if "bls.gov" in address:
            raise store.Wall("the provider refused the request (code 403)")
        return serving("french_monthly")(address)

    assert check(tmp_path, get, "bls_releases", "french_monthly") == 1
    out = capsys.readouterr().out
    assert "STOPPED at a wall" in out and "mkt (monthly)" in out
    assert not (tmp_path / "bls_releases").exists()


def test_check_names_a_series_that_is_not_there(tmp_path, capsys):
    assert check(tmp_path, lambda _: made.goyal_file(), "goyal_all") == 1
    assert "series NOT found: oil (monthly)" in capsys.readouterr().out


def test_an_unknown_source_and_a_file_that_cannot_be_read(tmp_path, capsys):
    assert check(tmp_path, None, "nobody") == 2
    assert check(tmp_path, lambda _: b"PK but no archive", "french_monthly") == 1
    assert "FAILED" in capsys.readouterr().out


def test_compare_command(tmp_path, capsys):
    store.fetch(MONTHLY, tmp_path, serving("french_monthly"))
    assert check(tmp_path, serving("french_monthly"), "french_monthly", action="compare") == 0
    assert check(tmp_path, lambda _: made.factor_file("monthly", made.months(1970)), "french_monthly", action="compare") == 1
    assert "changed" in capsys.readouterr().out


def test_the_list_needs_no_network(capsys, monkeypatch):
    monkeypatch.setattr(store.urllib.request, "urlopen", None)
    assert main(["public-data", "list"]) == 0
    out = capsys.readouterr().out
    for name in SOURCES:
        assert f"  {name}: " in out
    assert "no redistribution" in out and "  fomc: " in out


def test_practice_files_say_so(tmp_path):
    made.practice_folder(tmp_path, "french_monthly")
    (copy,), _ = store.load(MONTHLY, tmp_path)
    assert copy.practice and json.loads((tmp_path / "french_monthly" / (copy.file + store.NOTE)).read_text())["practice"]


def test_an_archive_with_two_files_is_refused(tmp_path):
    store.keep(tmp_path, "french_monthly", MONTHLY.files[0][0], "a", made.zipped(a__csv="x", b__csv="y"))
    with pytest.raises(LayoutError, match="2 files"):
        store.load(MONTHLY, tmp_path)
