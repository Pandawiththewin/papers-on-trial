"""docs/writing-a-case.md must keep up with the code it describes."""

import ast
import copy
import inspect
import re
import shutil
from pathlib import Path

import pytest
import yaml

from pot import api, cli
from pot.battery import lint
from pot.data.contract import MONTHLY_COLUMNS
from pot.data.view import PanelView
from pot.market import api as market_api
from pot.market import spec as market_spec
from pot.market.data import MarketData
from pot.synth.accounts import ANNUAL_ITEMS, QUARTERLY_ITEMS
from pot.synth.small_panel import DEFAULTS
from pot.trial import paper
from pot.trial import spec as stock_spec
from pot.trial.case_tests import run_case_tests
from pot.trial.check_case import check_case
from pot.trial.compare_readings import compare_readings
from pot.trial.kept import KEPT_FROM_CODER

GUIDE = Path("docs/writing-a-case.md").read_text(encoding="utf-8")
STOCK, MARKET = "`spec.yaml` for a stock case", "`spec.yaml` for a market case"
WRITTEN = {
    "rules": [{"id": "R1", "text": "Hold.", "source": "p. 1", "basis": "stated"}],
    "ambiguities": [{"id": "A1", "text": "Open.", "options": ["a", "b"], "choice": "a", "reason": "Simple.", "source": "p. 1"}],
}
COMMON = {"paper_id": "demo", "title": "Demo", "sample": {"start_year": 1965, "end_year": 1975}, "publication_year": 1976, **WRITTEN}
SORTED = {
    **COMMON,
    "kind": "stock",
    "signal": {"name": "x", "sign": 1},
    "universe": {"base": "ff_common", "exchanges": ["N"], "exclude_financials": True, "min_price": 5},
    "accounts": {"annual": {"timing": "june", "items": ["at"]}, "quarterly": {"items": ["ibq"]}},
    "portfolio": {"n_quantiles": 5, "weighting": "value", "breakpoints": "nyse", "formation_months": [6], "holding_months": 12},
}
CUT = {**SORTED, "portfolio": {"sort": "thresholds", "weighting": "equal", "long": {"at_least": 8}, "short": {"at_most": 1}}}
MIXED = {
    **COMMON,
    "kind": "market",
    "calendar": "daily",
    "series": [{"name": "mkt", "lag": 0}, {"name": "dy", "lag": 1}],
    "events": ["fomc"],
    "traded": ["mkt"],
    "benchmark": {"mkt": 1.0},
    "judged": "alpha",
    "sign": 1,
}


class Watched(dict):
    """A mapping that notes every key somebody looks for, whether it is there or not."""

    def __init__(self, raw, path, seen):
        super().__init__({key: watched(value, f"{path}{key}", seen) for key, value in raw.items()})
        self.path, self.seen = path, seen

    def __contains__(self, key):
        self.seen.add(f"{self.path}{key}")
        return super().__contains__(key)

    def __getitem__(self, key):
        self.seen.add(f"{self.path}{key}")
        return super().__getitem__(key)

    def get(self, key, default=None):
        self.seen.add(f"{self.path}{key}")
        return super().get(key, default)


def watched(value, path, seen):
    if isinstance(value, dict):
        return Watched(value, f"{path}." if path else "", seen)
    if isinstance(value, list):
        return [watched(item, f"{path}[]", seen) for item in value]
    return value


def looked_for(monkeypatch, tmp_path, module, loader, specs) -> tuple[set[str], set]:
    """Every field the loader looks for in these specs, and every allowed value it knows."""
    seen, values, one_of = set(), set(), stock_spec.one_of

    def noting(value, allowed, name):
        values.update(allowed)
        return one_of(value, allowed, name)

    for place in (stock_spec, module):
        monkeypatch.setattr(place, "one_of", noting)
    for raw in specs:
        monkeypatch.setattr(yaml, "safe_load", lambda text, raw=raw: watched(copy.deepcopy(raw), "", seen))
        (tmp_path / "spec.yaml").write_text("", encoding="utf-8")
        loader(tmp_path / "spec.yaml")
    return seen, values


def section(title: str) -> str:
    """The text under a heading, up to the next heading of the same level."""
    (text,) = [part for part in re.split(r"^## ", GUIDE, flags=re.MULTILINE) if part.startswith(title + "\n")]
    return text


def table_fields(text: str) -> set[str]:
    return set(re.findall(r"^\| `([^`]+)` \|", text, re.MULTILINE))


def in_ticks(text: str) -> set[str]:
    return set(re.findall(r"`([^`\n]+)`", text))


CUT_FIELDS = {f"portfolio.{side}.{cut}" for side in ("long", "short") for cut in stock_spec.CUTS}  # read without a look-up


@pytest.mark.parametrize(
    "title, module, loader, specs, others",
    [
        (STOCK, stock_spec, "load_spec", [SORTED, CUT], CUT_FIELDS),
        (MARKET, market_spec, "load_market_spec", [MIXED], market_spec.FIELDS),
    ],
)
def test_every_field_and_value_of_the_loaders_is_in_the_guide(monkeypatch, tmp_path, title, module, loader, specs, others):
    fields, values = looked_for(monkeypatch, tmp_path, module, getattr(module, loader), specs)
    text = section(title)
    assert table_fields(text) == fields | set(others)
    missing = {str(value) for value in values} - in_ticks(text)
    assert not missing


def test_every_known_key_of_the_portfolio_is_tried():
    """The specs above must use each optional part, or the loaders would never look inside it."""
    used = {**SORTED["portfolio"], **CUT["portfolio"]}
    known = set()
    for node in ast.walk(ast.parse(inspect.getsource(stock_spec))):
        if isinstance(node, ast.Call) and getattr(node.func, "id", "") == "_only" and ast.unparse(node.args[0]) == "portfolio":
            known |= {part.value for part in ast.walk(node.args[1]) if isinstance(part, ast.Constant)}
    assert known and known <= set(used)


def test_every_rule_of_the_lint_is_in_the_guide():
    source = inspect.getsource(lint)
    rules = set(re.findall(r'yield "([a-z-]+)"', source)) | set(re.findall(r'rule="([a-z-]+)"', source))
    assert len(rules) >= 15
    assert table_fields(section("What the lint flags")) == rules


def test_everything_the_data_offers_is_in_the_guide():
    def public(cls):
        return {name for name in vars(cls) if not name.startswith("_")}

    helpers = {name for name, thing in vars(api).items() if inspect.isfunction(thing) and thing.__module__ == api.__name__}
    stock, market = section("What `data` offers a stock case"), section("What `data` offers a market case")
    for name in public(PanelView) | {"months"}:
        assert f"`data.{name}" in stock, name
    for name in public(MarketData) | {"frequency"}:
        assert f"`data.{name}" in market, name
    for name in helpers:
        assert f"`{name}(" in stock, name
    for name in market_api.__all__:
        assert f"`{name}(" in market, name
    assert set(MONTHLY_COLUMNS) <= in_ticks(stock)
    assert set(ANNUAL_ITEMS + QUARTERLY_ITEMS) <= in_ticks(stock)


def python_examples() -> list[str]:
    return re.findall(r"```python\n(.*?)```", GUIDE, re.DOTALL)


def test_the_example_of_a_case_test_passes_on_the_example_of_a_signal(tmp_path):
    shutil.copy("cases/toy_momentum/spec.yaml", tmp_path)
    (tmp_path / "signal.py").write_text(python_examples()[0], encoding="utf-8")
    (tmp_path / "test_signal.py").write_text(python_examples()[2], encoding="utf-8")
    report = run_case_tests(tmp_path)
    assert report.passed and report.reason == "2 passed"


def test_the_helpers_for_case_tests_are_in_the_guide():
    text = section("Tests in the case's folder")
    for words in ("case_signal(", "run_case_detail(", "pot.synth.small_panel", "import signal", "python -m pytest cases/<paper id>"):
        assert words in text, words
    usual = {str(value) for value in DEFAULTS.values() if isinstance(value, float)}
    assert usual <= in_ticks(text)


def test_every_field_of_the_papers_record_is_in_the_guide():
    text = section("`paper.yaml`")
    assert table_fields(text) == {*paper.FIELDS, *(f"copy.{name}" for name in (*paper.COPY_FIELDS, "note"))}
    assert {*paper.SOURCES, *paper.SUPPLIERS, "published", "working paper, <date>", "later reprint, <date>"} <= in_ticks(text)


def test_every_gate_is_in_the_guide():
    text = section("The commands")
    for code_only in (False, True):
        for gate in check_case("cases/toy_momentum", None, code_only).gates:
            assert f"`{gate.name}`" in text, gate.name
    assert set(KEPT_FROM_CODER) <= in_ticks(text)


def test_every_part_of_the_agreement_is_in_the_guide(tmp_path):
    for reader in "ab":
        shutil.copytree("cases/toy_momentum", tmp_path / "readings" / reader)
    found = compare_readings(tmp_path)
    assert {*found, *found["numbers"]} <= in_ticks(section("`agreement.yaml`"))


def test_the_examples_in_the_guide_pass_the_lint():
    examples = python_examples()
    assert len(examples) == 3
    assert lint.lint_source(examples[0]).passed
    assert "compute_weights" in examples[1] and "data.series" in examples[1]


def test_every_command_in_the_guide_exists(capsys):
    commands = set(re.findall(r"python -m pot ([a-z-]+)", GUIDE))
    assert {"check-case", "freeze-case", "compare-readings", "battery", "run-synth", "judge-synth"} <= commands
    for command in commands:
        with pytest.raises(SystemExit) as stop:
            cli.main([command, "--help"])
        assert stop.value.code == 0


def test_the_guide_has_no_long_dashes():
    assert "\u2014" not in GUIDE and "\u2013" not in GUIDE
