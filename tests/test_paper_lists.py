"""The list rules on made-up papers. No network and no real input files."""

import csv
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "paper_lists"))

import make_lists  # noqa: E402
import matching  # noqa: E402
import openalex  # noqa: E402
import rules  # noqa: E402


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(*args, **kwargs):
        raise AssertionError("a test tried to use the network")

    monkeypatch.setattr(openalex.urllib.request, "urlopen", refuse)


def signal(rebuildable="yes", grade="1_good"):
    return {"rebuildable": rebuildable, "grade": grade, "needs": [], "other": ""}


def reading(order, clear="yes", source="openalex"):
    return {"order": order, "clear": clear, "source": source, "evidence": ""}


# ---------- the main signal


def test_first_named_signal_wins_over_the_alphabet():
    choice = rules.main_signal({"Aaa": signal(), "Zzz": signal()}, reading("Zzz > Aaa"))
    assert (choice["signal"], choice["rule"], choice["look"]) == ("Zzz", "named first", False)


def test_a_tie_is_broken_alphabetically():
    choice = rules.main_signal({"mom6": signal(), "Mom12": signal()}, reading("mom6 = Mom12"))
    assert choice["signal"] == "Mom12"
    assert "alphabetically" in choice["rule"]


@pytest.mark.parametrize("bad", [signal(rebuildable="no"), signal(rebuildable="partial"), signal(grade="3_distant")])
def test_a_first_named_signal_that_cannot_be_used_gives_way_to_the_next(bad):
    choice = rules.main_signal({"First": bad, "Second": signal(), "Third": signal(grade="2_fair")}, reading("First > Third > Second"))
    assert (choice["signal"], choice["rule"]) == ("Third", "next usable one named")


def test_one_usable_signal_needs_no_abstract():
    choice = rules.main_signal({"A": signal(rebuildable="no"), "B": signal()}, None)
    assert (choice["status"], choice["signal"]) == ("chosen", "B")


def test_no_usable_signal_or_none_named_leaves_the_pool():
    assert rules.main_signal({"A": signal(rebuildable="partial")}, None)["status"] == "none"
    assert rules.main_signal({"A": signal(), "B": signal(), "C": signal(grade="4_lack_data")}, reading("C"))["status"] == "none"


@pytest.mark.parametrize("seen", [None, reading("", source="none")])
def test_without_an_abstract_nothing_is_chosen(seen):
    choice = rules.main_signal({"A": signal(), "B": signal()}, seen)
    assert (choice["status"], choice["signal"]) == ("pending", "")


def test_a_reading_may_not_name_an_unknown_signal():
    with pytest.raises(ValueError, match="does not have"):
        rules.main_signal({"A": signal(), "B": signal()}, reading("C > A"))


def test_an_abstract_that_names_no_signal_ties_all_usable_ones():
    choice = rules.main_signal({"A": signal(rebuildable="no"), "C": signal(), "B": signal()}, reading(""))
    assert (choice["signal"], choice["rule"], choice["look"]) == ("B", "none named, tie broken alphabetically", True)


# ---------- ranking, the year rule, the family cap


def paper(name, citations, year=2000, family="trend", source="openalex"):
    return {"paper": name, "citations": citations, "year": year, "family": family, "count_source": source}


def test_ranking_and_ties():
    ranked = rules.rank([paper("b", 5, 2001), paper("a", 5, 2001), paper("c", 5, 1999), paper("d", 9)])
    assert [p["paper"] for p in ranked] == ["d", "c", "a", "b"]


def test_ranking_refuses_osap_counts():
    with pytest.raises(ValueError, match="OpenAlex or Crossref"):
        rules.rank([paper("a", 5, source="GScholarCites202509")])


@pytest.mark.parametrize("column", ["GScholarCites202509", "citations", "Return", "T-Stat", "Evidence Summary"])
def test_result_and_citation_columns_cannot_be_read(tmp_path, column):
    (tmp_path / "x.csv").write_text(f"Acronym,{column}\nA,1\n", encoding="utf-8")
    with pytest.raises(ValueError, match="must not be used"):
        make_lists.read_columns(tmp_path / "x.csv", ["Acronym", column])


def test_the_year_rule():
    assert rules.in_time(2015) and not rules.in_time(2016)
    assert rules.in_time(2015, 2014) and not rules.in_time(2015, 2016)


def test_the_family_cap_and_empty_places():
    ranked = rules.rank([paper(f"t{n}", 100 - n) for n in range(5)] + [paper("c", 1, family="calendar")])
    listed, reserves = rules.capped_split(ranked, places=5)
    assert [p["paper"] for p in listed] == ["t0", "t1", "t2", "c"]
    assert [p["paper"] for p in reserves] == ["t3", "t4"]
    with pytest.raises(ValueError, match="unknown family"):
        rules.capped_split([paper("x", 1, family="other")])


def test_the_cap_rises_for_all_families_until_the_places_are_full():
    ranked = rules.rank([paper(f"t{n}", 100 - n) for n in range(6)] + [paper(f"c{n}", 50 - n, family="calendar") for n in range(4)])
    listed, reserves, cap = rules.raised_cap_split(ranked, places=8)
    assert cap == 4
    assert [p["paper"] for p in listed] == ["t0", "t1", "t2", "t3", "c0", "c1", "c2", "c3"]
    assert [p["paper"] for p in reserves] == ["t4", "t5"]


def test_the_cap_stays_when_the_places_fill_and_stops_when_candidates_run_out():
    ranked = rules.rank([paper(f"t{n}", 100 - n) for n in range(5)])
    assert rules.raised_cap_split(ranked, places=3) == (*rules.capped_split(ranked, places=3), 3)
    listed, reserves, cap = rules.raised_cap_split(ranked, places=9)
    assert (len(listed), reserves, cap) == (5, [], 5)


def test_data_needs_while_a_signal_is_pending():
    def needs(*lists):
        signals = {f"S{n}": {**signal(), "needs": part} for n, part in enumerate(lists)}
        return make_lists.data_needs({"signals": signals}, {"signal": ""})

    assert needs(["daily data"], ["daily data"]) == (["daily data"], "yes")
    assert needs([], []) == (["none of these"], "no")
    assert needs(["annual accounts"], []) == ("pending", "no")
    assert needs(["daily data"], []) == ("pending", "pending")


def test_ids_get_letters_only_when_needed():
    ids = rules.paper_ids([("x", "fama", 1992), ("z", "ang", 2006), ("y", "ang", 2006), ("w", "de bondt", 1985)])
    assert ids == {"x": "fama1992", "y": "ang2006a", "z": "ang2006b", "w": "debondt1985"}


# ---------- matching


def work(names, year=2000, title="A title", number=1, citations=3):
    return {"id": f"https://openalex.org/W{number}", "doi": None, "display_name": title, "publication_year": year, "cited_by_count": citations,
            "authorships": [{"raw_author_name": n, "author": {"display_name": n}} for n in names], "primary_location": None}


def test_matching_needs_first_author_year_and_all_named_authors():
    good = work(["Ľuboš Pástor", "Robert F. Stambaugh Jr."])
    others = [work(["Robert Stambaugh", "Lubos Pastor"]), work(["Lubos Pastor"]), work(["L. Pastor", "R. Stambaugh"], year=2003), work(["L. Pastor", "P. Veronesi"]), work([])]
    assert matching.candidates("Pastor and Stambaugh", 2001, [good, *others]) == [good]


def test_matching_reads_whole_surnames_only():
    assert not matching.candidates("Ang et al.", 2000, [work(["Eric Chang", "X"]), work(["Xin Huang", "Y"])])
    assert len(matching.candidates("Ang et al.", 2000, [work(["Andrew Ang", "X"])])) == 1
    assert len(matching.candidates("De Bondt and Thaler", 2000, [work(["Werner F. M. De BONDT", "Richard Thaler"])])) == 1
    assert len(matching.candidates("Brennan, Chordia, Subra", 2000, [work(["M. Brennan", "T. Chordia", "A. Subrahmanyam"])])) == 1


def test_a_given_title_must_fit():
    works = [work(["A. Able"], title="Cold Days: Part One"), work(["A. Able"], title="Warm Days")]
    assert matching.candidates("Able", 2000, works, "Cold days") == works[:1]


def test_two_fitting_works_are_reported_and_not_guessed():
    wanted = [{"list": "stock", "paper": "Able 2000", "authors": "Able", "year": 2000, "journal": "JF"}]
    works = {"JF": [work(["A. Able"], number=1), work(["A. Able"], number=2)]}
    pulled, unmatched = make_lists.match_all(wanted, works, {}, {})
    assert not pulled and "W1" in unmatched[0]["candidates"] and "W2" in unmatched[0]["candidates"]
    hand = {"Able 2000": {"openalex_id": "W2", "authors_corrected": "", "reason": "title"}}
    pulled, unmatched = make_lists.match_all(wanted, works, {"W2": works["JF"][1]}, hand)
    assert (pulled[0]["openalex_id"], pulled[0]["match"]) == ("W2", "by hand") and not unmatched


# ---------- both files, end to end


def write(path, header, *rows):
    with open(path, "w", encoding="utf-8", newline="") as handle:
        csv.writer(handle).writerows([header, *rows])


@pytest.fixture
def inputs(tmp_path):
    """Six entries: one article cited in two ways, one pending, one too late, one unmatched, one shared with the market list."""
    doc = ["Acronym", "Cat.Signal", "Authors", "Year", "Journal", "Signal Rep Quality", "T-Stat", "GScholarCites202509"]
    write(tmp_path / "doc.csv", doc,
          ["SigB", "Predictor", "Able and Baker", "2000", "JF", "1_good", "9", "1"], ["SigA", "Predictor", "Able et al.", "2000", "JF", "1_good", "1", "1"],
          ["P1", "Predictor", "Cole", "1999", "JF", "1_good", "1", "99999"], ["P2", "Predictor", "Cole", "1999", "JF", "2_fair", "1", "99999"],
          ["Late", "Predictor", "Dunn", "2016", "JF", "1_good", "1", "1"], ["Lost", "Predictor", "Eddy", "1980", "WP", "1_good", "1", "1"],
          ["Ind", "Predictor", "Frey", "1999", "JF", "1_good", "1", "1"], ["No", "Placebo", "Gray", "1999", "JF", "1_good", "1", "1"])
    needs = ["Acronym", "needs_daily_crsp", "needs_quarterly_compustat", "needs_annual_compustat", "needs_other_available", "rebuildable"]
    write(tmp_path / "needs.csv", needs, *[[a, "no", "no", "yes" if a == "SigA" else "no", "", "yes"] for a in ("SigA", "SigB", "P1", "P2", "Late", "Lost", "Ind")])
    lists = tmp_path / "lists"
    lists.mkdir()
    write(lists / "openalex_pull.csv", make_lists.PULL_COLUMNS,
          *[[k, p, w, "", p, y, "J", c, "openalex", "automatic", ""] for k, p, w, y, c in [
              ("stock", "Able and Baker 2000", "W1", 2000, 50), ("stock", "Able et al. 2000", "W1", 2000, 50), ("stock", "Cole 1999", "W2", 1999, 70),
              ("stock", "Dunn 2016", "W3", 2016, 500), ("stock", "Frey 1999", "W4", 1999, 10), ("market", "Frey 1999", "W4", 1999, 10), ("market", "Hale 1999", "W5", 1999, 5)]])
    (lists / "openalex_pull_info.yaml").write_text("pulled_on: '2000-01-01'\n", encoding="utf-8")
    write(lists / "match_decisions.csv", ["paper", "authors_corrected", "openalex_id", "reason"])
    write(lists / "signal_notes.csv", ["acronym", "kind", "note"], ["SigA", "note", "a note"], ["Ind", "warning", "careful"])
    write(lists / "unusable_data.csv", ["acronym", "reason"])
    write(lists / "abstract_readings.csv", ["paper", "source", "read_on", "order", "clear", "evidence"], ["Able and Baker 2000", "openalex", "2000-01-01", "SigB = SigA", "yes", "few words"])
    columns = ["authors", "year", "journal", "title", "family", "gives_rule", "rule_note", "data_ok", "series", "data_note", "full_text", "full_text_note", "changes", "changes_note", "notes"]
    write(lists / "market_candidates.csv", columns, *[[a, 1999, "JF", "T", "trend", "yes", "", "yes", "S", "", "read", "", "check", "", ""] for a in ("Frey", "Hale")])
    write_answers(tmp_path)
    return tmp_path


def write_answers(folder, *answers, status="draft"):
    text = yaml.safe_dump({"status": status, "answers": list(answers)}, sort_keys=False)
    (folder / "lists" / "owner_answers.yaml").write_text(text, encoding="utf-8")


def answer(paper, point, **changes):
    row = {"paper": paper, "point": point, "answer": "Yes.", "reason": "It fits.", "decided_by": "the owner", "date": "2000-01-02", "words": "fine"}
    return {**row, **changes}


def build(inputs):
    return make_lists.build(inputs / "doc.csv", inputs / "needs.csv", inputs / "lists")


@pytest.fixture
def unclear(inputs):
    """The same, with a main signal that needs a look and a market rule with an open point."""
    lists = inputs / "lists"
    write(lists / "abstract_readings.csv", ["paper", "source", "read_on", "order", "clear", "evidence"], ["Able and Baker 2000", "openalex", "2000-01-01", "SigB = SigA", "no", "few words"])
    text = (lists / "market_candidates.csv").read_text(encoding="utf-8")
    assert "Hale,1999,JF,T,trend,yes,," in text
    (lists / "market_candidates.csv").write_text(text.replace("Hale,1999,JF,T,trend,yes,,", "Hale,1999,JF,T,trend,yes,one rule must be named,"), encoding="utf-8")
    return inputs


def test_an_open_point_stays_open_without_an_answer(unclear):
    stock, market = build(unclear)
    assert stock["papers"][1]["flags"] == ["main signal needs a human look"] and "answered" not in stock["papers"][1]
    assert market["papers"][0]["rule"] == "one rule must be named" and "answered" not in market["papers"][0]


def test_an_answered_point_is_no_longer_flagged(unclear):
    write_answers(unclear, answer("able2000", "main signal needs a human look"), answer("hale1999", "one rule must be named", answer="The first."))
    stock, market = build(unclear)
    assert stock["papers"][1]["flags"] == [] and stock["counts"]["flags_in_list"] == {"main signal pending: no abstract": 1}
    shown = {"point": "one rule must be named", "answer": "The first.", "decided_by": "the owner", "date": "2000-01-02"}
    assert market["papers"][0]["rule"] is None and market["papers"][0]["answered"] == [shown]


@pytest.mark.parametrize("row, words", [
    (answer("hale1999", "one rule must be named!"), "fits no open point"), (answer("hale1998", "one rule must be named"), "fits no open point"),
    (answer("hale1999", "one rule must be named", answer=" "), "empty line"), (answer("hale1999", "one rule must be named", date="May"), "May"),
    ({"paper": "hale1999", "point": "one rule must be named"}, "must have exactly")])
def test_an_answer_with_a_slip_is_refused_and_nothing_is_written(unclear, row, words):
    write_answers(unclear, row)
    with pytest.raises(ValueError, match=words):
        build(unclear)
    assert not (unclear / "lists" / "market_papers.yaml").exists()


def test_only_the_market_list_can_become_final(inputs):
    write_answers(inputs, status="final")
    stock, market = build(inputs)
    assert (stock["status"], market["status"]) == ("draft", "final")
    assert "draft" not in (inputs / "lists" / "market_papers.yaml").read_text(encoding="utf-8")
    assert (inputs / "lists" / "stock_papers.yaml").read_text(encoding="utf-8").startswith("# Built and tested on made-up data. Not part of version 1.\n")


def test_the_answer_on_the_family_cap_names_the_cap_it_accepts():
    def amendment(cap, *answers, places=4):
        rows = [market_row(authors=f"T{n}", paper=f"T{n}", year=2000, journal="JF", family="trend", series="S", notes="") for n in range(6)]
        pull = {row["paper"]: {"openalex_id": row["paper"], "openalex_year": 2000, "citations": 9 - n, "count_source": "openalex", "match": "automatic", "doi": ""} for n, row in enumerate(rows)}
        made = make_lists.build_market(rows, pull, {}, {row["paper"]: row["paper"] for row in rows}, places, make_lists.Answers(answers))
        assert made["amendment"]["cap_used"] == cap
        return made["amendment"]["status"]

    yes = answer("market list", "the family cap rises from 3 to 4")
    assert amendment(4) == "awaiting the owner's confirmation"
    assert amendment(4, yes) == "accepted, the owner"
    assert amendment(5, yes, places=5) == "awaiting the owner's confirmation"
    assert amendment(3, places=3) == "not needed"


def test_build_writes_both_lists(inputs):
    stock, market = make_lists.build(inputs / "doc.csv", inputs / "needs.csv", inputs / "lists")
    assert yaml.safe_load((inputs / "lists" / "stock_papers.yaml").read_text(encoding="utf-8")) == stock
    assert (stock["status"], market["status"]) == ("draft", "draft")
    assert [(p["rank"], p["id"], p["main_signal"]) for p in stock["papers"]] == [(1, "cole1999", "pending"), (2, "able2000", "SigA"), (3, "frey1999", "Ind")]
    assert stock["papers"][0]["flags"] == ["main signal pending: no abstract"]
    assert stock["papers"][1]["needs"] == ["annual accounts"] and stock["papers"][1]["data_note"] == "a note" and stock["papers"][1]["data_warning"] is None
    assert stock["papers"][2]["needs"] == ["none of these"] and stock["papers"][2]["data_warning"] == "careful"
    assert {p["needs_full_daily_stock_file"] for p in stock["papers"] + market["papers"]} == {"no"}
    assert stock["counts"]["osap_entries"] == 6 and stock["counts"]["papers"] == 5
    assert stock["counts"]["flagged_papers_in_list"] == 1
    assert [p["paper"] for p in stock["left_out"]] == ["Dunn 2016", "Eddy 1980"] and "cannot be ranked" in stock["left_out"][1]["reason"]
    assert [p["id"] for p in market["papers"]] == ["hale1999"]
    assert "already in the stock list" in market["left_out"][0]["reason"]
    assert market["counts"]["empty_places"] == 14


def test_a_signal_on_unusable_data_gives_way_to_the_next(inputs):
    write(inputs / "lists" / "unusable_data.csv", ["acronym", "reason"], ["SigA", "terms"])
    stock, _ = make_lists.build(inputs / "doc.csv", inputs / "needs.csv", inputs / "lists")
    assert stock["papers"][1]["main_signal"] == "SigB"


def test_building_twice_gives_the_same_bytes(inputs):
    lists = inputs / "lists"
    make_lists.build(inputs / "doc.csv", inputs / "needs.csv", lists)
    first = {p.name: p.read_bytes() for p in lists.iterdir()}
    make_lists.build(inputs / "doc.csv", inputs / "needs.csv", lists)
    assert {p.name: p.read_bytes() for p in lists.iterdir()} == first


def market_row(**changes):
    row = {"gives_rule": "yes", "rule_note": "", "year": 2015, "openalex_year": 2015, "data_ok": "yes", "data_note": "", "full_text": "read", "full_text_note": "", "changes": "check", "changes_note": ""}
    return {**row, **changes}


@pytest.mark.parametrize("changes, word", [
    ({}, ""), ({"full_text": "listed, not opened"}, ""), ({"gives_rule": "no"}, "not a strategy"), ({"year": 2016}, "120 months"),
    ({"data_ok": "no"}, "data"), ({"full_text": "none found"}, "full text"), ({"changes": "too few"}, "position changes")])
def test_market_screens(changes, word):
    reason = rules.market_screen(market_row(**changes))
    assert word in reason if word else reason == ""


def test_the_network_helper_only_talks_to_the_two_services():
    with pytest.raises(ValueError, match="not an allowed service"):
        openalex.get_json("https://example.org/works")
