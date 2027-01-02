"""The pages a visitor reads first keep to the scope of version 1 and to the project's plain style."""

from pathlib import Path

import pytest

PAGES = {name: Path(name).read_text(encoding="utf-8") for name in ("README.md", "docs/how-it-works.md")}


@pytest.mark.parametrize("name", PAGES)
def test_a_page_says_what_version_1_is(name):
    text = PAGES[name]
    for words in ("still works", "faded", "never worked", "too early to tell", "not tested", "before trading costs", "investment advice", "places no trades"):
        assert words in text.lower(), words
    assert text.count("100 papers") == 1  # where it says what was cut
    assert "five outcomes" not in text and "no profit after costs" not in text.lower()


@pytest.mark.parametrize("name", PAGES)
def test_a_page_has_no_long_dashes(name):
    assert "\u2014" not in PAGES[name] and "\u2013" not in PAGES[name] and " - " not in PAGES[name]


def test_the_steps_for_the_locked_drive_say_that_version_1_does_not_need_them():
    assert Path("docs/owner-setup.md").read_text(encoding="utf-8").split("\n")[2] == "Not part of version 1."
