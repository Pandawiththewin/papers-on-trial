# Phase 0A: Engine Foundation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A tested Python package, `pot`, that takes a paper "case" (a rules file plus one signal function) and a made-up monthly stock panel, and returns the strategy's monthly long-minus-short returns with correct timing.

**Architecture:** Per-paper code is one pure function, `compute_signal(data)`, which sees stock data only through a `PanelView` of complete-calendar tables. The shared engine owns the universe filter, portfolio sorting, weights and the one-month-ahead return timing. A truncation test proves a signal never uses the future. Everything runs on synthetic data that uses CRSP's real column names, so real data can be plugged in later without changing per-paper code.

**Tech Stack:** Python 3.12+, numpy, pandas, PyYAML, pytest, GitHub Actions.

**Scope.** This is the first of several Phase 0 plans from `docs/superpowers/specs/2026-12-30-papers-on-trial-design.md`. Not in this plan, each with its own later plan: statistics and verdicts (spec section 12), the rest of the look-ahead battery (section 8), trading costs (11), Compustat timing and the CRSP-Compustat link (9), market-level strategies, vault tooling and the canary drill (10), paper lists and `protocol-v1.0` (4, 13), the site (15).

**Rules for every task.**

- Work only inside `C:\Users\panda\papers-on-trial`. Commands below are for Git Bash, run from the repository root. `python` on this PC is 3.14.
- Follow each task's code as written. If a test fails with the code as written, find the cause before changing anything, and say in your report what you changed and why.
- No licensed data exists yet and none may be read. Use only the synthetic generator.
- Error messages in `pot` may contain column names and counts, never data values. This habit matters later, when the code runs on licensed data.
- Run the full test suite before every push. End each commit message with a `Co-Authored-By:` line naming the model that did the work, for example `Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>`.
- Never commit data files, PDFs or anything under `/data/` or `/papers/`.

## File structure

| File | Responsibility |
|---|---|
| `pyproject.toml`, `.gitattributes`, `.github/workflows/tests.yml` | Packaging, line endings, continuous integration |
| `pot/data/months.py` | Calendar arithmetic on `yyyymm` integers |
| `pot/data/contract.py` | What a monthly stock panel must look like; value-free errors |
| `pot/synth/world.py` | Seeded synthetic stock panel with CRSP column names |
| `pot/data/view.py` | `PanelView`: complete-calendar wide tables for signal code |
| `pot/data/universe.py` | The ordinary-common-shares filter |
| `pot/portfolio/sorts.py` | Quantile assignment from breakpoints |
| `pot/portfolio/longshort.py` | Portfolio formation and next-month returns |
| `pot/trial/spec.py` | Loading and validating a case's `spec.yaml` |
| `pot/api.py` | The only helpers per-paper code may import |
| `pot/stats/basic.py` | Mean and t-statistic |
| `pot/trial/runner.py` | Runs one case end to end |
| `pot/battery/truncation.py` | Truncation test: a signal must not change when the future is cut off |
| `pot/cli.py`, `pot/__main__.py` | `python -m pot run-synth <case>` |
| `cases/toy_momentum/` | A made-up case used by tests and as the template for real ones |

---

### Task 1: Project scaffolding

**Files:**
- Create: `pyproject.toml`, `.gitattributes`, `.github/workflows/tests.yml`
- Create: `pot/__init__.py`, `pot/data/__init__.py`, `pot/synth/__init__.py`, `pot/portfolio/__init__.py`, `pot/trial/__init__.py`, `pot/stats/__init__.py`, `pot/battery/__init__.py`
- Test: `tests/test_package.py`

- [ ] **Step 1: Write the failing test**

`tests/test_package.py`:

```python
import pot


def test_package_has_version():
    assert pot.__version__ == "0.1.0"
```

- [ ] **Step 2: Create the packaging files**

`pyproject.toml`:

```toml
[build-system]
requires = ["setuptools>=77"]
build-backend = "setuptools.build_meta"

[project]
name = "pot"
version = "0.1.0"
description = "Papers on Trial: shared engine for testing published trading strategies"
requires-python = ">=3.12"
license = "GPL-2.0-only"
dependencies = ["numpy>=2.0", "pandas>=2.2", "pyyaml>=6.0"]

[project.optional-dependencies]
dev = ["pytest>=8.0"]

[tool.setuptools.packages.find]
include = ["pot*"]

[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "-q"
```

`.gitattributes`:

```
* text=auto eol=lf
```

`.github/workflows/tests.yml`:

```yaml
name: tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.14"
      - run: pip install -e ".[dev]"
      - run: pytest
```

`pot/__init__.py`:

```python
"""Papers on Trial: shared engine."""

__version__ = "0.1.0"
```

Create the six sub-package `__init__.py` files (`pot/data`, `pot/synth`, `pot/portfolio`, `pot/trial`, `pot/stats`, `pot/battery`) as empty files.

- [ ] **Step 3: Create the virtual environment and install**

Run:

```bash
python -m venv .venv
.venv/Scripts/python.exe -m pip install -e ".[dev]"
```

Expected: ends with `Successfully installed ... pot-0.1.0`. `.venv/` is already ignored by `.gitignore`.

- [ ] **Step 4: Run the test**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `1 passed`

- [ ] **Step 5: Commit and push**

```bash
git add pyproject.toml .gitattributes .github/workflows/tests.yml pot tests/test_package.py
git commit -m "Add the pot package skeleton, tests and CI"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 2: Calendar arithmetic

Months are integers such as `199912`. Lags must follow the calendar, never row position, so that a missing month cannot silently shift a signal.

**Files:**
- Create: `pot/data/months.py`
- Test: `tests/test_months.py`

- [ ] **Step 1: Write the failing test**

`tests/test_months.py`:

```python
import pytest

from pot.data.months import add_months, from_index, month_index, month_range


def test_add_months_crosses_year_end():
    assert add_months(199912, 1) == 200001
    assert add_months(200001, -1) == 199912
    assert add_months(199911, 14) == 200101


def test_index_round_trip():
    assert from_index(month_index(196307)) == 196307


def test_month_range_is_inclusive_and_complete():
    assert month_range(199911, 200002) == [199911, 199912, 200001, 200002]


def test_invalid_month_is_rejected():
    with pytest.raises(ValueError):
        month_index(199913)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_months.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.data.months'`

- [ ] **Step 3: Implement**

`pot/data/months.py`:

```python
"""Calendar arithmetic on yyyymm integers such as 199912."""


def month_index(yyyymm: int) -> int:
    """Number of months since year 0, so consecutive months differ by one."""
    year, month = divmod(int(yyyymm), 100)
    if not 1 <= month <= 12:
        raise ValueError("month part of yyyymm must be 1..12")
    return year * 12 + (month - 1)


def from_index(index: int) -> int:
    year, month0 = divmod(int(index), 12)
    return year * 100 + month0 + 1


def add_months(yyyymm: int, n: int) -> int:
    return from_index(month_index(yyyymm) + n)


def month_range(first: int, last: int) -> list[int]:
    """Every month from first to last inclusive, with no gaps."""
    return [from_index(i) for i in range(month_index(first), month_index(last) + 1)]
```

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `5 passed`

- [ ] **Step 5: Commit and push**

```bash
git add pot/data/months.py tests/test_months.py
git commit -m "Add calendar arithmetic for yyyymm months"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 3: Monthly panel contract

Column names follow CRSP's current format (CIZ): `mthret` is the monthly total return as a decimal, `mthprc` the month-end price (always positive), `shrout` shares outstanding in thousands.

**Files:**
- Create: `pot/data/contract.py`
- Test: `tests/test_contract.py`

- [ ] **Step 1: Write the failing test**

`tests/test_contract.py`:

```python
import pandas as pd
import pytest

from pot.data.contract import ContractError, validate_monthly


def good_panel() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "permno": [987654, 987654],
            "yyyymm": [200001, 200002],
            "mthret": [0.01, -0.02],
            "mthprc": [10.0, 9.8],
            "shrout": [1000.0, 1000.0],
            "primaryexch": ["N", "N"],
            "sharetype": ["NS", "NS"],
            "securitytype": ["EQTY", "EQTY"],
            "securitysubtype": ["COM", "COM"],
            "usincflg": ["Y", "Y"],
            "issuertype": ["CORP", "CORP"],
            "conditionaltype": ["RW", "RW"],
            "tradingstatusflg": ["A", "A"],
        }
    )


def test_good_panel_passes():
    validate_monthly(good_panel())


def test_missing_column_is_named():
    with pytest.raises(ContractError, match="mthret"):
        validate_monthly(good_panel().drop(columns=["mthret"]))


def test_wrong_type_is_named():
    panel = good_panel()
    panel["mthret"] = ["a", "b"]
    with pytest.raises(ContractError, match="mthret"):
        validate_monthly(panel)


def test_invalid_month_is_counted():
    panel = good_panel()
    panel["yyyymm"] = [200001, 200013]
    with pytest.raises(ContractError, match="1 rows"):
        validate_monthly(panel)


def test_duplicate_keys_are_counted_without_showing_values():
    panel = good_panel()
    panel["yyyymm"] = [200001, 200001]
    with pytest.raises(ContractError) as info:
        validate_monthly(panel)
    message = str(info.value)
    assert "1 duplicate" in message
    assert "987654" not in message
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_contract.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.data.contract'`

- [ ] **Step 3: Implement**

`pot/data/contract.py`:

```python
"""What a monthly stock panel must look like.

Error messages carry column names and counts only, never data values,
because this code will later run on licensed data.
"""

import pandas as pd

MONTHLY_COLUMNS = {
    "permno": "int",
    "yyyymm": "int",
    "mthret": "float",
    "mthprc": "float",
    "shrout": "float",
    "primaryexch": "text",
    "sharetype": "text",
    "securitytype": "text",
    "securitysubtype": "text",
    "usincflg": "text",
    "issuertype": "text",
    "conditionaltype": "text",
    "tradingstatusflg": "text",
}


class ContractError(ValueError):
    """The panel does not match the contract."""


def validate_monthly(panel: pd.DataFrame) -> None:
    missing = sorted(set(MONTHLY_COLUMNS) - set(panel.columns))
    if missing:
        raise ContractError(f"missing columns: {missing}")
    for name, kind in MONTHLY_COLUMNS.items():
        column = panel[name]
        if kind == "int" and not pd.api.types.is_integer_dtype(column):
            raise ContractError(f"column {name} must be integer")
        if kind == "float" and not pd.api.types.is_float_dtype(column):
            raise ContractError(f"column {name} must be float")
    month_part = panel["yyyymm"] % 100
    bad_months = int(((month_part < 1) | (month_part > 12)).sum())
    if bad_months:
        raise ContractError(f"yyyymm has {bad_months} rows with an invalid month")
    duplicates = int(panel.duplicated(["permno", "yyyymm"]).sum())
    if duplicates:
        raise ContractError(f"{duplicates} duplicate (permno, yyyymm) rows")
```

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `10 passed`

- [ ] **Step 5: Commit and push**

```bash
git add pot/data/contract.py tests/test_contract.py
git commit -m "Add the monthly panel contract with value-free errors"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 4: Synthetic world

A seeded generator of made-up stocks. `premium_sd` plants a real, persistent difference in expected returns between stocks (so momentum works); zero means a world with nothing to find.

**Files:**
- Create: `pot/synth/world.py`
- Test: `tests/test_world.py`

- [ ] **Step 1: Write the failing test**

`tests/test_world.py`:

```python
import pandas as pd

from pot.data.contract import validate_monthly
from pot.data.months import month_index
from pot.synth.world import make_world


def test_same_seed_gives_identical_world():
    pd.testing.assert_frame_equal(make_world(seed=7, n_stocks=40, n_months=60), make_world(seed=7, n_stocks=40, n_months=60))


def test_different_seeds_differ():
    a = make_world(seed=1, n_stocks=40, n_months=60)
    b = make_world(seed=2, n_stocks=40, n_months=60)
    assert not a["mthret"].head(50).equals(b["mthret"].head(50))


def test_world_satisfies_the_contract():
    validate_monthly(make_world(seed=3, n_stocks=40, n_months=60))


def test_world_contains_the_hazards_tests_need():
    panel = make_world(seed=4, n_stocks=300, n_months=120)
    last_month = panel["yyyymm"].max()
    ends = panel.groupby("permno")["yyyymm"].max()
    assert (ends < last_month).any(), "some stocks must stop trading early"
    index = panel["yyyymm"].map(month_index)
    steps = index.groupby(panel["permno"]).diff().dropna()
    assert (steps > 1).any(), "some stocks must have missing months"
    assert (panel["sharetype"] != "NS").any(), "some rows must fail the common-share filter"
    assert (panel["mthprc"] > 0).all()
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_world.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.synth.world'`

- [ ] **Step 3: Implement**

`pot/synth/world.py`:

```python
"""Seeded synthetic stock panels that use CRSP's column names."""

import numpy as np
import pandas as pd

from pot.data.months import add_months, month_range

EXCHANGES = np.array(["N", "A", "Q"])


def make_world(
    seed: int,
    n_stocks: int = 300,
    n_months: int = 240,
    start: int = 196301,
    premium_sd: float = 0.0,
    idio_sd: float = 0.10,
    gap_prob: float = 0.01,
) -> pd.DataFrame:
    """Return a monthly panel. n_months must be at least 24.

    premium_sd is the cross-sectional standard deviation of each stock's
    constant expected monthly return. Zero gives a world with no effect.
    """
    rng = np.random.default_rng(seed)
    months = np.array(month_range(start, add_months(start, n_months - 1)))
    market = rng.normal(0.005, 0.04, n_months)
    frames = []
    for i in range(n_stocks):
        first = int(rng.integers(0, n_months // 4))
        last = n_months - 1
        if rng.random() < 0.15:
            last = int(rng.integers(first + 12, n_months))
        alpha = float(rng.normal(0.0, 1.0)) * premium_sd
        length = last - first + 1
        ret = alpha + market[first : last + 1] + rng.normal(0.0, idio_sd, length)
        ret = np.clip(ret, -0.95, None)
        price = float(rng.uniform(5.0, 80.0)) * np.cumprod(1.0 + ret)
        keep = rng.random(length) >= gap_prob
        keep[0] = True
        keep[-1] = True
        common = rng.random() >= 0.05
        frame = pd.DataFrame(
            {
                "permno": 10001 + i,
                "yyyymm": months[first : last + 1],
                "mthret": ret,
                "mthprc": price,
                "shrout": float(rng.uniform(1_000.0, 200_000.0)),
                "primaryexch": str(rng.choice(EXCHANGES, p=[0.5, 0.1, 0.4])),
                "sharetype": "NS" if common else "AD",
                "securitytype": "EQTY",
                "securitysubtype": "COM",
                "usincflg": "Y",
                "issuertype": "CORP",
                "conditionaltype": "RW",
                "tradingstatusflg": "A",
            }
        )
        frames.append(frame[keep])
    panel = pd.concat(frames, ignore_index=True)
    panel["permno"] = panel["permno"].astype("int64")
    panel["yyyymm"] = panel["yyyymm"].astype("int64")
    return panel
```

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `14 passed`

- [ ] **Step 5: Commit and push**

```bash
git add pot/synth/world.py tests/test_world.py
git commit -m "Add a seeded synthetic stock world"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 5: PanelView

Signal code never sees the raw panel. It asks for a column as a table with one row per calendar month (no month skipped) and one column per stock. On such a table, `shift(1)` means "one calendar month earlier", which is what makes lags safe.

**Files:**
- Create: `pot/data/view.py`
- Test: `tests/test_view.py`

- [ ] **Step 1: Write the failing test**

`tests/test_view.py`:

```python
import numpy as np
import pandas as pd
import pytest

from pot.data.view import PanelView


def gappy_panel() -> pd.DataFrame:
    # Month 200002 is missing for every stock.
    return pd.DataFrame(
        {
            "permno": [1, 1, 2, 2],
            "yyyymm": [200001, 200003, 200001, 200003],
            "mthret": [0.10, 0.30, 0.01, 0.03],
        }
    )


def test_calendar_is_complete_even_when_a_month_is_missing():
    view = PanelView(gappy_panel())
    assert view.months == [200001, 200002, 200003]
    wide = view.wide("mthret")
    assert list(wide.index) == [200001, 200002, 200003]
    assert wide.loc[200002].isna().all()
    assert wide.loc[200003, 1] == pytest.approx(0.30)


def test_shift_follows_the_calendar_not_row_position():
    lagged = PanelView(gappy_panel()).wide("mthret").shift(1)
    assert np.isnan(lagged.loc[200003, 1]), "one month before 200003 is the missing 200002, not 200001"
    assert lagged.loc[200002, 1] == pytest.approx(0.10)


def test_wide_flag_is_false_where_there_is_no_row():
    panel = gappy_panel()
    flags = PanelView(panel).wide_flag(panel["mthret"] > 0.05)
    assert flags.dtypes.eq(bool).all()
    assert bool(flags.loc[200001, 1]) is True
    assert bool(flags.loc[200001, 2]) is False
    assert not flags.loc[200002].any()


def test_unknown_column_is_rejected():
    with pytest.raises(KeyError):
        PanelView(gappy_panel()).wide("nope")
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_view.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.data.view'`

- [ ] **Step 3: Implement**

`pot/data/view.py`:

```python
"""The only way signal code sees stock data."""

import pandas as pd

from pot.data.months import month_range


class PanelView:
    """Complete-calendar tables: one row per month, one column per permno."""

    def __init__(self, panel: pd.DataFrame):
        self._panel = panel
        self.months = month_range(int(panel["yyyymm"].min()), int(panel["yyyymm"].max()))

    def wide(self, column: str) -> pd.DataFrame:
        if column not in self._panel.columns:
            raise KeyError(column)
        table = self._panel.pivot(index="yyyymm", columns="permno", values=column)
        return table.reindex(self.months)

    def wide_flag(self, flag: pd.Series) -> pd.DataFrame:
        """A true/false table from a row-aligned flag; false where no row exists."""
        frame = self._panel[["permno", "yyyymm"]].assign(flag=flag.to_numpy(dtype=float))
        table = frame.pivot(index="yyyymm", columns="permno", values="flag").reindex(self.months)
        return table.fillna(0.0).astype(bool)
```

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `18 passed`

- [ ] **Step 5: Commit and push**

```bash
git add pot/data/view.py tests/test_view.py
git commit -m "Add PanelView with complete-calendar tables"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 6: Common-share universe

The standard research universe is ordinary common shares of US companies on NYSE, AMEX and NASDAQ. In CRSP's current format that is eight flag conditions. They live in one named function so no paper ever writes them inline.

**Files:**
- Create: `pot/data/universe.py`
- Test: `tests/test_universe.py`

- [ ] **Step 1: Write the failing test**

`tests/test_universe.py`:

```python
import pandas as pd
import pytest

from pot.data.universe import universe_ff

PASSING = {
    "sharetype": "NS",
    "securitytype": "EQTY",
    "securitysubtype": "COM",
    "usincflg": "Y",
    "issuertype": "CORP",
    "primaryexch": "N",
    "conditionaltype": "RW",
    "tradingstatusflg": "A",
}


def test_standard_common_share_passes():
    assert bool(universe_ff(pd.DataFrame([PASSING])).iloc[0]) is True


def test_acor_issuer_and_all_three_exchanges_pass():
    rows = [dict(PASSING, issuertype="ACOR"), dict(PASSING, primaryexch="A"), dict(PASSING, primaryexch="Q")]
    assert universe_ff(pd.DataFrame(rows)).all()


@pytest.mark.parametrize(
    "column,value",
    [
        ("sharetype", "AD"),
        ("securitytype", "FUND"),
        ("securitysubtype", "ETF"),
        ("usincflg", "N"),
        ("issuertype", "REIT"),
        ("primaryexch", "X"),
        ("conditionaltype", "WI"),
        ("tradingstatusflg", "H"),
    ],
)
def test_each_flag_can_exclude_a_row(column, value):
    assert bool(universe_ff(pd.DataFrame([dict(PASSING, **{column: value})])).iloc[0]) is False
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_universe.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.data.universe'`

- [ ] **Step 3: Implement**

`pot/data/universe.py`:

```python
"""Named stock universes. Papers pick one by name; none writes flags inline."""

import pandas as pd


def universe_ff(panel: pd.DataFrame) -> pd.Series:
    """Ordinary common shares of US companies on NYSE, AMEX or NASDAQ.

    The CRSP (CIZ format) equivalent of legacy share codes 10 and 11 on
    exchange codes 1, 2 and 3. Apply it to the formation month only, never
    to the month whose return is being earned.
    """
    return (
        (panel["sharetype"] == "NS")
        & (panel["securitytype"] == "EQTY")
        & (panel["securitysubtype"] == "COM")
        & (panel["usincflg"] == "Y")
        & panel["issuertype"].isin(["ACOR", "CORP"])
        & panel["primaryexch"].isin(["N", "A", "Q"])
        & (panel["conditionaltype"] == "RW")
        & (panel["tradingstatusflg"] == "A")
    )
```

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `28 passed`

- [ ] **Step 5: Commit and push**

```bash
git add pot/data/universe.py tests/test_universe.py
git commit -m "Add the common-share universe filter"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 7: Quantile assignment

Stocks are sorted into groups by signal. The cut points can come from a different set of stocks than the ones being sorted (papers often use NYSE stocks only for the cut points). A value exactly on a cut point goes to the lower group.

**Files:**
- Create: `pot/portfolio/sorts.py`
- Test: `tests/test_sorts.py`

- [ ] **Step 1: Write the failing test**

`tests/test_sorts.py`:

```python
import numpy as np
import pytest

from pot.portfolio.sorts import assign_quantiles


def test_six_values_into_three_groups():
    values = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    # Cut points by linear interpolation: 2.6667 and 4.3333.
    assert assign_quantiles(values, values, 3).tolist() == [1, 1, 2, 2, 3, 3]


def test_cut_points_can_come_from_a_different_set():
    values = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
    # Median of [1, 2] is 1.5.
    assert assign_quantiles(values, np.array([1.0, 2.0]), 2).tolist() == [1, 2, 2, 2, 2, 2]


def test_value_on_a_cut_point_goes_to_the_lower_group():
    values = np.array([1.0, 2.0, 3.0])
    assert assign_quantiles(values, values, 2).tolist() == [1, 1, 2]


def test_empty_cut_point_set_is_rejected():
    with pytest.raises(ValueError):
        assign_quantiles(np.array([1.0]), np.array([]), 2)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_sorts.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.portfolio.sorts'`

- [ ] **Step 3: Implement**

`pot/portfolio/sorts.py`:

```python
"""Sorting stocks into quantile groups."""

import numpy as np


def assign_quantiles(values: np.ndarray, breakpoint_values: np.ndarray, n_quantiles: int) -> np.ndarray:
    """Group number 1..n_quantiles for each value.

    Cut points are the k/n quantiles (linear interpolation) of
    breakpoint_values. A value equal to a cut point goes to the lower group.
    """
    if len(breakpoint_values) == 0:
        raise ValueError("no stocks to compute cut points from")
    probabilities = np.arange(1, n_quantiles) / n_quantiles
    cuts = np.quantile(breakpoint_values, probabilities)
    return np.searchsorted(cuts, values, side="left") + 1
```

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `32 passed`

- [ ] **Step 5: Commit and push**

```bash
git add pot/portfolio/sorts.py tests/test_sorts.py
git commit -m "Add quantile assignment with separate cut-point universe"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 8: Long-minus-short returns

This is the timing core. A signal known at the end of month t picks the portfolios; the return is the one earned in month t+1. Weights use market value from month t. A stock with no return in t+1 is dropped and the rest are re-weighted, and the count is recorded.

The test is a six-stock example small enough to check by hand.

**Files:**
- Create: `pot/portfolio/longshort.py`
- Test: `tests/test_longshort.py`

- [ ] **Step 1: Write the failing test**

`tests/test_longshort.py`:

```python
import numpy as np
import pandas as pd
import pytest

from pot.portfolio.longshort import SortSettings, long_short_returns

MONTHS = [200001, 200002, 200003]
STOCKS = [1, 2, 3, 4, 5, 6]
NAN = np.nan


def table(rows):
    return pd.DataFrame(rows, index=MONTHS, columns=STOCKS)


def inputs():
    signal = table([[1, 2, 3, 4, 5, 6], [6, 5, 4, 3, 2, 1], [NAN] * 6]).astype(float)
    ret = table([[NAN] * 6, [0.01, 0.03, 0.00, 0.02, 0.05, 0.03], [0.10, NAN, 0.00, 0.00, -0.02, 0.00]])
    me = table([[100, 300, 100, 100, 100, 300], [100] * 6, [100] * 6]).astype(float)
    eligible = table([[True] * 6] * 3)
    nyse = table([[True] * 6] * 3)
    return signal, ret, me, eligible, nyse


def run(settings, **overrides):
    signal, ret, me, eligible, nyse = inputs()
    frames = {"signal": signal, "ret": ret, "me": me, "eligible": eligible, "nyse": nyse}
    frames.update(overrides)
    return long_short_returns(settings=settings, **frames).set_index("yyyymm")


def test_equal_weighted_by_hand():
    out = run(SortSettings(n_quantiles=3, weighting="equal", breakpoints="all", sign=1))
    # Formed 200001: high = stocks 5, 6; low = stocks 1, 2. Returns earned in 200002.
    assert out.loc[200002, "ret_long"] == pytest.approx(0.04)
    assert out.loc[200002, "ret_short"] == pytest.approx(0.02)
    assert out.loc[200002, "ret_ls"] == pytest.approx(0.02)
    # Formed 200002: high = stocks 1, 2 (stock 2 has no return in 200003); low = stocks 5, 6.
    assert out.loc[200003, "ret_long"] == pytest.approx(0.10)
    assert out.loc[200003, "ret_short"] == pytest.approx(-0.01)
    assert out.loc[200003, "ret_ls"] == pytest.approx(0.11)
    assert out.loc[200003, "n_long"] == 2
    assert out.loc[200003, "n_long_missing"] == 1
    assert list(out.index) == [200002, 200003]


def test_value_weighted_by_hand():
    out = run(SortSettings(n_quantiles=3, weighting="value", breakpoints="all", sign=1))
    # Long: (100 * 0.05 + 300 * 0.03) / 400. Short: (100 * 0.01 + 300 * 0.03) / 400.
    assert out.loc[200002, "ret_long"] == pytest.approx(0.035)
    assert out.loc[200002, "ret_short"] == pytest.approx(0.025)
    assert out.loc[200002, "ret_ls"] == pytest.approx(0.01)


def test_negative_sign_swaps_the_legs():
    out = run(SortSettings(n_quantiles=3, weighting="equal", breakpoints="all", sign=-1))
    assert out.loc[200002, "ret_ls"] == pytest.approx(-0.02)


def test_ineligible_stock_is_left_out():
    _, _, _, eligible, _ = inputs()
    eligible.loc[200001, 6] = False
    out = run(SortSettings(n_quantiles=3, weighting="equal", breakpoints="all", sign=1), eligible=eligible)
    # Five stocks left: cut points 2.3333 and 3.6667, so high = stocks 4, 5 and low = stocks 1, 2.
    assert out.loc[200002, "ret_long"] == pytest.approx(0.035)
    assert out.loc[200002, "ret_ls"] == pytest.approx(0.015)


def test_nyse_cut_points():
    _, _, _, _, nyse = inputs()
    nyse.loc[200001] = [True, True, True, True, False, False]
    out = run(SortSettings(n_quantiles=2, weighting="equal", breakpoints="nyse", sign=1), nyse=nyse)
    # Median of NYSE signals [1, 2, 3, 4] is 2.5: low = stocks 1, 2; high = stocks 3, 4, 5, 6.
    assert out.loc[200002, "ret_long"] == pytest.approx(0.025)
    assert out.loc[200002, "ret_ls"] == pytest.approx(0.005)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_longshort.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.portfolio.longshort'`

- [ ] **Step 3: Implement**

`pot/portfolio/longshort.py`:

```python
"""Form portfolios from a signal and earn next month's return."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.portfolio.sorts import assign_quantiles

COLUMNS = ["yyyymm", "ret_long", "ret_short", "ret_ls", "n_long", "n_short", "n_long_missing", "n_short_missing"]


@dataclass(frozen=True)
class SortSettings:
    n_quantiles: int
    weighting: str  # "equal" or "value"
    breakpoints: str  # "all" or "nyse"
    sign: int  # +1: high signal is the long side; -1: low signal is the long side
    min_stocks: int = 1  # skip a month when either side holds fewer stocks than this


def long_short_returns(
    signal: pd.DataFrame,
    ret: pd.DataFrame,
    me: pd.DataFrame,
    eligible: pd.DataFrame,
    nyse: pd.DataFrame,
    settings: SortSettings,
) -> pd.DataFrame:
    """Monthly long-minus-short returns.

    Every input is a table with the same complete-calendar index (one row
    per month, none skipped) and the same stock columns. The signal in row
    t picks portfolios; the return comes from row t+1. Weights use market
    value from row t.
    """
    months = list(signal.index)
    rows = []
    for pos in range(len(months) - 1):
        values = signal.iloc[pos].to_numpy(dtype=float)
        ok = eligible.iloc[pos].to_numpy(dtype=bool) & ~np.isnan(values)
        if settings.weighting == "value":
            weights = me.iloc[pos].to_numpy(dtype=float)
            ok &= ~np.isnan(weights) & (weights > 0)
        else:
            weights = np.ones(len(values))
        cut_set = ok & nyse.iloc[pos].to_numpy(dtype=bool) if settings.breakpoints == "nyse" else ok
        if not ok.any() or not cut_set.any():
            continue
        group = np.zeros(len(values), dtype=int)
        group[ok] = assign_quantiles(values[ok], values[cut_set], settings.n_quantiles)
        earned = ret.iloc[pos + 1].to_numpy(dtype=float)
        sides = {}
        for name, number in (("high", settings.n_quantiles), ("low", 1)):
            formed = group == number
            held = formed & ~np.isnan(earned)
            n_held = int(held.sum())
            side_return = float(np.average(earned[held], weights=weights[held])) if n_held else np.nan
            sides[name] = (side_return, int(formed.sum()), n_held)
        long, short = (sides["high"], sides["low"]) if settings.sign > 0 else (sides["low"], sides["high"])
        if min(long[2], short[2]) < max(1, settings.min_stocks):
            continue
        rows.append(
            {
                "yyyymm": months[pos + 1],
                "ret_long": long[0],
                "ret_short": short[0],
                "ret_ls": long[0] - short[0],
                "n_long": long[1],
                "n_short": short[1],
                "n_long_missing": long[1] - long[2],
                "n_short_missing": short[1] - short[2],
            }
        )
    return pd.DataFrame(rows, columns=COLUMNS)
```

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `37 passed`

- [ ] **Step 5: Commit and push**

```bash
git add pot/portfolio/longshort.py tests/test_longshort.py
git commit -m "Add long-minus-short returns with a hand-checked six-stock test"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 9: Case spec

Each paper has a `spec.yaml` holding its rules. Every rule names where in the paper it comes from and whether the authors stated it or it is our translation.

**Files:**
- Create: `pot/trial/spec.py`, `cases/toy_momentum/spec.yaml`
- Test: `tests/test_spec.py`

- [ ] **Step 1: Write the toy spec**

`cases/toy_momentum/spec.yaml`:

```yaml
paper_id: toy_momentum
title: Toy momentum strategy on synthetic data
kind: stock
sample:
  start_year: 1965
  end_year: 1975
publication_year: 1976
signal:
  name: mom12m
  sign: 1
universe: ff_common
portfolio:
  n_quantiles: 3
  weighting: equal
  breakpoints: all
  rebalance: monthly
rules:
  - id: R1
    text: The signal is the compounded return from month t-11 to month t-1.
    source: synthetic example, no paper
    basis: stated
  - id: R2
    text: Buy the top third and sell the bottom third, equal weighted, rebalanced monthly.
    source: synthetic example, no paper
    basis: stated
ambiguities: []
```

- [ ] **Step 2: Write the failing test**

`tests/test_spec.py`:

```python
from pathlib import Path

import pytest
import yaml

from pot.trial.spec import SpecError, load_spec

TOY = Path("cases/toy_momentum/spec.yaml")


def write_variant(tmp_path, change) -> Path:
    raw = yaml.safe_load(TOY.read_text(encoding="utf-8"))
    change(raw)
    path = tmp_path / "spec.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    return path


def test_toy_spec_loads():
    spec = load_spec(TOY)
    assert spec.paper_id == "toy_momentum"
    assert spec.sign == 1
    assert spec.n_quantiles == 3
    assert spec.weighting == "equal"
    assert spec.breakpoints == "all"
    assert (spec.sample_start_year, spec.sample_end_year, spec.publication_year) == (1965, 1975, 1976)
    assert len(spec.rules) == 2


def test_bad_sign_is_rejected(tmp_path):
    path = write_variant(tmp_path, lambda raw: raw["signal"].update(sign=2))
    with pytest.raises(SpecError, match="sign"):
        load_spec(path)


def test_missing_section_is_rejected(tmp_path):
    path = write_variant(tmp_path, lambda raw: raw.pop("portfolio"))
    with pytest.raises(SpecError, match="portfolio"):
        load_spec(path)


def test_rule_without_source_is_rejected(tmp_path):
    path = write_variant(tmp_path, lambda raw: raw["rules"][0].pop("source"))
    with pytest.raises(SpecError, match="source"):
        load_spec(path)


def test_sample_must_end_before_publication(tmp_path):
    path = write_variant(tmp_path, lambda raw: raw.update(publication_year=1970))
    with pytest.raises(SpecError, match="publication_year"):
        load_spec(path)


def test_unsupported_rebalance_is_rejected(tmp_path):
    path = write_variant(tmp_path, lambda raw: raw["portfolio"].update(rebalance="annual"))
    with pytest.raises(SpecError, match="rebalance"):
        load_spec(path)
```

- [ ] **Step 3: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_spec.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.trial.spec'`

- [ ] **Step 4: Implement**

`pot/trial/spec.py`:

```python
"""Load and check a case's spec.yaml."""

from dataclasses import dataclass
from pathlib import Path

import yaml


class SpecError(ValueError):
    """The spec file is incomplete or inconsistent."""


@dataclass(frozen=True)
class CaseSpec:
    paper_id: str
    title: str
    kind: str
    sample_start_year: int
    sample_end_year: int
    publication_year: int
    signal_name: str
    sign: int
    universe: str
    n_quantiles: int
    weighting: str
    breakpoints: str
    rebalance: str
    rules: tuple
    ambiguities: tuple


def _need(mapping: dict, key: str, where: str):
    if not isinstance(mapping, dict) or key not in mapping:
        raise SpecError(f"missing '{key}' in {where}")
    return mapping[key]


def _one_of(value, allowed: tuple, name: str):
    if value not in allowed:
        raise SpecError(f"{name} must be one of {list(allowed)}")
    return value


def load_spec(path) -> CaseSpec:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    sample = _need(raw, "sample", "spec")
    signal = _need(raw, "signal", "spec")
    portfolio = _need(raw, "portfolio", "spec")
    rules = _need(raw, "rules", "spec")
    if not rules:
        raise SpecError("rules must not be empty")
    for rule in rules:
        for key in ("id", "text", "source", "basis"):
            _need(rule, key, "a rule")
        _one_of(rule["basis"], ("stated", "translation"), "rule basis")
    spec = CaseSpec(
        paper_id=str(_need(raw, "paper_id", "spec")),
        title=str(_need(raw, "title", "spec")),
        kind=_one_of(_need(raw, "kind", "spec"), ("stock",), "kind"),
        sample_start_year=int(_need(sample, "start_year", "sample")),
        sample_end_year=int(_need(sample, "end_year", "sample")),
        publication_year=int(_need(raw, "publication_year", "spec")),
        signal_name=str(_need(signal, "name", "signal")),
        sign=_one_of(_need(signal, "sign", "signal"), (1, -1), "sign"),
        universe=_one_of(_need(raw, "universe", "spec"), ("ff_common",), "universe"),
        n_quantiles=int(_need(portfolio, "n_quantiles", "portfolio")),
        weighting=_one_of(_need(portfolio, "weighting", "portfolio"), ("equal", "value"), "weighting"),
        breakpoints=_one_of(_need(portfolio, "breakpoints", "portfolio"), ("all", "nyse"), "breakpoints"),
        rebalance=_one_of(_need(portfolio, "rebalance", "portfolio"), ("monthly",), "rebalance"),
        rules=tuple(rules),
        ambiguities=tuple(raw.get("ambiguities") or ()),
    )
    if spec.n_quantiles < 2:
        raise SpecError("n_quantiles must be at least 2")
    if not spec.sample_start_year <= spec.sample_end_year <= spec.publication_year:
        raise SpecError("need sample start_year <= end_year <= publication_year")
    return spec
```

- [ ] **Step 5: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `43 passed`

- [ ] **Step 6: Commit and push**

```bash
git add pot/trial/spec.py cases/toy_momentum/spec.yaml tests/test_spec.py
git commit -m "Add the case spec loader and a toy case"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 10: Signal helpers

`pot.api` is the only `pot` module per-paper code may import. It starts with one helper: the compounded return over a window of past months.

**Files:**
- Create: `pot/api.py`
- Test: `tests/test_api.py`

- [ ] **Step 1: Write the failing test**

`tests/test_api.py`:

```python
import numpy as np
import pandas as pd
import pytest

from pot.api import cumulative_return
from pot.data.view import PanelView


def one_stock(months, returns) -> PanelView:
    return PanelView(pd.DataFrame({"permno": 1, "yyyymm": months, "mthret": returns}))


def test_window_of_two_months_skipping_the_latest():
    view = one_stock([200001, 200002, 200003, 200004], [0.10, 0.20, -0.50, 0.00])
    out = cumulative_return(view, first_lag=2, last_lag=1)[1]
    assert np.isnan(out.loc[200002]), "only one of the two months exists"
    assert out.loc[200003] == pytest.approx(1.10 * 1.20 - 1)
    assert out.loc[200004] == pytest.approx(1.20 * 0.50 - 1)


def test_min_months_allows_a_shorter_history():
    view = one_stock([200001, 200002, 200003], [0.10, 0.20, -0.50])
    out = cumulative_return(view, first_lag=2, last_lag=1, min_months=1)[1]
    assert out.loc[200002] == pytest.approx(0.10)


def test_a_missing_month_is_not_silently_skipped():
    view = one_stock([200001, 200003, 200004], [0.10, 0.30, 0.00])
    out = cumulative_return(view, first_lag=2, last_lag=1)[1]
    assert np.isnan(out.loc[200004]), "the window is 200002 and 200003, and 200002 is missing"


def test_lags_must_be_ordered():
    view = one_stock([200001, 200002], [0.10, 0.20])
    with pytest.raises(ValueError):
        cumulative_return(view, first_lag=1, last_lag=2)
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_api.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.api'`

- [ ] **Step 3: Implement**

`pot/api.py`:

```python
"""Helpers for per-paper signal code. The only pot module such code may import."""

import numpy as np
import pandas as pd

from pot.data.view import PanelView


def cumulative_return(view: PanelView, first_lag: int, last_lag: int, min_months: int | None = None) -> pd.DataFrame:
    """Compounded return over months t-first_lag .. t-last_lag, for every month t.

    first_lag >= last_lag >= 0. With first_lag=11 and last_lag=1 this is the
    usual momentum window that skips the most recent month. A month counts
    only if its return exists; by default every month in the window must.
    """
    if not first_lag >= last_lag >= 0:
        raise ValueError("need first_lag >= last_lag >= 0")
    window = first_lag - last_lag + 1
    needed = window if min_months is None else min_months
    growth = np.log1p(view.wide("mthret"))
    total = growth.shift(last_lag).rolling(window, min_periods=needed).sum()
    return np.expm1(total)
```

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `47 passed`

- [ ] **Step 5: Commit and push**

```bash
git add pot/api.py tests/test_api.py
git commit -m "Add the cumulative-return signal helper"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 11: Case runner

Runs one case end to end. The tests check the whole chain against two worlds with a known answer: one where momentum is planted, one with nothing to find.

**Files:**
- Create: `pot/stats/basic.py`, `pot/trial/runner.py`, `cases/toy_momentum/signal.py`
- Test: `tests/test_runner.py`

- [ ] **Step 1: Write the toy signal**

`cases/toy_momentum/signal.py`:

```python
from pot.api import cumulative_return


def compute_signal(data):
    return cumulative_return(data, first_lag=11, last_lag=1)
```

- [ ] **Step 2: Write the failing test**

`tests/test_runner.py`:

```python
import pytest

from pot.trial.runner import run_case
from pot.stats.basic import mean_tstat
from pot.synth.world import make_world

CASE = "cases/toy_momentum"


def test_mean_tstat_by_hand():
    mean, t, n = mean_tstat([0.01, 0.03])
    # Mean 0.02, sample standard deviation 0.014142, standard error 0.01.
    assert (mean, n) == (pytest.approx(0.02), 2)
    assert t == pytest.approx(2.0)


def test_planted_momentum_is_found():
    result = run_case(CASE, make_world(seed=1, premium_sd=0.01))
    mean, t, n = mean_tstat(result["ret_ls"])
    assert n > 200
    assert mean > 0
    assert t > 3


def test_nothing_is_found_where_nothing_was_planted():
    result = run_case(CASE, make_world(seed=1, premium_sd=0.0))
    _, t, _ = mean_tstat(result["ret_ls"])
    assert abs(t) < 3


def test_no_return_exists_before_a_full_signal_window():
    result = run_case(CASE, make_world(seed=1, premium_sd=0.01))
    # The world starts 196301. The signal needs months t-11..t-1, so the first signal is dated 196312
    # and the first return it can earn is 196401.
    assert result["yyyymm"].min() >= 196401
```

- [ ] **Step 3: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_runner.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.trial.runner'`

- [ ] **Step 4: Implement**

`pot/stats/basic.py`:

```python
"""Basic statistics of a return series."""

import math

import numpy as np


def mean_tstat(values) -> tuple[float, float, int]:
    """Mean, plain t-statistic (mean over standard error) and count, ignoring missing values."""
    data = np.asarray(values, dtype=float)
    data = data[~np.isnan(data)]
    n = len(data)
    mean = float(data.mean())
    t = mean / (float(data.std(ddof=1)) / math.sqrt(n))
    return mean, t, n
```

`pot/trial/runner.py`:

```python
"""Run one case end to end on a monthly panel."""

import importlib.util
from pathlib import Path

import pandas as pd

from pot.trial.spec import load_spec
from pot.data.contract import validate_monthly
from pot.data.universe import universe_ff
from pot.data.view import PanelView
from pot.portfolio.longshort import SortSettings, long_short_returns


def load_signal_function(case_dir):
    path = Path(case_dir) / "signal.py"
    module_spec = importlib.util.spec_from_file_location(f"case_{Path(case_dir).name}", path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module.compute_signal


def run_case(case_dir, panel: pd.DataFrame) -> pd.DataFrame:
    """Monthly long-minus-short returns of the case's strategy on this panel."""
    validate_monthly(panel)
    spec = load_spec(Path(case_dir) / "spec.yaml")
    view = PanelView(panel)
    ret = view.wide("mthret")
    signal = load_signal_function(case_dir)(view).reindex(index=view.months, columns=ret.columns)
    me = view.wide("mthprc") * view.wide("shrout") / 1000.0
    eligible = view.wide_flag(universe_ff(panel))
    nyse = view.wide_flag(panel["primaryexch"] == "N")
    settings = SortSettings(
        n_quantiles=spec.n_quantiles,
        weighting=spec.weighting,
        breakpoints=spec.breakpoints,
        sign=spec.sign,
    )
    return long_short_returns(signal=signal, ret=ret, me=me, eligible=eligible, nyse=nyse, settings=settings)
```

- [ ] **Step 5: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `51 passed`

- [ ] **Step 6: Commit and push**

```bash
git add pot/stats/basic.py pot/trial/runner.py cases/toy_momentum/signal.py tests/test_runner.py
git commit -m "Add the case runner, tested on worlds with a known answer"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 12: Truncation test

The first look-ahead guard. Cut the data off at month c and recompute the signal: every value dated c or earlier must be unchanged. A signal that peeks at the future fails. The report contains counts only.

**Files:**
- Create: `pot/battery/truncation.py`
- Test: `tests/test_truncation.py`

- [ ] **Step 1: Write the failing test**

`tests/test_truncation.py`:

```python
from pot.api import cumulative_return
from pot.battery.truncation import check_truncation
from pot.synth.world import make_world

PANEL = make_world(seed=5, n_stocks=60, n_months=48)
CUTS = [196312, 196406, 196501, 196511]


def honest(data):
    return cumulative_return(data, first_lag=11, last_lag=1)


def peeks_at_next_month(data):
    return data.wide("mthret").shift(-1)


def uses_full_sample_average(data):
    ret = data.wide("mthret")
    return ret - ret.mean()


def test_honest_signal_passes():
    report = check_truncation(honest, PANEL, CUTS)
    assert report.passed
    assert report.cuts_checked == 4
    assert report.cells_changed == 0


def test_next_month_peek_is_caught():
    report = check_truncation(peeks_at_next_month, PANEL, CUTS)
    assert not report.passed
    assert report.cuts_failed == 4
    assert report.cells_changed > 0


def test_full_sample_average_is_caught():
    assert not check_truncation(uses_full_sample_average, PANEL, CUTS).passed
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_truncation.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.battery.truncation'`

- [ ] **Step 3: Implement**

`pot/battery/truncation.py`:

```python
"""Truncation test: a signal must not change when later data is removed."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.data.view import PanelView


@dataclass(frozen=True)
class TruncationReport:
    """Counts only, so the report is safe to show when run on licensed data."""

    cuts_checked: int
    cuts_failed: int
    cells_changed: int

    @property
    def passed(self) -> bool:
        return self.cuts_failed == 0


def check_truncation(compute_signal, panel: pd.DataFrame, cut_months, tolerance: float = 1e-12) -> TruncationReport:
    """Recompute the signal on data cut at each month and compare with the full-data signal."""
    full = compute_signal(PanelView(panel))
    failed = 0
    changed = 0
    for cut in cut_months:
        part = compute_signal(PanelView(panel[panel["yyyymm"] <= cut]))
        columns = part.columns.union(full.columns)
        expected = full.loc[full.index <= cut].reindex(index=part.index, columns=columns).to_numpy(dtype=float)
        actual = part.reindex(columns=columns).to_numpy(dtype=float)
        both_missing = np.isnan(expected) & np.isnan(actual)
        close = np.abs(expected - actual) <= tolerance
        differing = int((~(both_missing | close)).sum())
        if differing:
            failed += 1
            changed += differing
    return TruncationReport(cuts_checked=len(list(cut_months)), cuts_failed=failed, cells_changed=changed)
```

- [ ] **Step 4: Run the tests**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `54 passed`

- [ ] **Step 5: Commit and push**

```bash
git add pot/battery/truncation.py tests/test_truncation.py
git commit -m "Add the truncation test that catches signals using the future"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

### Task 13: Command line and README

**Files:**
- Create: `pot/cli.py`, `pot/__main__.py`
- Modify: `README.md` (replace the status paragraph and item 5 of the plan list; add a "Run it" section before the ground rules)
- Test: `tests/test_cli.py`

- [ ] **Step 1: Write the failing test**

`tests/test_cli.py`:

```python
from pot.cli import main


def test_run_synth_prints_a_summary(capsys):
    code = main(["run-synth", "cases/toy_momentum", "--seed", "1"])
    out = capsys.readouterr().out
    assert code == 0
    assert out.startswith("months=")
    assert "mean_monthly=" in out and " t=" in out
```

- [ ] **Step 2: Run it to verify it fails**

Run: `.venv/Scripts/python.exe -m pytest tests/test_cli.py`
Expected: FAIL with `ModuleNotFoundError: No module named 'pot.cli'`

- [ ] **Step 3: Implement**

`pot/cli.py`:

```python
"""Command line: python -m pot <command>."""

import argparse

from pot.trial.runner import run_case
from pot.stats.basic import mean_tstat
from pot.synth.world import make_world


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pot", description="Papers on Trial engine")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run-synth", help="run a case on a synthetic world")
    run.add_argument("case_dir")
    run.add_argument("--seed", type=int, default=1)
    run.add_argument("--premium-sd", type=float, default=0.01)
    args = parser.parse_args(argv)
    result = run_case(args.case_dir, make_world(seed=args.seed, premium_sd=args.premium_sd))
    mean, t, n = mean_tstat(result["ret_ls"])
    print(f"months={n} mean_monthly={mean:.4f} t={t:.2f}")
    return 0
```

`pot/__main__.py`:

```python
from pot.cli import main

raise SystemExit(main())
```

- [ ] **Step 4: Run the tests and the command**

Run: `.venv/Scripts/python.exe -m pytest`
Expected: `55 passed`

Run: `.venv/Scripts/python.exe -m pot run-synth cases/toy_momentum`
Expected: one line of the form `months=NNN mean_monthly=0.00xx t=x.xx`, with about 228 months and a t above 3.

- [ ] **Step 5: Update the README**

In `README.md`, replace the whole paragraph that begins `**Status: just started.**` with:

```markdown
**Status:** the design is approved (see `docs/superpowers/specs/`). The engine foundation is built and runs on made-up data only. No real data has been used and there are no results yet.
```

In the numbered list under "The plan", replace item 5 with:

```markdown
5. Give one of five outcomes, fixed in advance: **still works**, **faded**, **never worked**, **no profit after costs** or **too early to tell**.
```

Add this section immediately before the `## Ground rules` heading:

```markdown
## Run it

Requires Python 3.12 or later.

    python -m venv .venv
    .venv/Scripts/python.exe -m pip install -e ".[dev]"
    .venv/Scripts/python.exe -m pytest
    .venv/Scripts/python.exe -m pot run-synth cases/toy_momentum

The last command runs a toy momentum strategy on a synthetic stock market with a planted effect and prints its average monthly return and t-statistic. On macOS or Linux use `.venv/bin/python`.

Code is licensed GPL-2.0-only (see `LICENSE`); text is CC BY 4.0.
```

- [ ] **Step 6: Commit and push**

```bash
git add pot/cli.py pot/__main__.py tests/test_cli.py README.md
git commit -m "Add the run-synth command and update the README"
GIT_TERMINAL_PROMPT=0 git push origin main
```

---

## Done when

- `.venv/Scripts/python.exe -m pytest` reports 55 passed, and the GitHub Actions run on `main` is green.
- `python -m pot run-synth cases/toy_momentum` prints a t-statistic above 3; with `--premium-sd 0` it prints one between -3 and 3.
- No file outside `C:\Users\panda\papers-on-trial` was touched and no data file was committed.
