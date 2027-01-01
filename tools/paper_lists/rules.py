"""The list rules of the design (section 4) as plain functions: no files, no network."""

COUNT_SOURCES = ("openalex", "crossref")
GOOD_GRADES = ("1_good", "2_fair")
LAST_YEAR = 2015  # published in or before this year: 120 months after publication exist through December 2025
STOCK_PLACES = 85
MARKET_PLACES = 15
FAMILY_CAP = 3
FAMILIES = ("calendar", "announcement", "trend", "risk-managed", "predictor timing", "portfolio momentum")


def alphabetical(acronyms) -> list[str]:
    return sorted(acronyms, key=lambda a: (a.casefold(), a))


def parse_order(text: str) -> list[list[str]]:
    """'B = A > C' as [[A, B], [C]]: signals in the order the abstract names them, ties in alphabetical order."""
    return [alphabetical(a.strip() for a in step.split("=")) for step in text.split(">") if step.strip()]


def main_signal(signals: dict[str, dict], reading: dict | None) -> dict:
    """Design rule 2. `signals`: acronym -> {rebuildable, grade}. `reading`: the order of naming read in the abstract.

    Returns status (chosen, pending or none), the signal, the rule that decided, and whether a person should look.
    """
    usable = alphabetical(a for a, s in signals.items() if s["rebuildable"] == "yes" and s["grade"] in GOOD_GRADES)
    if not usable:
        return {"status": "none", "signal": "", "rule": "no signal is both rebuildable and graded good or fair", "look": False}
    if len(usable) == 1:
        return {"status": "chosen", "signal": usable[0], "rule": "only usable signal", "look": False}
    if reading is None or reading["source"] == "none":
        return {"status": "pending", "signal": "", "rule": "pending: no abstract", "look": True}
    steps = parse_order(reading["order"])
    unknown = [a for step in steps for a in step if a not in signals]
    if unknown:
        raise ValueError(f"the reading names signals the paper does not have: {unknown}")
    if not steps:  # the abstract names no signal of this paper: all usable ones are tied
        return {"status": "chosen", "signal": usable[0], "rule": "none named, tie broken alphabetically", "look": True}
    for place, step in enumerate(steps):
        fit = [a for a in step if a in usable]
        if fit:
            rule = "named first" if place == 0 else "next usable one named"
            if len(step) > 1:
                rule += ", tie broken alphabetically"
            return {"status": "chosen", "signal": fit[0], "rule": rule, "look": reading["clear"] != "yes"}
    return {"status": "none", "signal": "", "rule": "the abstract names no usable signal", "look": True}


def rank(papers: list[dict]) -> list[dict]:
    """Most cited first. Equal counts: the earlier paper first, then the name. Only counts from OpenAlex or Crossref."""
    for paper in papers:
        if paper.get("count_source") not in COUNT_SOURCES:
            raise ValueError(f"{paper['paper']}: citations must come from OpenAlex or Crossref, not {paper.get('count_source')!r}")
    return sorted(papers, key=lambda p: (-p["citations"], p["year"], p["paper"]))


def in_time(*years: int) -> bool:
    """The 2015 cut. Where the sources give different years, the latest one has to pass."""
    return max(years) <= LAST_YEAR


def split(ranked: list[dict], places: int) -> tuple[list[dict], list[dict]]:
    return ranked[:places], ranked[places:]


def capped_split(ranked: list[dict], places: int = MARKET_PLACES, cap: int = FAMILY_CAP) -> tuple[list[dict], list[dict]]:
    """Fill the places in rank order, never more than `cap` from one family; everything else is a reserve, in order.

    Places stay empty rather than breaking the cap.
    """
    listed, reserves, used = [], [], {}
    for paper in ranked:
        family = paper["family"]
        if family not in FAMILIES:
            raise ValueError(f"{paper['paper']}: unknown family {family!r}")
        if len(listed) < places and used.get(family, 0) < cap:
            used[family] = used.get(family, 0) + 1
            listed.append(paper)
        else:
            reserves.append(paper)
    return listed, reserves


def raised_cap_split(ranked: list[dict], places: int = MARKET_PLACES, cap: int = FAMILY_CAP) -> tuple[list[dict], list[dict], int]:
    """Amendment awaiting the owner's confirmation: while places stay empty and reserves remain, raise the cap by one for all families and start again."""
    listed, reserves = capped_split(ranked, places, cap)
    while len(listed) < places and reserves:
        cap += 1
        listed, reserves = capped_split(ranked, places, cap)
    return listed, reserves, cap


def market_screen(paper: dict) -> str:
    """Why a market paper is out, or '' if it passes every screen that can be decided without running anything."""
    if paper["gives_rule"] != "yes":
        return f"not a strategy candidate: {paper['rule_note']}"
    if not in_time(paper["year"], paper["openalex_year"]):
        return "fewer than 120 months after publication"
    if paper["data_ok"] != "yes":
        return f"data: {paper['data_note']}"
    if paper["full_text"] == "none found":
        return f"no readable full text found: {paper['full_text_note']}"
    if paper["changes"] == "too few":
        return f"fewer than 20 position changes after publication: {paper['changes_note']}"
    return ""


def paper_ids(papers: list[tuple[str, str, int]]) -> dict[str, str]:
    """(name, first author, year) -> id such as 'fama1992', with a, b, ... where two papers would share one."""
    groups: dict[str, list[str]] = {}
    for name, author, year in papers:
        groups.setdefault(f"{author.replace(' ', '')}{year}", []).append(name)
    ids = {}
    for base, names in groups.items():
        for letter, name in zip("abcdefghijklmnopqrstuvwxyz", sorted(names)):
            ids[name] = base + (letter if len(names) > 1 else "")
    return ids
