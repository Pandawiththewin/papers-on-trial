from pathlib import Path

import pytest

from pot.battery.lint import lint_case, lint_source


def body(line):
    return f"def compute_signal(data):\n    x = data.wide('mthret')\n    return {line}\n"


def rules(source):
    return {finding.rule for finding in lint_source(source).findings}


def test_toy_momentum_is_clean():
    report = lint_case("cases/toy_momentum")
    assert report.passed
    assert report.findings == ()


@pytest.mark.parametrize(
    "line,rule",
    [
        ("x.shift(-1)", "negative-shift"),
        ("x.shift(periods=-2)", "negative-shift"),
        ("x.shift([1, -1])", "negative-shift"),
        ("x.bfill()", "back-fill"),
        ("x.backfill()", "back-fill"),
        ("x.interpolate()", "back-fill"),
        ("x.fillna(method='bfill')", "back-fill"),
        ("x.fillna(method='backfill')", "back-fill"),
        ("x.pipe(type(x).bfill)", "back-fill"),
        ("x.rolling(5, center=True).mean()", "centred-window"),
        ("x.rolling(5, 1, True).mean()", "centred-window"),
        ("x / x.iloc[-1]", "last-rows"),
        ("x.iloc[-3:]", "last-rows"),
        ("x.iloc[-1, :]", "last-rows"),
        ("x.tail(1)", "last-rows"),
        ("x.last('3M')", "last-rows"),
        ("x[::-1]", "time-reversal"),
        ("x.iloc[::-1]", "time-reversal"),
        ("x.loc[::-2, :]", "time-reversal"),
        ("open('a')", "outside-access"),
        ("eval('1')", "outside-access"),
        ("exec('1')", "outside-access"),
        ("compile('1', '', 'eval')", "outside-access"),
        ("__import__('os')", "outside-access"),
        ("globals()", "outside-access"),
        ("locals()", "outside-access"),
        ("getattr(x, 'sh' + 'ift')(1)", "outside-access"),
        ("setattr(x, 'a', 1)", "outside-access"),
        ("pd.read_csv('a.csv')", "outside-access"),
        ("read_parquet('a')", "outside-access"),
        ("np.load('a.npy')", "outside-access"),
        ("pd.io.common.os.getcwd()", "outside-access"),
        ("sys.path", "outside-access"),
        ("pathlib.Path('a')", "outside-access"),
        ("subprocess.run('a')", "outside-access"),
        ("socket.socket()", "outside-access"),
        ("requests.get('a')", "outside-access"),
        ("urllib.request", "outside-access"),
        ("pd.io.sql.import_optional_dependency('sqlite3')", "outside-access"),
        ("np.ctypeslib.as_ctypes(x)", "outside-access"),
        ("sqlite3.connect('a')", "outside-access"),
        ("__builtins__['open']('a')", "outside-access"),
        # Ways to reach a module without writing its name as code, or to replace a function of the hook.
        ("vars(pd.io.common)['os']", "outside-access"),
        ("pd.io.common.codecs", "outside-access"),
        ("pd.core.ops.operator.attrgetter('a')", "outside-access"),
        ("pd.compat", "outside-access"),
        ("np.testing", "outside-access"),
        ("x.agg('eval', 0, 'a')", "outside-access"),
        ("x.query('@pd.io.common.os.getcwd()')", "outside-access"),  # code in a string, which the lint cannot read
        # Reaching for other stocks, or for one stock by its number.
        ("x.rank(axis=1)", "other-stocks"),
        ("x.mean(axis='columns')", "other-stocks"),
        ("x.sum(1)", "other-stocks"),
        ("np.nanmean(x, 1)", "other-stocks"),
        ("np.nanmean(x, axis=-1)", "other-stocks"),
        ("x.columns", "other-stocks"),
        ("pd.DataFrame(x, columns=x.columns[::2])", "other-stocks"),
        ("pd.DataFrame(x, columns=sorted(x.columns))", "other-stocks"),
        ("pd.DataFrame(x, x.index, x.columns)", "other-stocks"),
        ("x.where(x > 0, other=x.columns)", "other-stocks"),
        ("x.reindex(columns=x.columns[:9], index=x.index)", "other-stocks"),
        ("x.iloc[:, 1:]", "other-stocks"),
        ("x.iloc[:, 0]", "other-stocks"),
        ("x.iloc[3, 5]", "other-stocks"),
        ("x.iat[3, 5]", "other-stocks"),
        ("x[10007]", "stock-number"),
        ("x[[10007, 10008]]", "stock-number"),
        ("x.loc[:, 10007]", "stock-number"),
        ("x.loc[196301, [10007]]", "stock-number"),
        ("x.at[196301, 10007]", "stock-number"),
    ],
)
def test_bad_line_is_found_at_its_line(line, rule):
    findings = lint_source(body(line)).findings
    assert (rule, 3) in {(f.rule, f.line) for f in findings}


@pytest.mark.parametrize(
    "line",
    [
        "x.shift(1)",
        "x.shift(periods=2)",
        "x.fillna(0.0)",
        "x.fillna(-1)",
        "x.ffill()",
        "x.rolling(5, min_periods=3).mean()",
        "x.rolling(5, center=False).mean()",
        "x.iloc[0]",
        "x.iloc[0, :]",
        "x.iloc[3:9]",
        "x.loc[196301]",
        "x.loc[196301:196312, :]",
        "x.sum(axis=0)",
        "x.sum(0)",
        "x.sub(x.mean(), axis='index')",
        "max(1, 2)",
        "pd.DataFrame(np.log(x), index=x.index, columns=x.columns)",
        "x.reindex(columns=x.columns)",
        "pd.Series(0.0, index=x.columns)",
        "x.where(x > 1)",
        "x[::2]",
        "x * -1",
    ],
)
def test_ordinary_lines_are_clean(line):
    assert lint_source(body(line)).passed


@pytest.mark.parametrize(
    "line",
    ["import os", "import pot", "import scipy.stats", "from pot import battery", "from pot.data.view import PanelView",
     "from . import helper", "import numpy, socket"],
)
def test_other_imports_are_found(line):
    assert "import" in rules(line + "\n")
    assert "import" in rules(f"def f():\n    {line}\n")


@pytest.mark.parametrize(
    "line",
    ["import numpy as np", "import pandas as pd", "import math", "from math import log", "from pot.api import cumulative_return",
     "from pot import api", "import pot.api"],
)
def test_allowed_imports_are_clean(line):
    assert lint_source(line + "\n").passed


@pytest.mark.parametrize(
    "line",
    ["CACHE = {}", "X = [1]", "X = f()", "X += 1", "print(1)", "if True:\n    pass", "class A:\n    pass", "a.b = 1", "X = (1, [2])"],
)
def test_other_module_level_statements_are_found(line):
    assert "module-level" in rules('"""Doc."""\n' + line + "\n")


def test_plain_module_level_code_is_clean():
    source = '"""Doc."""\nimport math\nLAG = 12\nLOW = -0.5\nNAME = "a"\nPAIR = (1, ("b", -2.0))\nN: int = 3\ndef f():\n    return 1\n'
    assert lint_source(source).findings == ()


def test_global_and_nonlocal_are_found():
    assert "global-state" in rules("X = 1\ndef f():\n    global X\n    X = 2\n")
    assert "global-state" in rules("def f():\n    y = 1\n    def g():\n        nonlocal y\n        y = 2\n")


def test_code_that_does_not_parse_is_a_finding_without_its_text():
    report = lint_source("def f(:\n    secret\n")
    assert [(f.rule, f.line) for f in report.findings] == [("syntax", 1)]
    assert "secret" not in repr(report)


def test_lint_case_reads_signal_py(tmp_path):
    Path(tmp_path / "signal.py").write_text(body("x.shift(-1)"), encoding="utf-8")
    assert not lint_case(tmp_path).passed


def test_private_attributes_are_found():
    assert "private-access" in rules(body("data._panel"))


@pytest.mark.parametrize("default", ["[]", "{}", "set()", "dict()"])
def test_mutable_default_arguments_are_found(default):
    source = f"def compute_signal(data, cache={default}):\n    return data.wide('mthret')\n"
    assert "mutable-default" in rules(source)


def test_plain_default_arguments_are_clean():
    source = "def compute_signal(data, lag=1, name='x', scale=-0.5, other=None):\n    return data.wide('mthret')\n"
    assert lint_source(source).passed


# Moving a table of accounts in time by hand


def with_accounts(*lines):
    first = ["def compute_signal(data):", "at = data.accounts('at')", "price = data.wide('mthprc')"]
    return "\n    ".join([*first, *lines]) + "\n"


@pytest.mark.parametrize(
    "line",
    [
        "return data.accounts('at').shift(12)",
        "return at / at.shift(12)",
        "return at / at.shift(periods=12)",
        "return (at / price).shift(1)",
        "return (1 - at).shift(1)",
        "return (-at).shift(1)",
        "return at.diff(12)",
        "return at.pct_change(12)",
        "return at.where(at > 0).shift(12)",
        "return at[at > 0].shift(12)",
        "return at.div(price).shift(12)",
        "return price.rdiv(at).shift(12)",
        "return np.log(at).shift(12)",
        "return (data.accounts('at', months_ago=12) * 2).shift(12)",
    ],
)
def test_a_shift_of_accounts_is_found(line):
    findings = lint_source(with_accounts(line)).findings
    assert [(f.rule, f.line) for f in findings] == [("accounts-shift", 4)]


@pytest.mark.parametrize(
    "lines",
    [
        ("now = at", "return now.shift(12)"),
        ("ratio = at / price", "scaled = ratio * 2", "return scaled.shift(12)"),
        ("now, other = at, price", "return now.shift(12)"),
        ("total: object = at + 1", "return total.shift(12)"),
        ("price /= at", "return price.shift(12)"),
        ("def before():", "    return at.shift(12)", "return before()"),
        ("return (x := at + 1) * x.shift(12)",),
        ("for _ in range(2):", "    lagged = total.shift(12) if _ else at", "    total = at * 2", "return lagged"),
    ],
)
def test_accounts_are_followed_through_names(lines):
    assert rules(with_accounts(*lines)) == {"accounts-shift"}


@pytest.mark.parametrize(
    "lines",
    [
        ("return at / price.shift(1)",),
        ("return at / data.wide('shrout').shift(12)",),
        ("return price.where(at > 0).shift(1)",),
        ("return at / data.accounts('at', months_ago=12)",),
        ("return price.pct_change(12) + at",),
        ("me = price * 2", "return at / me.shift(12)"),
        ("now, other = at, price", "return now / other.shift(12)"),
    ],
)
def test_ordinary_shifts_of_monthly_tables_stay_allowed(lines):
    assert lint_source(with_accounts(*lines)).findings == ()


def test_a_name_means_something_else_in_another_function():
    source = "def assets(data):\n    x = data.accounts('at')\n    return x\n\n\n"
    assert lint_source(source + body("x.shift(1)")).passed


def test_the_finding_says_what_to_use_instead():
    (finding,) = lint_source(with_accounts("return at.shift(12)")).findings
    assert finding.text().startswith("accounts-shift at line 4 (") and "months_ago" in finding.text()
    (plain,) = lint_source(body("x.bfill()")).findings
    assert plain.text() == "back-fill at line 3"
