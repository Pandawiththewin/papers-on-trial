"""Build the draft lists of papers (design, section 4). See docs/paper-lists.md.

  refresh   ask OpenAlex again and rewrite openalex_pull.csv, its date and unmatched.csv in protocol/lists (uses the network)
  abstracts save the abstracts a person has to read, outside the repository (uses the network)
  build     rewrite stock_papers.yaml, market_papers.yaml and main_signals.csv from the saved files (no network)

The answers to open points are in owner_answers.yaml: build takes an answered point off the lists' open points.
"""

import argparse
import csv
import datetime
import sys
from collections import Counter
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))

import matching  # noqa: E402
import openalex  # noqa: E402
import rules  # noqa: E402

REPO = Path(__file__).resolve().parents[2]
LISTS = REPO / "protocol" / "lists"
ANSWER_KEYS = ("paper", "point", "answer", "reason", "decided_by", "date", "words")
LOOK = "main signal needs a human look"
WHOLE_LIST = "market list"  # stands in the place of a paper's id for a point about the market list itself
NOT_IN_VERSION_1 = "Built and tested on made-up data. Not part of version 1."
PULL_COLUMNS = ["list", "paper", "openalex_id", "doi", "title", "openalex_year", "journal", "citations", "count_source", "match", "match_note"]
# Results and OSAP's own citation counts: never read, so they cannot influence a choice.
FORBIDDEN = {"return", "t-stat", "evidence summary", "predictability in op", "citations", "gscholarcites"}


# ---------- reading and writing


def read_columns(path: Path, columns: list[str]) -> list[dict]:
    """Only the named columns. Result columns and OSAP's citation counts are refused by name."""
    for column in columns:
        if column.lower() in FORBIDDEN or column.lower().startswith("gscholar"):
            raise ValueError(f"column {column!r} must not be used for the lists")
    with open(path, encoding="utf-8-sig", newline="") as handle:
        return [{c: row[c].strip() for c in columns} for row in csv.DictReader(handle)]


def read_table(path: Path) -> list[dict]:
    with open(path, encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def write_table(path: Path, columns: list[str], rows: list[dict]) -> None:
    with open(path, "w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, columns, lineterminator="\n", extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def write_yaml(path: Path, comment: str, content: dict) -> None:
    text = yaml.safe_dump(content, sort_keys=False, allow_unicode=True, width=1000)
    path.write_text("".join(f"# {line}\n" for line in comment.splitlines()) + text, encoding="utf-8", newline="\n")


# ---------- inputs


def stock_candidates(signal_doc: Path, predictor_needs: Path, folder: Path = LISTS) -> dict[str, dict]:
    """The papers behind OSAP's predictors, each with its signals, what they need and how OSAP grades them.

    Signals in unusable_data.csv need data the project may not use, so they do not count as rebuildable.
    """
    unusable = {row["acronym"] for row in read_table(folder / "unusable_data.csv")}
    needs = {row["Acronym"]: row for row in read_columns(predictor_needs, ["Acronym", "needs_daily_crsp", "needs_quarterly_compustat", "needs_annual_compustat", "needs_other_available", "rebuildable"])}
    papers: dict[str, dict] = {}
    for row in read_columns(signal_doc, ["Acronym", "Cat.Signal", "Authors", "Year", "Journal", "Signal Rep Quality"]):
        if row["Cat.Signal"] != "Predictor":
            continue
        name = f"{row['Authors']} {row['Year']}"
        paper = papers.setdefault(name, {"paper": name, "authors": row["Authors"], "year": int(row["Year"]), "journal": row["Journal"], "signals": {}})
        need = needs[row["Acronym"]]
        kinds = [("annual accounts", "needs_annual_compustat"), ("quarterly accounts", "needs_quarterly_compustat"), ("daily data", "needs_daily_crsp")]
        paper["signals"][row["Acronym"]] = {
            "rebuildable": "no" if row["Acronym"] in unusable else need["rebuildable"],
            "grade": row["Signal Rep Quality"],
            "needs": [label for label, column in kinds if need[column] == "yes"],
            "other": need["needs_other_available"],
        }
    return papers


def market_candidates(folder: Path) -> list[dict]:
    rows = read_table(folder / "market_candidates.csv")
    for row in rows:
        row["year"] = int(row["year"])
        row["paper"] = f"{row['authors']} {row['year']}"
    twice = {name for name, n in Counter(row["paper"] for row in rows).items() if n > 1}
    for row in rows:
        if row["paper"] in twice:
            row["paper"] += f" ({row['journal']})"
    return rows


def hand_matches(folder: Path) -> dict[str, dict]:
    return {row["paper"]: row for row in read_table(folder / "match_decisions.csv")}


class Answers:
    """The answers of owner_answers.yaml, by paper id and the exact words of the open point."""

    def __init__(self, rows: list[dict] = (), status: str = "draft"):
        self.status, self.rows, self.used = status, {}, set()
        for row in rows:
            if not isinstance(row, dict) or set(row) != set(ANSWER_KEYS):
                raise ValueError(f"an answer must have exactly {', '.join(ANSWER_KEYS)}")
            row = {**row, "date": str(row["date"])}
            if not all(isinstance(row[key], str) and row[key].strip() for key in ANSWER_KEYS if key != "words"):
                raise ValueError(f"an answer for {row['paper']} has an empty line; only words may be empty")
            datetime.date.fromisoformat(row["date"])
            if (row["paper"], row["point"]) in self.rows:
                raise ValueError(f"two answers for {row['paper']}: {row['point']}")
            self.rows[row["paper"], row["point"]] = row

    def take(self, paper: str, point: str | None) -> dict | None:
        """What the list shows for an answered point, or None while it is open."""
        row = self.rows.get((paper, point))
        if row is None:
            return None
        self.used.add((paper, point))
        return {key: row[key] for key in ("point", "answer", "decided_by", "date")}

    def check_all_used(self) -> None:
        """An answer that fits no open point has a slip in it, or its question is gone. Either way a person must look."""
        for paper, point in self.rows:
            if (paper, point) not in self.used:
                raise ValueError(f"the answer for {paper} fits no open point of the lists: {point}")


def read_answers(folder: Path) -> Answers:
    raw = yaml.safe_load((folder / "owner_answers.yaml").read_text(encoding="utf-8"))
    if set(raw) != {"status", "answers"} or raw["status"] not in ("draft", "final"):
        raise ValueError("owner_answers.yaml must hold status (draft or final) and answers")
    return Answers(raw["answers"] or [], raw["status"])


# ---------- refresh


def year_blocks(years: set[int]) -> list[list[int]]:
    """Runs of neighbouring years, at most ten long, so that each run is one query."""
    blocks: list[list[int]] = []
    for year in sorted(years):
        if blocks and year == blocks[-1][-1] + 1 and len(blocks[-1]) < 10:
            blocks[-1].append(year)
        else:
            blocks.append([year])
    return blocks


def match_all(wanted: list[dict], works: dict[str, list[dict]], chosen: dict[str, dict], by_hand: dict[str, dict]) -> tuple[list[dict], list[dict]]:
    """One row per matched paper, and one per paper without a certain match."""
    pulled, unmatched = [], []
    for paper in wanted:
        hand = by_hand.get(paper["paper"], {})
        authors = hand.get("authors_corrected") or paper["authors"]
        fits = matching.candidates(authors, paper["year"], works.get(paper["journal"], []), paper.get("title", ""))
        if hand.get("openalex_id"):
            work = chosen.get(hand["openalex_id"])
        else:
            work = fits[0] if len(fits) == 1 else None
        if work is None:
            listed = "; ".join(f"{openalex.short_id(w['id'])}: {w['display_name']} ({w['publication_year']}, {w['cited_by_count']} citations)" for w in fits)
            unmatched.append({**paper, "reason": "several works fit" if fits else "no work with this first author, year and journal", "candidates": listed})
            continue
        pulled.append({
            "list": paper["list"], "paper": paper["paper"], "openalex_id": openalex.short_id(work["id"]),
            "doi": (work["doi"] or "").removeprefix("https://doi.org/"), "title": work["display_name"],
            "openalex_year": work["publication_year"], "journal": matching.journal_of(work), "citations": work["cited_by_count"],
            "count_source": "openalex", "match": "by hand" if hand else "automatic", "match_note": hand.get("reason", ""),
        })
    return pulled, unmatched


def refresh(signal_doc: Path, predictor_needs: Path, raw: Path, folder: Path = LISTS) -> None:
    raw = outside(raw)
    today = raw.name
    wanted = [{"list": "stock", "paper": p["paper"], "authors": p["authors"], "year": p["year"], "journal": p["journal"]} for p in stock_candidates(signal_doc, predictor_needs, folder).values()]
    wanted += [{"list": "market", **{k: row[k] for k in ("paper", "authors", "year", "journal", "title")}} for row in market_candidates(folder)]
    years: dict[str, set[int]] = {}
    for paper in wanted:
        if paper["journal"] in matching.JOURNALS:
            years.setdefault(paper["journal"], set()).update(range(paper["year"] - 1, paper["year"] + 2))
    works: dict[str, list[dict]] = {}
    for journal, needed in sorted(years.items()):
        found = {w["id"]: w for issn in matching.JOURNALS[journal] for block in year_blocks(needed) for w in openalex.journal_works(issn, block, raw)}
        works[journal] = list(found.values())
        print(f"{journal}: {len(found)} works")
    by_hand = hand_matches(folder)
    ids = sorted({row["openalex_id"] for row in by_hand.values() if row["openalex_id"]})
    chosen = {openalex.short_id(w["id"]): w for w in openalex.works_by_id(ids, raw)}
    pulled, unmatched = match_all(wanted, works, chosen, by_hand)
    write_table(folder / "openalex_pull.csv", PULL_COLUMNS, pulled)
    write_yaml(folder / "openalex_pull_info.yaml", "When openalex_pull.csv was made.", {"service": "api.openalex.org", "pulled_on": today, "works": len(pulled)})
    write_table(folder / "unmatched.csv", ["list", "paper", "journal", "reason", "candidates"], unmatched)
    print(f"{len(pulled)} matched, {len(unmatched)} not matched")


def outside(raw: Path) -> Path:
    if raw.resolve().is_relative_to(REPO):
        raise SystemExit("the folder for raw answers must be outside the repository")
    return raw / datetime.date.today().isoformat()


def save_abstracts(signal_doc: Path, predictor_needs: Path, raw: Path, folder: Path = LISTS) -> None:
    """One text file with the abstract of every paper that has two or more usable signals. Crossref is asked where OpenAlex has none."""
    raw = outside(raw)
    pull = {row["paper"]: row for row in read_table(folder / "openalex_pull.csv") if row["list"] == "stock"}
    papers = [p for p in merge_same_work(stock_candidates(signal_doc, predictor_needs, folder), pull).values() if p["paper"] in pull]
    several = [p for p in papers if rules.main_signal(p["signals"], None)["status"] == "pending"]
    texts = openalex.abstracts([pull[p["paper"]]["openalex_id"] for p in several], raw)
    parts = []
    for paper in several:
        row = pull[paper["paper"]]
        text, source = texts.get(row["openalex_id"], ""), "openalex"
        if not text and row["doi"]:
            text, source = openalex.crossref_abstract(row["doi"], raw), "crossref"
        parts.append(f"{paper['paper']} [{source if text else 'none'}] {' '.join(rules.alphabetical(paper['signals']))}\n{text}\n")
    (raw / "to_read.txt").write_text("\n".join(parts), encoding="utf-8")
    print(f"{len(several)} papers with several usable signals, see {raw / 'to_read.txt'}")


# ---------- build


def first_author(name: str, authors: str, by_hand: dict[str, dict]) -> str:
    return matching.surnames(by_hand.get(name, {}).get("authors_corrected") or authors)[0][0]


def merge_same_work(papers: dict[str, dict], pull: dict[str, dict]) -> dict[str, dict]:
    """OSAP sometimes cites one article in two ways. Entries matched to the same work become one paper."""
    merged: dict[str, dict] = {}
    for paper in sorted(papers.values(), key=lambda p: ("et al" in p["authors"], p["paper"])):
        key = pull.get(paper["paper"], {}).get("openalex_id") or paper["paper"]
        if key in merged:
            merged[key]["signals"] |= paper["signals"]
            merged[key]["also"].append(paper["paper"])
        else:
            merged[key] = {**paper, "signals": dict(paper["signals"]), "also": []}
    return {paper["paper"]: paper for paper in merged.values()}


def data_needs(paper: dict, choice: dict) -> tuple[list[str] | str, str]:
    """What the main signal needs, and whether that includes the full daily stock file.

    While the signal is pending, an answer is given only if it is the same for every usable signal.
    """
    usable = [choice["signal"]] if choice["signal"] else [a for a, s in paper["signals"].items() if s["rebuildable"] == "yes" and s["grade"] in rules.GOOD_GRADES]
    needs = [paper["signals"][a]["needs"] for a in usable]
    daily = {"yes" if "daily data" in n else "no" for n in needs}
    return (needs[0] or ["none of these"]) if all(n == needs[0] for n in needs) else "pending", daily.pop() if len(daily) == 1 else "pending"


def build_stock(papers: dict[str, dict], pull: dict[str, dict], readings: dict[str, dict], notes: dict[str, dict], ids: dict[str, str], by_hand: dict[str, dict], places: int = rules.STOCK_PLACES, answers: Answers | None = None) -> tuple[dict, list[dict]]:
    """The stock list, and the table of main-signal decisions."""
    entries, answers = len(papers), answers or Answers()
    papers = merge_same_work(papers, pull)
    decisions, pool, left_out, unmatched = [], [], [], 0
    for paper in papers.values():
        reading = readings.get(paper["paper"])
        choice = rules.main_signal(paper["signals"], reading)
        read = choice["rule"] != "only usable signal" and choice["rule"] != "no signal is both rebuildable and graded good or fair"
        decisions.append({
            "paper": paper["paper"], "considered": " ".join(rules.alphabetical(paper["signals"])),
            "usable": " ".join(rules.alphabetical(a for a, s in paper["signals"].items() if s["rebuildable"] == "yes" and s["grade"] in rules.GOOD_GRADES)),
            "chosen": choice["signal"] or choice["status"], "rule": choice["rule"], "abstract_needed": "yes" if read else "no",
            "certainty": "pending" if choice["status"] == "pending" else "needs a human look" if choice["look"] else "clear",
            "source": reading["source"] if read and reading else "", "read_on": reading["read_on"] if read and reading else "",
            "evidence": reading["evidence"] if read and reading else "",
        })
        if choice["status"] == "none":
            left_out.append({"paper": paper["paper"], "reason": choice["rule"]})
            continue
        work = pull.get(paper["paper"])
        flags, answered = [], None
        if choice["status"] == "pending":
            flags.append("main signal pending: no abstract")
        elif choice["look"]:
            answered = answers.take(ids[paper["paper"]], LOOK)
            flags += [] if answered else [LOOK]
        if work is None:
            unmatched += 1
            left_out.append({"paper": paper["paper"], "reason": "no certain record in OpenAlex or Crossref, so it cannot be ranked", "main_signal": choice["signal"] or "pending"})
            continue
        if not rules.in_time(paper["year"], int(work["openalex_year"])):
            left_out.append({"paper": paper["paper"], "reason": f"published after {rules.LAST_YEAR} (OSAP {paper['year']}, OpenAlex {work['openalex_year']})"})
            continue
        if work["match"] == "by hand":
            flags.append("match made by hand")
        signal = paper["signals"].get(choice["signal"])
        needs, daily = data_needs(paper, choice)
        note = notes.get(choice["signal"], {"kind": "", "note": ""})
        pool.append({
            "paper": paper["paper"], "year": paper["year"], "citations": int(work["citations"]), "count_source": work["count_source"],
            "row": {
                "id": ids[paper["paper"]], "authors": by_hand.get(paper["paper"], {}).get("authors_corrected") or paper["authors"], "year": paper["year"],
                "journal": paper["journal"], "doi": work["doi"] or None, "openalex_id": work["openalex_id"], "citations": int(work["citations"]),
                "main_signal": choice["signal"] or "pending",
                "needs": needs, "needs_full_daily_stock_file": daily,
                "other_inputs": (signal["other"] or None) if signal else None,
                "flags": flags, "data_warning": note["note"] if note["kind"] == "warning" else None, "data_note": note["note"] if note["kind"] == "note" else None,
                **({"answered": [answered]} if answered else {}),
            },
        })
    ranked = [{"rank": n, **p["row"]} for n, p in enumerate(rules.rank(pool), 1)]
    listed, reserves = rules.split(ranked, places)
    after_rule = sum(d["chosen"] != "none" for d in decisions)
    counts = {
        "osap_entries": entries, "papers": len(papers), "papers_matched": sum(p in pull for p in papers), "in_pool_after_main_signal_rule": after_rule,
        "without_a_certain_match": unmatched, "left_after_the_year_rule": len(ranked), "listed": len(listed), "reserves": len(reserves),
        "flagged_papers_in_list": sum(bool(p["flags"]) for p in listed), "flagged_papers_in_first_ten_reserves": sum(bool(p["flags"]) for p in reserves[:10]),
        "needs_in_list": {k: sum(k in p["needs"] for p in listed) for k in ("annual accounts", "quarterly accounts", "daily data", "none of these", "pending")},
        "full_daily_stock_file_in_list": dict(sorted(Counter(p["needs_full_daily_stock_file"] for p in listed).items())),
        "flags_in_list": dict(sorted(Counter(f for p in listed for f in p["flags"]).items())),
        "flags_in_first_ten_reserves": dict(sorted(Counter(f for p in reserves[:10] for f in p["flags"]).items())),
    }
    return {"counts": counts, "papers": listed, "reserves": reserves, "left_out": left_out}, sorted(decisions, key=lambda d: d["paper"])


def build_market(rows: list[dict], pull: dict[str, dict], stock_work_ids: dict[str, str], ids: dict[str, str], places: int = rules.MARKET_PLACES, answers: Answers | None = None) -> dict:
    """The market list. `stock_work_ids`: OpenAlex id -> paper id, for everything in the stock list or its reserves."""
    pool, left_out, answers = [], [], answers or Answers()
    for row in rows:
        work = pull.get(row["paper"])
        if work is None:
            left_out.append({"paper": row["paper"], "reason": "no certain match in OpenAlex or Crossref"})
            continue
        if work["openalex_id"] in stock_work_ids:
            left_out.append({"paper": row["paper"], "reason": f"already in the stock list or its reserves as {stock_work_ids[work['openalex_id']]}"})
            continue
        reason = rules.market_screen({**row, "openalex_year": int(work["openalex_year"])})
        if reason:
            left_out.append({"paper": row["paper"], "reason": reason, "citations": int(work["citations"])})
            continue
        flags = ["at least 20 position changes after publication: to be checked on data"]
        if row["full_text"] != "read":
            flags.append(f"full text {row['full_text']}: {row['full_text_note']}")
        if work["match"] == "by hand":
            flags.append("match made by hand")
        done = {key: answers.take(ids[row["paper"]], row[key]) for key in ("rule_note", "notes") if row[key]}
        answered = [answer for answer in done.values() if answer]
        pool.append({
            "paper": row["paper"], "year": row["year"], "citations": int(work["citations"]), "count_source": work["count_source"], "family": row["family"],
            "row": {
                "id": ids[row["paper"]], "authors": row["authors"], "year": row["year"], "journal": row["journal"], "doi": work["doi"] or None,
                "openalex_id": work["openalex_id"], "citations": int(work["citations"]), "family": row["family"], "public_series": row["series"], "needs_full_daily_stock_file": "no",
                "rule": None if done.get("rule_note") else row["rule_note"] or None, "flags": flags,
                "note": None if done.get("notes") else row["notes"] or None, **({"answered": answered} if answered else {}),
            },
        })
    ranked = rules.rank(pool)
    plain, plain_reserves = rules.capped_split(ranked, places)
    listed, reserves, cap = rules.raised_cap_split(ranked, places)
    counts = {
        "candidates": len(rows), "after_the_screens": len(pool), "listed": len(listed), "empty_places": places - len(listed), "reserves": len(reserves),
        "listed_by_family": {f: sum(p["family"] == f for p in listed) for f in rules.FAMILIES},
        "passing_by_family": {f: sum(p["family"] == f for p in pool) for f in rules.FAMILIES},
    }
    numbered = [[{"rank": n, **p["row"]} for n, p in enumerate(part, start)] for part, start in ((listed, 1), (reserves, len(listed) + 1))]
    answer = answers.take(WHOLE_LIST, f"the family cap rises from {rules.FAMILY_CAP} to {cap}")
    if cap == rules.FAMILY_CAP:
        status = "not needed"
    else:
        status = f"accepted, {answer['decided_by']}" if answer else "awaiting the owner's confirmation"
    amendment = {
        "status": status, "rule": "while fewer papers than places are listed, the family cap rises by one for all families and the ranking is applied again",
        "cap_in_the_design": rules.FAMILY_CAP, "cap_used": cap,
        "list_without_the_amendment": [p["row"]["id"] for p in plain], "reserves_without_the_amendment": [p["row"]["id"] for p in plain_reserves],
    }
    return {"amendment": amendment, "counts": counts, "papers": numbered[0], "reserves": numbered[1], "left_out": left_out}


def build(signal_doc: Path, predictor_needs: Path, folder: Path = LISTS) -> tuple[dict, dict]:
    papers, rows, by_hand = stock_candidates(signal_doc, predictor_needs, folder), market_candidates(folder), hand_matches(folder)
    saved = read_table(folder / "openalex_pull.csv")
    pulls = {kind: {row["paper"]: row for row in saved if row["list"] == kind} for kind in ("stock", "market")}
    works = {row["openalex_id"]: row for row in reversed(saved)}
    named = {}  # one id per work, whichever list it is in; papers without a match get one too
    for paper in [*papers.values(), *rows]:
        pull = pulls["market" if "title" in paper else "stock"].get(paper["paper"])
        key = pull["openalex_id"] if pull else paper["paper"]
        named.setdefault(key, (key, first_author(paper["paper"], paper["authors"], by_hand), paper["year"]))
    # letters follow the title (or the name, without a match), so they do not depend on any count
    order = {key: works[key]["title"] if key in works else key for key in named}
    by_title = rules.paper_ids([(f"{order[key]}|{key}", author, year) for key, author, year in named.values()])
    by_work = {label.rsplit("|", 1)[1]: value for label, value in by_title.items()}
    ids = {k: {p["paper"]: by_work[(pulls[k].get(p["paper"]) or {"openalex_id": p["paper"]})["openalex_id"]] for p in group} for k, group in (("stock", papers.values()), ("market", rows))}

    readings = {row["paper"]: row for row in read_table(folder / "abstract_readings.csv")}
    notes = {row["acronym"]: row for row in read_table(folder / "signal_notes.csv")}
    answers = read_answers(folder)
    stock, decisions = build_stock(papers, pulls["stock"], readings, notes, ids["stock"], by_hand, answers=answers)
    in_stock = {p["openalex_id"]: p["id"] for p in stock["papers"] + stock["reserves"]}
    market = build_market(rows, pulls["market"], in_stock, ids["market"], answers=answers)
    answers.check_all_used()

    info = yaml.safe_load((folder / "openalex_pull_info.yaml").read_text(encoding="utf-8"))
    head = {"citations_from": "OpenAlex", "pulled_on": info["pulled_on"]}
    # the stock list stays a draft: it is not part of version 1, and the freeze does not hold it
    stock, market = {"status": "draft", **head, **stock}, {"status": answers.status, **head, **market}
    made = "Written by tools/paper_lists/make_lists.py from written rules (design, section 4). Do not edit by hand: change an input and run it again."
    draft = "Status: draft, for review. Nothing here is frozen."
    write_yaml(folder / "stock_papers.yaml", f"{NOT_IN_VERSION_1}\nThe stock-picking papers.\n{made}\n{draft}", stock)
    write_yaml(folder / "market_papers.yaml", f"The whole-market papers.\n{made}\n{draft if answers.status == 'draft' else 'Status: final.'}", market)
    write_table(folder / "main_signals.csv", ["paper", "considered", "usable", "chosen", "rule", "abstract_needed", "certainty", "source", "read_on", "evidence"], decisions)
    return stock, market


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=["build", "refresh", "abstracts"])
    parser.add_argument("--signal-doc", type=Path, required=True, help="OSAP's SignalDoc.csv")
    parser.add_argument("--predictor-needs", type=Path, required=True, help="predictor_data_needs.csv")
    parser.add_argument("--raw", type=Path, help="refresh and abstracts: folder outside the repository for the raw answers")
    args = parser.parse_args(argv)
    if args.action != "build":
        if args.raw is None:
            parser.error(f"{args.action} needs --raw")
        (refresh if args.action == "refresh" else save_abstracts)(args.signal_doc, args.predictor_needs, args.raw)
    else:
        stock, market = build(args.signal_doc, args.predictor_needs)
        print("stock:", stock["counts"])
        print("market:", market["counts"])


if __name__ == "__main__":
    main()
