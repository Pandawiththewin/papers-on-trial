"""The written rules of version 1: what they say, and that the files and pages around them say the same."""

import re
from pathlib import Path

import pytest
import yaml

from pot.protocol.freeze_set import files_of, load_freeze_set
from pot.stats.verdict import LABELS, NO_PROFIT_AFTER_COSTS
from pot.trial.anchor import FAIL

NOT_IN_VERSION_1 = "# Built and tested on made-up data. Not part of version 1."


def rules(name):
    return yaml.safe_load(Path("protocol", name).read_text(encoding="utf-8"))


SCOPE, FALLBACK, REPLACING = rules("scope.yaml"), rules("fallback_rule.yaml"), rules("no_replacement_rule.yaml")
LIST = yaml.safe_load(Path(SCOPE["list"]).read_text(encoding="utf-8"))
DESIGN = Path("docs/superpowers/specs/2026-12-30-papers-on-trial-design.md").read_text(encoding="utf-8")


def test_the_scope_is_the_fifteen_papers_of_the_market_list():
    assert SCOPE["papers"] == SCOPE["luck_adjustment_family"] == len(LIST["papers"]) == 15
    assert SCOPE["data"] == "public" and str(SCOPE["decided_on"]) == "2027-01-01"


def test_four_outcomes_can_occur_and_the_fifth_cannot():
    assert SCOPE["outcomes_that_cannot_occur"] == [NO_PROFIT_AFTER_COSTS]
    assert set(SCOPE["possible_outcomes"]) == set(LABELS) - {NO_PROFIT_AFTER_COSTS} and len(SCOPE["possible_outcomes"]) == 4


def test_a_failed_rebuild_ends_as_not_tested_and_stays_in_the_count():
    assert (FALLBACK["max_check_runs"], FALLBACK["failed_means"], FALLBACK["after_the_last_failed_run"]) == (3, FAIL, "not_tested")
    assert FALLBACK["not_tested_stays_in_the_count"] is SCOPE["not_tested_stays_in_the_count"] is True
    assert REPLACING["a_failed_rebuild_is_replaced"] is False


def test_nothing_is_replaced_after_the_freeze_or_because_of_a_result():
    assert REPLACING["replace_before_the_freeze"] is True and REPLACING["reason_is_recorded"] is True
    assert REPLACING["replace_after_the_freeze"] is False and REPLACING["a_result_is_a_reason"] is False


@pytest.mark.parametrize("name", ["fallback_rule.yaml", "no_replacement_rule.yaml"])
def test_the_page_a_rule_points_to_has_that_part(name):
    (page, heading), = re.findall(r'^# In words: (\S+), "(.+)"\.$', Path("protocol", name).read_text(encoding="utf-8"), re.MULTILINE)
    assert f"\n## {heading}\n" in Path(page).read_text(encoding="utf-8")


def test_the_freeze_holds_the_rules_of_version_1_and_nothing_that_is_marked_as_outside_it():
    held = {file for entry in load_freeze_set(".").entries for file in files_of(".", entry)}
    assert {"protocol/scope.yaml", "protocol/fallback_rule.yaml", "protocol/no_replacement_rule.yaml", SCOPE["list"]} <= held
    marked = [file for file in held if Path(file).read_text(encoding="utf-8").startswith(NOT_IN_VERSION_1)]
    assert marked == []


def test_every_file_outside_version_1_says_so_in_its_first_line():
    files = ["protocol/cost_rules.yaml", "protocol/fundamentals_rules.yaml", "protocol/lists/stock_papers.yaml", "pot/trial/sensitivity.py"]
    files += [path.as_posix() for folder in ("pot/costs", "pot/fundamentals") for path in Path(folder).glob("*.py")]
    assert [file for file in files if Path(file).read_text(encoding="utf-8").split("\n")[0] != NOT_IN_VERSION_1] == []


def test_the_disclosure_speaks_of_every_market_paper():
    text = Path("protocol/disclosure.md").read_text(encoding="utf-8")
    part = text.split("## Seen about the market papers")[1].split("\n## ")[0]
    named = [(re.split(r",| and ", paper["authors"])[0], str(paper["year"])) for paper in LIST["papers"] + LIST["reserves"]]
    assert len(named) == 18
    assert [name for name in named if not re.search(rf"{name[0]}[^;|()0-9]*{name[1]}", part)] == []


def test_the_design_opens_with_the_cut_and_ends_with_its_table():
    assert "version 1 was cut to the 15 whole-market papers" in DESIGN.split("\n")[2]
    last = DESIGN.split("**2027-01-01, before any result on real data existed: the scope of version 1.**")[1]
    for file in ("scope.yaml", "fallback_rule.yaml", "no_replacement_rule.yaml"):
        assert f"`protocol/{file}`" in last
