"""Freezing the rules: freeze-protocol and verify-protocol. Everything is frozen on copies in temporary folders."""

import re
import shutil
from pathlib import Path

import pytest
import yaml

from pot.cli import main
from pot.market.rules import load_market_rules
from pot.protocol import ProtocolError, frozen_version, protocol_problems
from pot.protocol.blockers import freeze_blockers
from pot.protocol.freeze_set import PARTS, SET_FILE, calibrated_numbers, files_of, load_freeze_set
from pot.stats.params import load_params
from pot.trial.anchor import load_bands
from pot.trial.check_case import file_hash
from pot.vault.rules import load_rules
from pot.vault.scan import scan_tree

V10, V11, RECORD = "protocol/FROZEN-v1.0.yaml", "protocol/FROZEN-v1.1.yaml", "protocol/deviations_record.yaml"
RULES, BANDS, CODE, SCOPE = "protocol/rules.yaml", "protocol/bands.yaml", "pot/stats/se.py", "protocol/scope.yaml"
MARKET, DISCLOSURE = "protocol/lists/market_papers.yaml", "protocol/disclosure.md"
LISTED = "status: final\npapers:\n- id: a2000\n  rule: null\n  flags: []\n- id: b2001\n  rule: Hold.\n  flags: []\nreserves:\n- id: c2002\n  rule: C\n"
FILES = {
    RULES: "# Rules.\nversion: '1.0'\nlimit: 1.96   # the gate\n",
    BANDS: "version: '1.0'\npaper:\n  ratio: [0.67, 1.50]   # lowest and highest\n  least_t: 1.96\nfloor: 0.90\n",
    CODE: "LAGS = 6\n",
    "pot/stats/windows.py": "GAP = 1\n",
    SCOPE: "version: '1.0'\npapers: 2\n",
    MARKET: LISTED,
    DISCLOSURE: "# Disclosure\n\nStatus: final.\n\n## Seen early (2026)\n\nTwo tables.\n",
}
SET = {
    "version": "1.0",
    "parts": {
        **{name: {"why": "Because.", "files": [RULES]} for name in PARTS},
        "verdict_rules_and_statistics": {"why": "Because.", "files": [RULES, "pot/stats/"]},
        "scope": {"why": "Because.", "files": [SCOPE]},
        "market_list": {"why": "Because.", "files": [MARKET]},
        "gates": {"why": "Because.", "files": [BANDS]},
        "disclosure": {"why": "Because.", "files": [DISCLOSURE]},
    },
    "disclosure_must_have": ["Seen early"],
    "calibration": {"why": "Because.", "keys": [{"file": BANDS, "keys": ["paper.ratio", "floor"]}]},
}
NO_ENTRIES = Path("DEVIATIONS.md").read_text(encoding="utf-8").split("\n## ")[0]  # the project's own entries stay out of the tests
ENTRY = """
## {number}. A change
- Date: 2027-05-01
- Files: {files}
- What changed: one thing
  and another.
- Why: it was wrong.
- Sealed run before this: no
"""


class Copy:
    """A small made-up repository that is ready to be frozen."""

    def __init__(self, root: Path):
        self.root = root
        for file, text in FILES.items():
            self.write(file, text)
        self.write_set(SET)
        self.write("DEVIATIONS.md", NO_ENTRIES)

    def write(self, file, text):
        (self.root / file).parent.mkdir(parents=True, exist_ok=True)
        (self.root / file).write_text(text, encoding="utf-8", newline="\n")

    def write_set(self, raw):
        self.write(SET_FILE, yaml.safe_dump(raw, sort_keys=False))

    def change_set(self, change):
        raw = yaml.safe_load(yaml.safe_dump(SET))
        change(raw)
        self.write_set(raw)

    def read(self, file):
        return (self.root / file).read_text(encoding="utf-8")

    def replace(self, file, old, new):
        assert old in self.read(file)
        self.write(file, self.read(file).replace(old, new))

    def deviate(self, *files, number=1):
        names = ", ".join(f"`{file}`" for file in files)
        self.write("DEVIATIONS.md", self.read("DEVIATIONS.md") + ENTRY.format(number=number, files=names))

    def freeze(self, version="v1.0", *more):
        return main(["freeze-protocol", "--version", version, "--repository", str(self.root), *more])

    def verify(self, *more):
        return main(["verify-protocol", "--repository", str(self.root), *more])

    def check(self):
        return main(["freeze-protocol", "--check", "--repository", str(self.root)])


@pytest.fixture
def copy(tmp_path):
    return Copy(tmp_path)


@pytest.fixture
def frozen(copy):
    assert copy.freeze() == 0
    return copy


@pytest.fixture
def calibrated(frozen):
    frozen.replace(BANDS, "0.90", "0.85")
    assert frozen.freeze("v1.1") == 0
    return frozen


def problem(copy):
    """The one thing that is wrong, which must also make the command and the public function fail."""
    (line,) = protocol_problems(copy.root)
    assert copy.verify() == 1
    with pytest.raises(ProtocolError, match=re.escape(line)):
        frozen_version(copy.root)
    return line


def refused(copy, capsys, version="v1.1"):
    capsys.readouterr()
    before = sorted(copy.root.rglob("*"))
    assert copy.freeze(version) == 1
    assert sorted(copy.root.rglob("*")) == before
    *lines, last = capsys.readouterr().out.splitlines()
    assert last == "freeze-protocol: refused, nothing was written"
    return "\n".join(lines)


# ---------- the real freeze set

RULE_FILES = {
    load_params: "protocol/verdict_rules.yaml", load_market_rules: "protocol/market_rules.yaml",
    load_bands: "protocol/replication_bands.yaml", load_rules: "protocol/release_rules.yaml",
}  # fmt: skip


def test_the_real_set_names_files_that_exist_and_numbers_that_can_be_read():
    held = load_freeze_set(".")
    assert [entry for entry in held.entries if not files_of(".", entry)] == []
    assert SET_FILE in held.entries
    for file, keys in held.calibration.items():
        assert list(calibrated_numbers(".", file, keys)[0]) == list(keys)


def test_the_real_calibration_clause_names_these_numbers_only():
    assert load_freeze_set(".").calibration == {
        "protocol/replication_bands.yaml": (
            "paper_number.pass_ratio", "paper_number.marginal_ratio",
        ),
        "protocol/release_rules.yaml": ("max_thin_share",),
    }  # fmt: skip


def test_the_real_rules_pass_verify_protocol():
    assert main(["verify-protocol"]) == 0


def test_the_real_rules_could_be_frozen_once_nothing_is_open(tmp_path):
    """The real files with every draft mark and open point taken out by hand: they freeze, and the scanner lets the result pass."""
    for entry in load_freeze_set(".").entries:
        for file in files_of(".", entry):
            (tmp_path / file).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(file, tmp_path / file)
    copy = Copy.__new__(Copy)
    copy.root = tmp_path
    shutil.copy("DEVIATIONS.md", tmp_path)
    for path in (tmp_path / "protocol").rglob("*.*"):
        text = path.read_text(encoding="utf-8")
        for pattern, new in (
            (r"(?im)^(version: )draft", r'\g<1>"1.0"'), (r"(?i)(status: )draft", r"\g<1>final"), ("must be read", "is read"),
        ):  # fmt: skip
            text = re.sub(pattern, new, text)
        path.write_text(text, encoding="utf-8", newline="\n")
    raw = yaml.safe_load(copy.read(SET_FILE))
    for part in (*raw["parts"].values(), raw["calibration"]):
        part.pop("open", None)
    copy.write_set(raw)
    assert freeze_blockers(tmp_path) == []
    assert copy.freeze() == 0 and copy.verify() == 0
    frozen = yaml.safe_load(copy.read(V10))
    assert frozen["papers"] == {"market": {"papers": 15, "reserves": 3}}
    assert not any(word in file for file in frozen["files"] for word in ("stock", "cost", "fundamentals", "signals"))
    for load in (load_params, load_market_rules, load_bands, load_rules):  # the version written at the freeze must load
        load(tmp_path / RULE_FILES[load])
    assert scan_tree(tmp_path) == []


# ---------- what blocks a freeze


def test_a_ready_copy_has_nothing_that_blocks(copy, capsys):
    assert copy.check() == 0
    assert capsys.readouterr().out == "freeze-protocol: nothing blocks the freeze\n"
    assert not (copy.root / V10).exists()


@pytest.mark.parametrize("file, old, new, line", [
    (RULES, "# Rules.", "# Status: draft. Rules.", f"{RULES}: still marked draft (line 1)"),
    (RULES, "version: '1.0'", "version: 'Draft'", f"{RULES}: still marked draft (line 2)"),
    (MARKET, "status: final", "status: draft", f"{MARKET}: still marked draft (line 1)"),
    *((RULES, "version: '1.0'", f"version: {said}",
       f'{RULES}: the version must be "1.0", in quotes, at the first freeze and still at v1.1 (it says {shown})')
      for said, shown in (("1.0", "1.0"), ("'1.1'", "1.1"))),
    (SCOPE, "papers: 2", "papers: 3", f"{SCOPE}: papers is 3, but {MARKET} holds 2"),
    *((MARKET, "rule: Hold.", f"{key}: {text}", f"{MARKET}: papers b2001, {key}: {text}") for key, text in (
        ("rule", "one predictor must be named in advance"), ("note", "the forecast rule must be read in the paper"),
        ("rule", "the index must still be confirmed"))),
    (DISCLOSURE, "Status: final", "**Status:** draft", f"{DISCLOSURE}: still marked draft (line 3)"),
    (MARKET, "flags: []\n-", "flags: [the rule needs a human look]\n-", f"{MARKET}: papers a2000, flags: the rule needs a human look"),
    (MARKET, "rule: C", "rule: pending", f"{MARKET}: reserves c2002, rule: pending"),
    (MARKET, "papers:", "amendment: {status: awaiting the owner's confirmation}\npapers:",
     f"{MARKET}: amendment status: awaiting the owner's confirmation"),
    (MARKET, "reserves:", "spare:", f"{MARKET}: no papers or no reserves"),
    (DISCLOSURE, "Seen early", "Seen late", f'{DISCLOSURE}: no part "Seen early"'),
    (DISCLOSURE, "Two tables.", "Still to be filled in.", f'{DISCLOSURE}: the part "Seen early (2026)" is not filled in'),
    (DISCLOSURE, "\nTwo tables.\n", "", f'{DISCLOSURE}: the part "Seen early (2026)" is not filled in'),
    (RULES, "limit: 1.96", "limit: [1.96", f"{RULES} is not valid YAML"),
    (BANDS, "floor: 0.90", "flour: 0.90", f"{BANDS}: the calibration clause names floor, which is there 0 times"),
    (BANDS, "floor: 0.90", "floor: 0.90\nfloor: 0.10", f"{BANDS}: the calibration clause names floor, which is there 2 times"),
    (BANDS, "floor: 0.90", "floor: high", f"{BANDS}: floor must be a number or a list of numbers on one line"),
    (BANDS, "floor: 0.90", "floor: .nan", f"{BANDS}: floor must be a number or a list of numbers on one line"),
    (BANDS, "0.67, 1.50]", "0.67,  # a rule in a comment\n    1.50]",
     f"{BANDS}: paper.ratio must be a number or a list of numbers on one line"),
    ("DEVIATIONS.md", "# Deviations", "## Deviations", 'DEVIATIONS.md: the heading of entry 1 must start with "## 1. "'),
])  # fmt: skip
def test_each_thing_that_blocks_has_its_line(copy, capsys, file, old, new, line):
    copy.replace(file, old, new)
    assert copy.check() == 1
    assert capsys.readouterr().out.splitlines() == [line, "freeze-protocol: 1 things block the freeze"]
    assert line in refused(copy, capsys, "v1.0")


@pytest.mark.parametrize("file", [RULES, DISCLOSURE, MARKET, SCOPE, "DEVIATIONS.md", SET_FILE])
def test_a_missing_file_blocks(copy, file):
    (copy.root / file).unlink()
    assert any(file in line for line in freeze_blockers(copy.root))


def test_an_empty_folder_blocks(copy):
    shutil.rmtree(copy.root / "pot/stats")
    assert freeze_blockers(copy.root) == ["pot/stats/: named in the freeze set, but does not exist"]


@pytest.mark.parametrize("change, words", [
    (lambda raw: raw["parts"].pop("market_rules"), "the parts must be exactly"),
    (lambda raw: raw["parts"]["market_rules"].update(files=[]), "market_rules names no file"),
    (lambda raw: raw["parts"]["market_rules"].pop("why"), "does not say why"),
    (lambda raw: raw["parts"]["market_rules"].update(open=["no file yet"]), "open in the freeze set: market_rules: no file yet"),
    (lambda raw: raw["parts"]["market_list"].update(files=[RULES]), f"{MARKET}: not in the freeze set"),
    (lambda raw: raw["parts"]["scope"].update(files=[RULES]), f"{SCOPE}: not in the freeze set"),
    *((lambda raw, path=path: raw["parts"]["market_rules"].update(files=[path]), "not a plain path")
      for path in ("../rules.yaml", "protocol\\rules.yaml", "C:/rules.yaml", "/rules.yaml", "./protocol/rules.yaml", "protocol//rules.yaml")),
    (lambda raw: raw["parts"]["gates"].update(files=[RULES]), "not among the files of the freeze set"),
    (lambda raw: raw["calibration"].update(open=["no keys yet"]), "open in the freeze set: calibration: no keys yet"),
    (lambda raw: raw["calibration"]["keys"][0].update(keys=["paper"]), "paper must be a number"),
])  # fmt: skip
def test_a_set_with_a_hole_blocks(copy, change, words):
    copy.change_set(change)
    (line,) = freeze_blockers(copy.root)
    assert words in line


def test_what_concerns_a_stock_paper_does_not_block(copy):
    copy.write("protocol/lists/stock_papers.yaml", "status: draft\npapers:\n- id: s2000\n  flags: [main signal needs a human look]\n")
    copy.write("protocol/cost_rules.yaml", "version: draft\n")
    assert freeze_blockers(copy.root) == []


@pytest.mark.parametrize("text", ["earnings must be lagged, because they are published late", "the rule is read in the paper"])
def test_a_rule_that_is_settled_does_not_block(copy, text):
    copy.replace(MARKET, "rule: Hold.", f"rule: {text}")
    assert freeze_blockers(copy.root) == []


# ---------- version 1.0


def test_the_frozen_file_holds_hashes_counts_and_the_clause(frozen):
    record = yaml.safe_load(frozen.read(V10))
    assert (record["version"], record["date"]) == ("v1.0", None)
    assert list(record["files"]) == sorted([*FILES, SET_FILE])
    assert record["papers"] == {"market": {"papers": 2, "reserves": 1}}
    assert record["calibration"][BANDS]["numbers"] == {"paper.ratio": [0.67, 1.50], "floor": 0.90}
    assert frozen_version(frozen.root) == "v1.0"


def test_the_same_inputs_give_the_same_bytes(copy, tmp_path_factory):
    other = Copy(tmp_path_factory.mktemp("other"))
    for path in other.root.rglob("*.*"):  # as git writes them on Windows
        path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))
    (other.root / "pot/stats/__pycache__").mkdir()
    (other.root / "pot/stats/__pycache__/se.cpython-314.pyc").write_bytes(b"\x00")
    assert copy.freeze("v1.0", "--date", "2027-02-03") == other.freeze("v1.0", "--date", "2027-02-03") == 0
    assert (copy.root / V10).read_bytes() == (other.root / V10).read_bytes()
    assert yaml.safe_load(copy.read(V10))["date"] == "2027-02-03"


def test_a_wrong_date_or_version_and_a_second_freeze_are_refused(copy, capsys):
    assert copy.freeze("v1.0", "--date", "2027-02-30") == 1
    assert refused(copy, capsys, "v2.0") == "the version must be v1.0 or v1.1"
    assert "needs protocol/FROZEN-v1.0.yaml" in refused(copy, capsys, "v1.1")
    assert copy.freeze() == 0
    assert "exists already" in refused(copy, capsys, "v1.0")


# ---------- version 1.1


def test_calibrated_numbers_may_change_and_are_named(frozen, capsys):
    frozen.replace(BANDS, "[0.67, 1.50]", "[0.7, 1.4]")
    frozen.replace(BANDS, "0.90", "0.85")
    assert problem(frozen).startswith(f"{BANDS} changed since v1.0")
    capsys.readouterr()
    assert frozen.freeze("v1.1") == 0
    assert capsys.readouterr().out.splitlines()[:2] == [
        f"{BANDS}: paper.ratio was [0.67, 1.5], is now [0.7, 1.4]", f"{BANDS}: floor was 0.9, is now 0.85"]  # fmt: skip
    assert yaml.safe_load(frozen.read(V11))["changed"][1] == {"file": BANDS, "key": "floor", "old": 0.9, "new": 0.85}
    assert frozen_version(frozen.root) == "v1.1"


def test_version_1_1_may_change_nothing(frozen):
    assert frozen.freeze("v1.1") == 0
    assert yaml.safe_load(frozen.read(V11))["changed"] == []


@pytest.mark.parametrize("file, old, new, words", [
    (RULES, "1.96", "2.00", "the calibration clause does not name it"),
    (CODE, "6", "7", "the calibration clause does not name it"),
    (SET_FILE, "- floor", "- floor\n    - paper.least_t", "the calibration clause does not name it"),
    (BANDS, "least_t: 1.96", "least_t: 1.64", "something besides the numbers"),
    (BANDS, "# lowest and highest", "# a wish", "something besides the numbers"),
    (BANDS, "[0.67, 1.50]", "[0.67, 1.50, 2.0]", "must stay a number"),
    (BANDS, "0.90", "[0.90]", "must stay a number"),
])  # fmt: skip
def test_any_other_change_refuses_version_1_1(frozen, capsys, file, old, new, words):
    frozen.replace(file, old, new)
    assert words in refused(frozen, capsys)


def test_a_file_added_or_removed_refuses_version_1_1(frozen, capsys):
    frozen.write("pot/stats/new.py", "")
    assert "pot/stats/new.py: added since v1.0" in refused(frozen, capsys)
    (frozen.root / "pot/stats/new.py").unlink()
    (frozen.root / CODE).unlink()
    assert f"{CODE}: removed since v1.0" in refused(frozen, capsys)


@pytest.mark.parametrize("file, old, new, numbers", [
    (RULES, "1.96", "2.00", []),
    (CODE, "6", "7", []),
    (BANDS, "least_t: 1.96", "least_t: 1.64", []),
    (BANDS, "least_t: 1.96\nfloor: 0.90", "least_t: 1.64\nfloor: 0.85", ["floor"]),
])  # fmt: skip
def test_a_recorded_entry_lets_another_change_into_version_1_1(frozen, capsys, file, old, new, numbers):
    frozen.replace(file, old, new)
    frozen.deviate(file)
    assert frozen.verify("--record") == 0
    capsys.readouterr()
    assert frozen.freeze("v1.1") == 0
    assert f"{file}: changed, covered by entry 1 of DEVIATIONS.md" in capsys.readouterr().out
    record = yaml.safe_load(frozen.read(V11))
    assert record["covered"] == [{"file": file, "entry": 1}] and [row["key"] for row in record["changed"]] == numbers
    assert frozen_version(frozen.root) == "v1.1"


def test_an_entry_lets_added_and_removed_files_into_version_1_1(frozen):
    (frozen.root / CODE).unlink()
    frozen.write("pot/stats/new.py", "")
    frozen.deviate(CODE, "pot/stats/new.py")
    assert frozen.verify("--record") == 0
    assert frozen.freeze("v1.1") == 0 and frozen.verify() == 0


def test_an_entry_covers_version_1_1_only_if_it_is_recorded_names_the_file_and_is_up_to_date(frozen, capsys):
    frozen.replace(RULES, "1.96", "2.00")
    frozen.deviate(RULES)
    assert "entry 1 is not recorded yet" in refused(frozen, capsys)
    assert frozen.verify("--record") == 0
    frozen.replace(CODE, "6", "7")
    (line,) = refused(frozen, capsys).splitlines()
    assert line.startswith(f"{CODE}: changed since v1.0") and line.endswith("no recorded entry in DEVIATIONS.md covers it")
    frozen.replace(CODE, "7", "6")
    frozen.replace(RULES, "2.00", "1.50")
    assert refused(frozen, capsys).startswith(f"{RULES}: changed since v1.0")


def test_version_1_1_must_keep_naming_what_an_entry_covers(frozen):
    frozen.replace(RULES, "1.96", "2.00")
    frozen.deviate(RULES)
    assert frozen.verify("--record") == 0 and frozen.freeze("v1.1") == 0
    good = frozen.read(V11)
    frozen.write(V11, good.replace("  entry: 1\n", "  entry: 2\n"))
    assert "does not name the changes" in problem(frozen)
    frozen.write(V11, good)
    (frozen.root / RECORD).unlink()
    assert any(f"{RULES}: changed since v1.0" in line for line in protocol_problems(frozen.root))


def test_an_entry_from_before_version_1_0_covers_nothing_in_version_1_1(copy, capsys):
    copy.deviate(RULES)
    assert copy.freeze() == 0
    copy.replace(RULES, "1.96", "2.00")
    entry = yaml.safe_load(copy.read(V10))["deviations"]["entries"][1]
    copy.write(RECORD, yaml.safe_dump({1: {"sha256": entry, "files": {RULES: file_hash(copy.root / RULES)}}}))  # by hand
    assert f"{RULES}: changed since v1.0" in refused(copy, capsys)


def test_an_altered_entry_refuses_version_1_1(frozen, capsys):
    frozen.deviate("README.md")
    frozen.write("README.md", "")
    assert frozen.verify("--record") == 0
    frozen.replace("DEVIATIONS.md", "it was wrong", "it was right")
    assert "entry 1 was altered" in refused(frozen, capsys)


@pytest.mark.parametrize("file, old, new, words", [
    (V11, "    floor: 0.85", "    floor: 0.80", "does not name the numbers that changed"),
    (V11, "changed:", "altered:", "is damaged"),
    (V10, "papers: 2", "papers: 3", "is not the file that v1.1 was made from"),
])  # fmt: skip
def test_a_frozen_file_edited_by_hand_fails(calibrated, file, old, new, words):
    calibrated.replace(file, old, new)
    assert words in problem(calibrated)


def test_a_hand_written_version_1_1_cannot_cover_another_rule(calibrated):
    """Changed rule, and its new hash put into the newest frozen file."""
    old = file_hash(calibrated.root / RULES)
    calibrated.replace(RULES, "1.96", "2.00")
    calibrated.replace(V11, old, file_hash(calibrated.root / RULES))
    assert f"{RULES}: changed since v1.0" in problem(calibrated)


# ---------- after the freeze


def test_nothing_frozen_passes_and_says_so(copy, capsys):
    assert copy.verify() == 0
    assert capsys.readouterr().out == "verify-protocol: not frozen yet\n"
    assert frozen_version(copy.root) is None


def test_windows_line_ends_are_no_change(frozen):
    for file in (*FILES, "DEVIATIONS.md"):
        (frozen.root / file).write_bytes((frozen.root / file).read_bytes().replace(b"\n", b"\r\n"))
    assert frozen.verify() == 0


@pytest.mark.parametrize("file", [*FILES, SET_FILE])
def test_any_changed_or_missing_file_fails(frozen, file):
    frozen.write(file, frozen.read(file) + "\n")
    assert problem(frozen) == f"{file} changed since v1.0, and no recorded entry in DEVIATIONS.md names it"
    (frozen.root / file).unlink()
    assert problem(frozen).startswith(f"{file} is missing since v1.0")


def test_a_file_added_to_a_frozen_folder_fails(frozen):
    frozen.write("pot/stats/new.py", "")
    assert problem(frozen).startswith("pot/stats/new.py was added to the frozen files")


def test_a_recorded_entry_covers_a_change_once(frozen):
    frozen.replace(RULES, "1.96", "2.00")
    frozen.deviate(RULES)
    assert any("entry 1 is not recorded yet" in line for line in protocol_problems(frozen.root))
    assert frozen.verify("--record") == 0
    assert frozen_version(frozen.root) == "v1.0"
    frozen.replace(RULES, "2.00", "1.50")
    assert "changed again after the entry" in problem(frozen)
    frozen.deviate(RULES, number=2)
    assert frozen.verify("--record") == 0


def test_an_entry_covers_only_the_files_it_names(frozen):
    frozen.replace(RULES, "1.96", "2.00")
    frozen.replace(CODE, "6", "7")
    frozen.deviate(RULES)
    assert frozen.verify("--record") == 1
    assert problem(frozen).startswith(f"{CODE} changed since v1.0")


def test_an_entry_can_cover_added_and_removed_files(frozen):
    (frozen.root / CODE).unlink()
    frozen.write("pot/stats/new.py", "")
    frozen.deviate(CODE, "pot/stats/new.py")
    assert frozen.verify("--record") == 0


@pytest.mark.parametrize("old, new, words", [
    ("it was wrong", "it was right", "entry 1 was altered"),
    (ENTRY.format(number=1, files="`README.md`"), "", "entry 1 was removed"),
    ("only ever added", "added or removed", "the text above the first entry changed"),
])  # fmt: skip
def test_earlier_entries_and_their_rules_may_not_change(frozen, old, new, words):
    frozen.write("README.md", "")
    frozen.deviate("README.md")
    assert frozen.verify("--record") == 0
    frozen.replace("DEVIATIONS.md", old, new)
    assert words in problem(frozen)
    assert frozen.verify("--record") == 1


def test_a_hole_in_the_record_fails(frozen):
    frozen.write("README.md", "")
    for number in (1, 2):
        frozen.deviate("README.md", number=number)
    assert frozen.verify("--record") == 0
    record = yaml.safe_load(frozen.read(RECORD))
    del record[1]
    frozen.write(RECORD, yaml.safe_dump(record))
    assert "is damaged" in problem(frozen)


def test_an_entry_from_before_version_1_1_is_kept_without_the_record(frozen):
    frozen.write("README.md", "")
    frozen.deviate("README.md")
    assert frozen.verify("--record") == 0
    assert frozen.freeze("v1.1") == 0
    (frozen.root / RECORD).unlink()
    assert frozen.verify() == 0
    frozen.write("DEVIATIONS.md", NO_ENTRIES)
    assert problem(frozen) == "DEVIATIONS.md: entry 1 was removed"


def test_an_entry_from_before_version_1_1_covers_nothing_after_it(frozen):
    good = frozen.read(RULES)
    frozen.replace(RULES, "1.96", "2.00")
    frozen.deviate(RULES)
    assert frozen.verify("--record") == 0
    frozen.write(RULES, good)
    assert frozen.freeze("v1.1") == 0
    frozen.replace(RULES, "1.96", "2.00")
    assert "changed since v1.1" in problem(frozen)


@pytest.mark.parametrize("old, new, words", [
    ("2027-05-01", "May 2027", "year-month-day"),
    ("- Why: it was wrong.", "- Why:", '"- Why:"'),
    ("- Why: it was wrong.\n", "", '"- Why:"'),
    ("this: no", "this: perhaps", "yes or no"),
    ("`protocol/rules.yaml`", "protocol/rules.yaml", "between backquotes"),
    ("`protocol/rules.yaml`", "`protocol/rulse.yaml`", "does not exist and was never frozen"),
    ("## 1. ", "## 2. ", "the heading of entry 1"),
])  # fmt: skip
def test_an_entry_with_a_hole_is_refused(frozen, capsys, old, new, words):
    frozen.replace(RULES, "1.96", "2.00")
    frozen.deviate(RULES)
    text, entry = frozen.read("DEVIATIONS.md").rsplit("\n## ", 1)
    assert old in "## " + entry
    frozen.write("DEVIATIONS.md", text + "\n" + ("## " + entry).replace(old, new))
    capsys.readouterr()
    assert frozen.verify("--record") == 1
    assert words in capsys.readouterr().out
    assert not (frozen.root / RECORD).exists()


def test_nothing_is_recorded_before_the_freeze(copy):
    copy.deviate(RULES)
    assert copy.verify("--record") == 1


def test_frozen_files_that_do_not_belong_together_fail(calibrated):
    (calibrated.root / V10).rename(calibrated.root / "protocol/FROZEN-v3.yaml")
    assert "unknown version" in problem(calibrated)
    (calibrated.root / "protocol/FROZEN-v3.yaml").unlink()
    assert "FROZEN-v1.0.yaml does not" in problem(calibrated)
    (calibrated.root / V11).unlink()
    calibrated.write(RECORD, "{}\n")
    assert "no frozen file does" in problem(calibrated)
