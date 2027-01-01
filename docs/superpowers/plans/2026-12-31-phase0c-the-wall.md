# Phase 0C: The Wall Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a paper's code run on licensed data without any AI ever seeing a licensed row, by building and testing on fake data everything between the encrypted drive and the one small report that may leave it.

**Architecture:** The owner's launcher opens an encrypted drive while Claude is closed, exports one git commit into it and starts one program there. That program runs the paper's code in a separate process, forms the portfolios with the shared engine, applies the release rules, compares the result with everything released before, signs a closed-schema report and scans what leaves. Outside, `pot fetch` verifies the report before it enters the repository. Every part is tested with an ordinary folder standing in for the drive.

**Tech Stack:** Python 3.12+, numpy, pandas, PyYAML, pytest; `ssh-keygen` (part of Windows and of Git) for signatures; Windows PowerShell 5.1 for the launcher. No new Python dependency and no paid service.

**Scope.** This is `docs/superpowers/specs/2026-12-30-papers-on-trial-design.md`, section 10, plus the "once per paper" and "cut at the sample end" rules of section 13. Not in this plan:

- the aggregate diagnostics the spec mentions (row funnels, coverage by year, merge rates, comparison with public series). Until they exist, a failed run tells the outside only an error class and a function name;
- `runs/<run-id>/request.json`, a hash-chained log of all runs, and the check that a paper's specification was frozen before its sealed run;
- loaders for anything but the monthly CRSP file (`pot/vault/inputs.py` is deliberately small);
- a second Windows account, which the spec keeps as an upgrade path;
- steps that need other stocks' data, such as an industry average or a rank across stocks. The paper's code may not take them (see "Each stock on its own"). Later a paper will declare such a step in its spec and the engine will apply it. Until then a paper that needs one cannot be released.

**Rules for every task.**

- Work only inside `C:\Users\panda\papers-on-trial`. Commands are for Git Bash, run from the repository root, with the repository's own Python.
- Follow each task's code as written. If a test fails with the code as written, find the cause before changing anything, and say in your report what you changed and why.
- **No step may have an AI read, print, log, paste or summarise licensed rows, vault logs or tracebacks.** Everything here runs on made-up data. The "vault" of every test is a folder in pytest's temp directory, and only the logs of such a folder may be read.
- **No agent creates, mounts, unlocks or locks an encrypted drive, changes Windows or Claude Code settings or hooks, or runs the launcher in real mode.** Those are owner steps and appear only in `docs/owner-setup.md`. Never start `tools/open-vault.ps1` without `-DryRun`, not even to see it refuse. Do not install the guard of Task 16.
- **No step automates the WRDS website or downloads licensed data.**
- Error messages in `pot` may contain column names and counts, never data values.
- Never write the made-up marker word of the drill in full in any file. The code joins it from two halves so that the scanner can treat the whole word as a finding, also in this repository.
- Keep the vault file's real name, the owner's university and personal details out of every file.
- Run the full test suite before every push. End each commit message with a `Co-Authored-By:` line naming the model that did the work.

## How a real run flows

```
owner closes Claude, starts the installed launcher, types the drive password
  launcher   Claude running? -> stop.   Export commit.   Hashes match the owner's lock file?   Network blocked?
    run.py     lint case -> read file -> child process: compute_signal -> again on cut data (look-ahead check)
               -> again on random halves of the stocks (each stock on its own)
               -> engine forms portfolios -> release gate -> compare with all papers' earlier releases -> ledger
               -> sign -> scan. The report stays in the vault
             (the same for every further line of a batch file)
    run.py     wait for a whole number of steps since the start -> outbox -> scan outbox and repository
  launcher   lock the drive, also on error or when Claude appears
owner starts Claude
  pot fetch  signature -> schema -> recompute the statistics -> copy to results/released/
```

## The release rules

All numbers are in `protocol/release_rules.yaml`.

| Rule | Value |
|---|---|
| Stocks with a return, each side, each month | at least 20 |
| Effective number of stocks (1 / sum of squared weights), each side and the long-minus-short portfolio | at least 10 |
| Largest stock, each side and the long-minus-short portfolio | at most 40% |
| A month that fails | before the first released month: left out, and used in no statistic. After it: the whole release is refused (`interior_gap`) |
| What is released | only long minus short. The two sides' own returns never leave |
| Returns | four decimals, rounded **before** any statistic is computed |
| t-statistics | one decimal in check mode, two in sealed mode (there they follow from the released series anyway) |
| Stock counts | own years only, averaged, one of six bands from 20-49 to 1000+ |
| Month counts | check mode: released and left out at the start, each rounded to a multiple of 12. Sealed mode: what the series shows. Never a count per reason |
| Times | run ids and file times show the day of the run and nothing finer. Nothing is written outside the vault, and the drive is not locked, before a multiple of `run_whole_minutes` has passed since the run or batch started; one run of the signal code may take 20 minutes |
| Each stock on its own | tested in every run on three random splits of the stocks; any difference refuses the release (`not_stock_by_stock`) |
| Statistics over fewer than 20 released months | not given |
| Minimum, maximum, best or worst month, names, stock numbers, free text | no field exists |
| "Too thin" | more than 20% of the paper's own months lost |
| Runs | at most 12 per paper, whatever their outcome |
| Check mode | the paper's own years only, no monthly series, at most 6 releases per paper. The run sees no data after the sample ends |
| Sealed mode | the monthly series, once per paper. A second request sends the same bytes again |

**The 40% cap and the effective number work together.** With 20 stocks, one at 25% and the rest equal gives an effective number of 10.9 and passes; one at 40% gives 5.6 and fails. The 40% cap alone would only ever matter if someone lowered the other number.

**Differencing.** Two reports of nearly the same portfolio can be subtracted. The difference is itself a portfolio, so it must pass the same rules (effective number at least 10, no stock above 40%), unless rounding already hides every stock in it: if the released precision divided by the largest stock's weight is 0.01 or more, nobody learns that stock's return to within a percentage point. Every new release is compared with each earlier one of every paper, also with the sign turned, and with all of them together, which catches A + B - C. Two sealed series are compared in every single month both publish, because a reader can subtract them month by month.

**Each stock on its own.** A signal value may depend only on that stock's own history up to that month and on the calendar: not on another stock's data, on the stock number or on the position in the table. The release program splits the stocks into two random halves. For each half it builds a panel with only those stocks, moves every stock's complete history to the number of another stock of the half, and runs the paper's code again. Every value must be exactly the one the same history had in the full run. It does this for three splits, so six more runs. An error or a timeout in one of them is the same refusal. Exchanging the stock numbers alone, without taking the other half away, is not enough: a rank, or a stock recognised by its history, comes out the same after an exchange, so the test would pass both (tried: 0 of 6 runs noticed). The comparison is exact on purpose, because a tiny difference can decide the order of stocks with equal values. Ordinary pandas and numpy functions pass; matrix products (`@`, `np.linalg`) can differ in the last digit with the number of columns and are refused, so use rolling means, variances and covariances.

## What a signature proves

The signing key lives in the vault. `pot fetch` checks the signature against the public key in `protocol/release_signers`.

- **It proves** that the file was signed by someone who had the vault's key, for this purpose, and has not changed since. It catches a corrupted file, an edited number and a report typed by hand.
- **It does not prove** that the release program wrote the report, or that the numbers are right. Everything runs as one Windows user: while the drive is open, a paper's code could read the key and sign whatever it likes. An AI with administrator rights could also replace the public key in the repository, which is why the owner compares its fingerprint with a paper copy.
- `pot fetch` therefore also validates the schema and, for a sealed report, recomputes every statistic from the released months.

## What the wall does not protect against

- **Code written to leak on purpose.** The child process and its hook stop careless code. Determined code in the same Windows account can get round them, read the raw files, or change the ledger. One way is still open and known: a name put together from pieces of text passes the lint, and through it the hook's path check can be replaced. An in-process guard cannot stop code that sets out to get round it. The real fix is running the paper's code under a separate, restricted Windows identity, which is a later upgrade for the owner to decide. The defence is the lint, and the owner reading `cases/<paper>/signal.py` before each run.
- **Released returns that encode information.** One stock can no longer turn or blank the whole portfolio: the attacks that read six returns out of one sealed series, a start month or a check report's mean through the largest company's return are all refused now. What is left is what a stock can do to itself. Code can recognise one stock by its own history, hold it on one side always, or move it between the sides by its own past.
  - *A stock that is always held.* With value weights one stock can have about a quarter of a side. On fake data a series with 24 to 25 stocks a side had a correlation of 0.7 with that stock's monthly returns: a guess for a month is wrong by about 7 percentage points where a typical return is 10. Series of several made-up papers with the same stock and other companions average the rest away: 0.78 with two (tried), about 3 points of error with ten (calculated). The mix test stops this only when 95% of the mix is one stock. With equal weights and 100 stocks a side the correlation is 0.07.
  - *A stock that moves itself.* It can send about one bit of its own past a month, but only to someone who knows its return in that month. On fake data 78% of 132 bits were right, which is worth about a quarter of a bit a month: some 30 bits in that series, and 150 or so in one of 600 months. Someone who knows the returns of all the other stocks as well reads every bit.
  - *A stock that decides what the others show* must pass three random splits. Influence on one single other stock slips through a run about one time in eight; on five, about once in 30,000.
  No release rule closes these, and a separate Windows identity does not help, because the report itself is the channel. Reading `signal.py` before the run does.
- **Where a series starts.** With exactly 20 stocks a side, one stock that leaves itself out delays the start of the whole series. On fake data six bits of its return were read from a sealed start month. A longer record gives up to about nine bits, once per paper. A check report shows the start only to the year, about three bits.
- **How a run ends.** A run that has seen the data can end in ten ways: released, refused for one of five reasons, or failed at one of four stages. Code written for it can choose among them by any stock's data, which is a little over three bits per run. `max_runs_per_paper` (12, counting every run whatever its outcome) bounds the total at about 40 bits; it does not make it zero.
- **Averaging.** Several check releases, each different enough to pass, can average rounding error down. The cap of six per paper (twice the three own-years runs the design allows) limits this.
- **How long a run or batch took.** The reports leave, and the drive is locked, a multiple of `run_whole_minutes` after the start. With steps of 5 minutes and ten runs of the signal code of at most 20 minutes each, that is one of about 40 numbers: a little over five bits per run (under eight with steps of 1, under three with steps of 30). A batch shows one such number for all its runs together.
- **Traces on the PC itself.** The vault's disk file lies on `C:` and can be read by any administrator, also while it is locked. Its contents are encrypted, but an expanding disk file grows with what is written into it, and two copies of the file show which parts have changed. Windows also keeps statistics of how much processor time and disk traffic each program used. A paper's code can steer all of these, so for a program that looks there they may carry tens of bits per run. None of this was tried. The owner's guide asks for a disk file of fixed size, which closes the first of them.
- **Copied cases.** A copy of a case under a new paper id starts again with no runs on record, so it gets 12 more endings. It gains nothing from its releases: they are compared with those of the first paper, and may only be the same portfolio again or a really different one. The paper ids will be fixed by the frozen paper list (a later part), and the release program will then refuse any id outside it.
- **Honest papers refused for being alike.** Comparing sealed series month by month is strict. Two honest papers whose portfolios differ in only a few stocks in one single month, or whose difference is mostly one very large company, are refused as `differencing`. How often that happens on real data is not known.
- **Look-ahead cheating at months the check did not cut.** That is a wrong-result risk, not a leak. The battery on synthetic data is the main defence.
- **What the scanner cannot recognise.** A bare five-digit stock number or a short ticker looks like ordinary text. The scan is a last net under the closed schema, not a guarantee.
- **The owner's own hands:** a pasted log, a screenshot, the wrong window; and traces in Windows' swap or hibernation file.

## Where the sources disagree, and what this plan does

The approved spec wins over the research notes, and the notes' verification file wins over the notes.

| Topic | Notes or verification | This plan | Why |
|---|---|---|---|
| Line numbers in error reports | allowed after validation | none | the spec allows file and function only |
| Largest stock | 25% suggested | 40% | spec; the effective number already bites near 25% |
| Decimals | notes: 6; verification: 4 | 4 | spec |
| Returns of each side | notes release them | never | the red-team portfolio solves two sides for one stock |
| Correcting a sealed release | a corrected second release possible | once per paper | spec, section 13 |
| Two extra Windows accounts | recommended | not used | the spec chose the locked drive with one user |
| Private staging remote | recommended | not used | not in the spec; an open question for the owner |
| Look-ahead check inside the vault | recommended | three random cuts | closes a gap the spec leaves open |
| Statistics in check mode | three significant digits | t with one decimal, mean with four | same aim, simpler to bound |

## File structure

| File | Responsibility |
|---|---|
| `pot/portfolio/longshort.py` | Now also reports concentration, and returns the holdings to the gate |
| `pot/trial/runner.py` | Split: the paper's code (`case_signal`) and the engine's part (`case_portfolio`) |
| `pot/battery/truncation.py` | `count_changed`, shared with the look-ahead check in the vault |
| `protocol/release_rules.yaml`, `pot/vault/rules.py` | Every threshold, and the loader that refuses unknown settings |
| `pot/vault/errors.py` | Turns a failure into a class name, a file, a function and banded counts |
| `pot/vault/report.py` | The closed schema, used on write and on read |
| `pot/vault/release.py` | The release gate, and the recomputation used outside |
| `pot/vault/differencing.py`, `pot/vault/ledger.py` | Comparison with earlier releases; the vault's memory of them |
| `pot/vault/sign.py` | Signing and verifying with `ssh-keygen` |
| `pot/synth/canary.py` | Fake licensed files with unmistakable marks |
| `pot/vault/scan.py` | Finds licensed-looking content; reports names and counts only |
| `pot/vault/inputs.py`, `pot/vault/child.py` | Reads the licensed file; runs the paper's code in its own process |
| `pot/vault/run.py` | The release program: one run from file to signed report |
| `pot/vault/fetch.py`, `pot/cli.py` | Verify and copy a report into `results/released/`; the commands |
| `tests/test_canary_drill.py` | The whole path on marked data, and broken variants that must be stopped |
| `tools/open-vault.ps1` | The launcher, with a dry-run mode |
| `tools/guards/wall_guard.py` | The hook the owner may install in Claude Code |
| `docs/owner-setup.md` | Every step that only the owner does |
| `tests/vault_reports.py`, `tests/vault_keys.py`, `tests/vault_world.py` | Shared test helpers |


---

### Task 1: The engine reports how concentrated a portfolio is

The gate needs, for every month and side, the effective number of stocks and the largest weight. It also needs the holdings themselves, to compare releases later. `long_short_returns` keeps its meaning and gains four columns; `long_short_detail` also returns the holdings.

Worked by hand for the six-stock test: two stocks at one half each give 1 / (0.25 + 0.25) = **2** and a largest weight of **0.5**. Market values 100 and 300 give weights 0.25 and 0.75, so 1 / (0.0625 + 0.5625) = **1.6** and **0.75**.

**Files:**
- Modify: `pot/portfolio/longshort.py`
- Test: `tests/test_longshort.py` (modify)

- [ ] **Step 1: Write the failing test**

In `tests/test_longshort.py`, replace

```python
from pot.portfolio.longshort import SortSettings, long_short_returns
```

with

```python
from pot.portfolio.longshort import HOLDING_COLUMNS, SortSettings, long_short_detail, long_short_returns
```

Append to `tests/test_longshort.py`, after two blank lines:

```python
def test_concentration_by_hand():
    equal = run(SortSettings(n_quantiles=3, weighting="equal", breakpoints="all", sign=1))
    # Two stocks at one half each: 1 / (0.25 + 0.25) = 2.
    for side in ("long", "short"):
        assert equal.loc[200002, f"n_eff_{side}"] == pytest.approx(2.0)
        assert equal.loc[200002, f"max_weight_{side}"] == pytest.approx(0.5)
    # In 200003 stock 2 has no return, so stock 1 is the whole long side.
    assert equal.loc[200003, "n_eff_long"] == pytest.approx(1.0)
    assert equal.loc[200003, "max_weight_long"] == pytest.approx(1.0)

    value = run(SortSettings(n_quantiles=3, weighting="value", breakpoints="all", sign=1))
    # Market values 100 and 300 give weights 0.25 and 0.75: 1 / (0.0625 + 0.5625) = 1.6.
    for side in ("long", "short"):
        assert value.loc[200002, f"n_eff_{side}"] == pytest.approx(1.6)
        assert value.loc[200002, f"max_weight_{side}"] == pytest.approx(0.75)


def test_holdings_explain_the_returns():
    signal, ret, me, eligible, nyse = inputs()
    settings = SortSettings(n_quantiles=3, weighting="value", breakpoints="all", sign=1)
    monthly, holdings = long_short_detail(signal, ret, me, eligible, nyse, settings)
    assert list(holdings.columns) == HOLDING_COLUMNS
    long = holdings[(holdings["yyyymm"] == 200002) & (holdings["side"] == "long")]
    assert list(long["permno"]) == [5, 6]
    assert list(long["weight"]) == pytest.approx([0.25, 0.75])
    for row in monthly.itertuples():
        for side, expected in (("long", row.ret_long), ("short", row.ret_short)):
            held = holdings[(holdings["yyyymm"] == row.yyyymm) & (holdings["side"] == side)]
            earned = ret.loc[row.yyyymm, held["permno"]].to_numpy()
            assert float(held["weight"].to_numpy() @ earned) == pytest.approx(expected)
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_longshort.py
```

Expected: `1 error`, with

```
ImportError: cannot import name 'HOLDING_COLUMNS' from 'pot.portfolio.longshort' (...)
```

- [ ] **Step 3: Write the implementation**

Replace the whole of `pot/portfolio/longshort.py` with:

```python
"""Form portfolios from a signal and earn next month's return."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.portfolio.sorts import assign_quantiles

COLUMNS = [
    "yyyymm", "ret_long", "ret_short", "ret_ls", "n_long", "n_short", "n_long_missing", "n_short_missing",
    "n_eff_long", "n_eff_short", "max_weight_long", "max_weight_short",
]
HOLDING_COLUMNS = ["yyyymm", "side", "permno", "weight"]


@dataclass(frozen=True)
class SortSettings:
    n_quantiles: int
    weighting: str  # "equal" or "value"
    breakpoints: str  # "all" or "nyse"
    sign: int  # +1: high signal is the long side; -1: low signal is the long side
    min_stocks: int = 1  # skip a month when either side holds fewer stocks than this


@dataclass(frozen=True)
class _Side:
    ret: float
    n_formed: int
    permnos: np.ndarray  # stocks that have a return in the holding month
    shares: np.ndarray  # their weights, adding up to 1

    @property
    def n_effective(self) -> float:
        """One divided by the sum of squared weights: 20 equal stocks count as 20, a lopsided 20 as fewer."""
        return 1.0 / float(self.shares @ self.shares)


def _side(formed: np.ndarray, earned: np.ndarray, weights: np.ndarray, permnos: np.ndarray) -> _Side:
    held = formed & ~np.isnan(earned)
    if not held.any():
        return _Side(np.nan, int(formed.sum()), permnos[held], weights[held])
    shares = weights[held] / weights[held].sum()
    ret = float(np.average(earned[held], weights=weights[held]))
    return _Side(ret, int(formed.sum()), permnos[held], shares)


def long_short_detail(
    signal: pd.DataFrame,
    ret: pd.DataFrame,
    me: pd.DataFrame,
    eligible: pd.DataFrame,
    nyse: pd.DataFrame,
    settings: SortSettings,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Monthly long-minus-short returns, and the holdings behind them.

    Every input is a table with the same complete-calendar index (one row
    per month, none skipped) and the same stock columns. The signal in row
    t picks portfolios; the return comes from row t+1. Weights use market
    value from row t.

    The holdings table has one row per month, side and stock that earned a
    return. It is stock-level data: on licensed data it never leaves the vault.
    """
    months = list(signal.index)
    permnos = signal.columns.to_numpy()
    rows = []
    holdings = []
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
        high = _side(group == settings.n_quantiles, earned, weights, permnos)
        low = _side(group == 1, earned, weights, permnos)
        long, short = (high, low) if settings.sign > 0 else (low, high)
        if min(len(long.permnos), len(short.permnos)) < max(1, settings.min_stocks):
            continue
        month = months[pos + 1]
        rows.append(
            {
                "yyyymm": month,
                "ret_long": long.ret,
                "ret_short": short.ret,
                "ret_ls": long.ret - short.ret,
                "n_long": long.n_formed,
                "n_short": short.n_formed,
                "n_long_missing": long.n_formed - len(long.permnos),
                "n_short_missing": short.n_formed - len(short.permnos),
                "n_eff_long": long.n_effective,
                "n_eff_short": short.n_effective,
                "max_weight_long": float(long.shares.max()),
                "max_weight_short": float(short.shares.max()),
            }
        )
        for name, side in (("long", long), ("short", short)):
            holdings.append(pd.DataFrame({"yyyymm": month, "side": name, "permno": side.permnos, "weight": side.shares}))
    held = pd.concat(holdings, ignore_index=True) if holdings else pd.DataFrame(columns=HOLDING_COLUMNS)
    return pd.DataFrame(rows, columns=COLUMNS), held


def long_short_returns(
    signal: pd.DataFrame,
    ret: pd.DataFrame,
    me: pd.DataFrame,
    eligible: pd.DataFrame,
    nyse: pd.DataFrame,
    settings: SortSettings,
) -> pd.DataFrame:
    """The monthly table of long_short_detail, without the holdings."""
    return long_short_detail(signal, ret, me, eligible, nyse, settings)[0]
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_longshort.py
```

Expected: `7 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_longshort.py pot/portfolio/longshort.py
git commit -m "Report effective number of stocks and largest weight per side" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 2: Separate the paper's code from the engine's part

In the vault the paper's code runs in one process and the portfolios are formed in another, so `run_case` is split in two. The signal still gets its own copy of the data. The comparison inside the truncation test becomes a function, because the vault repeats that test on the real file.

`tests/test_poison.py` replaces a function of the runner by name; the name changes.

**Files:**
- Modify: `pot/trial/runner.py`
- Modify: `pot/battery/truncation.py`
- Test: `tests/test_runner.py` (modify)
- Test: `tests/test_poison.py` (modify)

- [ ] **Step 1: Write the failing test**

In `tests/test_runner.py`, replace

```python
from pot.trial.runner import run_case
```

with

```python
from pot.trial.runner import case_portfolio, case_signal, run_case
from pot.trial.spec import load_spec
```

Append to `tests/test_runner.py`, after two blank lines:

```python
def test_the_signal_and_the_portfolio_can_run_separately():
    panel = make_world(seed=1, premium_sd=0.01)
    signal = case_signal(CASE, panel)
    monthly, holdings = case_portfolio(load_spec(CASE + "/spec.yaml"), panel, signal)
    pd.testing.assert_frame_equal(monthly, run_case(CASE, panel))
    held = holdings.groupby(["yyyymm", "side"])["permno"].nunique().unstack()
    assert (held["long"].to_numpy() == (monthly["n_long"] - monthly["n_long_missing"]).to_numpy()).all()
```

In `tests/test_poison.py`, replace

```python
    honest = runner.long_short_returns
```

with

```python
    honest = runner.long_short_detail
```

In `tests/test_poison.py`, replace

```python
monkeypatch.setattr(runner, "long_short_returns",
```

with

```python
monkeypatch.setattr(runner, "long_short_detail",
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_runner.py tests/test_poison.py tests/test_truncation.py
```

Expected: `1 error`, with

```
ImportError: cannot import name 'case_portfolio' from 'pot.trial.runner' (...)
```

- [ ] **Step 3: Write the implementation**

Replace the whole of `pot/trial/runner.py` with:

```python
"""Run one case end to end on a monthly panel."""

import importlib.util
from pathlib import Path

import pandas as pd

from pot.trial.spec import CaseSpec, load_spec
from pot.data.contract import validate_monthly
from pot.data.universe import universe_ff
from pot.data.view import PanelView
from pot.portfolio.longshort import SortSettings, long_short_detail


def load_signal_function(case_dir):
    path = Path(case_dir) / "signal.py"
    module_spec = importlib.util.spec_from_file_location(f"case_{Path(case_dir).name}", path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    return module.compute_signal


def case_signal(case_dir, panel: pd.DataFrame) -> pd.DataFrame:
    """The case's own code, and nothing else: one signal value per month and stock.

    It gets its own copy of the data, so signal code cannot change the returns,
    weights or eligibility that the engine uses afterwards.
    """
    return load_signal_function(case_dir)(PanelView(panel.copy()))


def case_portfolio(spec: CaseSpec, panel: pd.DataFrame, signal: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """The engine's part: monthly returns and holdings for a signal. Runs no per-paper code."""
    validate_monthly(panel)
    view = PanelView(panel)
    ret = view.wide("mthret")
    settings = SortSettings(
        n_quantiles=spec.n_quantiles,
        weighting=spec.weighting,
        breakpoints=spec.breakpoints,
        sign=spec.sign,
    )
    return long_short_detail(
        signal=signal.reindex(index=view.months, columns=ret.columns),
        ret=ret,
        me=view.wide("mthprc") * view.wide("shrout") / 1000.0,
        eligible=view.wide_flag(universe_ff(panel)),
        nyse=view.wide_flag(panel["primaryexch"] == "N"),
        settings=settings,
    )


def run_case(case_dir, panel: pd.DataFrame) -> pd.DataFrame:
    """Monthly long-minus-short returns of the case's strategy on this panel."""
    validate_monthly(panel)
    spec = load_spec(Path(case_dir) / "spec.yaml")
    return case_portfolio(spec, panel, case_signal(case_dir, panel))[0]
```

Replace the whole of `pot/battery/truncation.py` with:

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


def count_changed(full: pd.DataFrame, part: pd.DataFrame, cut: int, tolerance: float = 1e-12) -> int:
    """How many cells up to the cut month differ between the full-data signal and the cut-data signal."""
    earlier = full.loc[full.index <= cut]
    # Compare every row either side has: a row missing from one side counts as empty, not as equal.
    index = part.index.union(earlier.index)
    columns = part.columns.union(full.columns)
    expected = earlier.reindex(index=index, columns=columns).to_numpy(dtype=float)
    actual = part.reindex(index=index, columns=columns).to_numpy(dtype=float)
    both_missing = np.isnan(expected) & np.isnan(actual)
    close = np.abs(expected - actual) <= tolerance
    return int((~(both_missing | close)).sum())


def check_truncation(compute_signal, panel: pd.DataFrame, cut_months, tolerance: float = 1e-12) -> TruncationReport:
    """Recompute the signal on data cut at each month and compare with the full-data signal.

    This catches a signal that uses later rows of the data it is handed. It
    cannot catch code that reaches data some other way (a file, a global, a
    cache); the lint check and the review cover that.
    """
    cuts = [int(cut) for cut in cut_months]
    if not cuts:
        raise ValueError("no cut months given")
    if max(cuts) >= int(panel["yyyymm"].max()):
        raise ValueError("every cut month must be before the panel's last month")
    full = compute_signal(PanelView(panel.copy()))  # a copy, in case the signal code edits its input
    failed = 0
    changed = 0
    for cut in cuts:
        part = compute_signal(PanelView(panel[panel["yyyymm"] <= cut]))
        differing = count_changed(full, part, cut, tolerance)
        if differing:
            failed += 1
            changed += differing
    return TruncationReport(cuts_checked=len(cuts), cuts_failed=failed, cells_changed=changed)
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_runner.py tests/test_poison.py tests/test_truncation.py
```

Expected: `25 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_runner.py tests/test_poison.py pot/trial/runner.py pot/battery/truncation.py
git commit -m "Split a case run into the paper's signal and the engine's portfolio" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 3: The release rules in one file

The loader works like `pot/stats/params.py`: an unknown, missing or wrongly typed setting is an error, never a default.

**Files:**
- Create: `protocol/release_rules.yaml`
- Create: `pot/vault/__init__.py`
- Create: `pot/vault/rules.py`
- Test: `tests/test_release_rules.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_release_rules.py`:

```python
import dataclasses

import pytest
import yaml

from pot.vault.rules import RULES_PATH, ReleaseRules, load_rules


def test_rules_file_holds_the_approved_thresholds():
    rules = load_rules()
    assert (rules.min_stocks, rules.min_effective, rules.max_weight) == (20, 10, 0.40)
    assert rules.return_decimals == 4
    assert rules.max_thin_share == 0.20


def test_rules_file_has_exactly_the_known_settings():
    raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    assert set(raw) == {field.name for field in dataclasses.fields(ReleaseRules)}


def test_unknown_setting_is_rejected(tmp_path):
    raw = yaml.safe_load(RULES_PATH.read_text(encoding="utf-8"))
    raw["surprise"] = 1
    path = tmp_path / "rules.yaml"
    path.write_text(yaml.safe_dump(raw), encoding="utf-8")
    with pytest.raises(TypeError):
        load_rules(path)
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_release_rules.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.vault'
```

- [ ] **Step 3: Write the implementation**

Create `protocol/release_rules.yaml`:

```yaml
# What may leave the vault, and the numbers behind it (design spec, section 10).
# Status: draft. Frozen together with verdict_rules.yaml. The launcher also checks
# this file's hash against the owner's lock file before every real run.
version: draft
min_stocks: 20                  # stocks with a return, on each side, every month
min_effective: 10               # effective number of stocks: 1 / (sum of squared weights)
max_weight: 0.40                # largest share of one stock in a side
return_decimals: 4              # monthly and mean returns
t_decimals_check: 1             # t-statistics in check mode
t_decimals_sealed: 2            # t-statistics in sealed mode, computed from the released months
count_multiple: 5               # stock counts are rounded to a multiple of this
min_months_for_statistics: 20   # no mean or t-statistic over fewer released months than this
max_thin_share: 0.20            # above this share of lost sample months a paper is "too thin"
min_recovery_error: 0.01        # two releases may differ in a few stocks only if rounding hides each one's return to within this
max_combined_share: 0.95        # several releases together may not isolate one stock more than this ...
combined_share_gain: 0.02       # ... if that is also this much more than any single release does
max_check_releases: 6           # check-mode releases per paper
lookahead_cuts: 3               # random months at which the signal is recomputed on cut data
child_timeout_minutes: 240      # one run of the paper's signal code is stopped after this long
```

Create the empty file `pot/vault/__init__.py`.

Create `pot/vault/rules.py`:

```python
"""The release thresholds, read from protocol/release_rules.yaml."""

from dataclasses import dataclass
from pathlib import Path

import yaml

RULES_PATH = Path(__file__).resolve().parents[2] / "protocol" / "release_rules.yaml"


@dataclass(frozen=True)
class ReleaseRules:
    version: str
    min_stocks: int
    min_effective: float
    max_weight: float
    return_decimals: int
    t_decimals_check: int
    t_decimals_sealed: int
    count_multiple: int
    min_months_for_statistics: int
    max_thin_share: float
    min_recovery_error: float
    max_combined_share: float
    combined_share_gain: float
    max_check_releases: int
    lookahead_cuts: int
    child_timeout_minutes: int


def load_rules(path=RULES_PATH) -> ReleaseRules:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return ReleaseRules(version=str(raw.pop("version")), **raw)
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_release_rules.py
```

Expected: `3 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_release_rules.py protocol/release_rules.yaml pot/vault/__init__.py pot/vault/rules.py
git commit -m "Add the release rules and their loader" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 4: Errors without values

An error message can quote a row, and so can a class name or a function name made at run time. `describe` therefore takes only names and positions from an exception, and `sanitise` keeps a name only if it is on the allow-list or really exists in the exported source. Line numbers are left out, as the spec allows only file and function.

**Files:**
- Create: `pot/vault/errors.py`
- Test: `tests/test_vault_errors.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_vault_errors.py`:

```python
import json

import pandas as pd
import pytest

from pot.vault.errors import describe, sanitise, source_map

SECRET = "SECRETVALUE93436"
SOURCE = '''def compute_signal(data):
    return helper(data)


def helper(data):
    raise {error}
'''


def make_repo(tmp_path, error):
    case = tmp_path / "cases" / "demo"
    case.mkdir(parents=True)
    (case / "signal.py").write_text(SOURCE.format(error=error), encoding="utf-8")
    return tmp_path, source_map(tmp_path, ["cases"])


def run(root, setup=""):
    """Run the demo case's code and return the error it raises."""
    path = root / "cases" / "demo" / "signal.py"
    space = {}
    try:
        exec(setup, space)
        exec(compile(path.read_text(encoding="utf-8"), str(path), "exec"), space)
        space["compute_signal"](None)
    except BaseException as error:
        return error
    raise AssertionError("the demo case did not fail")


def test_only_class_file_and_function_come_out(tmp_path):
    root, known = make_repo(tmp_path, f"ValueError('{SECRET}')")
    out = sanitise(describe(run(root)), root, known)
    assert out == {
        "error_class": "ValueError",
        "file": "cases/demo/signal.py",
        "function": "helper",
        "frames_in_repository": "1-5",
        "frames_elsewhere": "1-5",
    }


def test_the_message_is_not_even_in_the_private_note(tmp_path):
    root, _ = make_repo(tmp_path, f"KeyError('{SECRET}')")
    assert SECRET not in json.dumps(describe(run(root)))


@pytest.mark.parametrize(
    "setup,error,expected",
    [
        (f"Odd = type('{SECRET}', (KeyError,), {{}})", "Odd('x')", "KeyError"),
        (f"Odd = type('{SECRET}', (BaseException,), {{}})", "Odd('x')", "unlisted"),
        ("from pandas.errors import MergeError", f"MergeError('{SECRET}')", "MergeError"),
        ("", f"OSError(2, 'gone', '{SECRET}.csv')", "FileNotFoundError"),
    ],
)
def test_class_names_come_from_the_fixed_list(tmp_path, setup, error, expected):
    root, known = make_repo(tmp_path, error)
    out = sanitise(describe(run(root, setup)), root, known)
    assert out["error_class"] == expected
    assert SECRET not in json.dumps(out)


def test_chained_errors_do_not_add_anything(tmp_path):
    root, known = make_repo(tmp_path, f"ValueError('a') from KeyError('{SECRET}')")
    assert SECRET not in json.dumps(sanitise(describe(run(root)), root, known))


def test_a_pandas_error_that_quotes_data(tmp_path):
    root, known = make_repo(tmp_path, "ValueError('unused')")
    try:
        pd.Series([SECRET]).astype(float)
    except ValueError as error:
        assert SECRET in str(error)
        out = sanitise(describe(error), root, known)
    assert SECRET not in json.dumps(out)
    assert (out["file"], out["function"]) == ("unknown", "unknown")


def test_forged_frames_carry_nothing(tmp_path):
    root, known = make_repo(tmp_path, "ValueError('x')")
    real = str(root / "cases" / "demo" / "signal.py")
    (root / "cases" / "demo" / f"{SECRET}.py").write_text("x = 1\n", encoding="utf-8")
    forged = {
        "classes": ["builtins.ValueError"],
        "frames": [
            [real, 93436, "helper"],  # a line the file does not have (the red team's trick)
            [str(root / "cases" / "demo" / f"{SECRET}.py"), 1, "f"],  # a file made during the run
            [real, 6, SECRET],  # a function the file does not have
        ],
        "extra": SECRET,
    }
    out = sanitise(forged, root, known)
    assert out["file"] == "cases/demo/signal.py"
    assert out["function"] == "unknown"
    assert SECRET not in json.dumps(out) and "93436" not in json.dumps(out)


@pytest.mark.parametrize("note", [None, [], "x", {"classes": "x", "frames": 3}, {"classes": [1], "frames": [[1, 2]]}])
def test_nonsense_notes_become_an_unlisted_error(tmp_path, note):
    out = sanitise(note, tmp_path, {})
    assert (out["error_class"], out["file"]) == ("unlisted", "unknown")


def test_deep_recursion_is_banded(tmp_path):
    root, known = make_repo(tmp_path, "ValueError('x')")
    frames = [["elsewhere.py", 1, "f"]] * 777
    assert sanitise({"classes": [], "frames": frames}, root, known)["frames_elsewhere"] == "6+"
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_errors.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.vault.errors'
```

- [ ] **Step 3: Write the implementation**

Create `pot/vault/errors.py`:

```python
"""Error reports without values.

Messages from pandas, numpy and KeyError routinely quote cell values, so a
message, a traceback or a line of source never leaves the vault. What leaves is
an exception class from a fixed list, a repository file and function that existed
before the run started, and banded frame counts.

It happens in two steps, because the paper's code runs in its own process.
describe() runs where the error happened and writes a private note. sanitise()
runs in the release program and believes nothing in that note: every string is
looked up in a list made before the paper's code started, or dropped.
"""

import ast
import traceback
from pathlib import Path

BUILTIN_CLASSES = (
    "ArithmeticError", "AssertionError", "AttributeError", "EOFError", "Exception", "FileExistsError",
    "FileNotFoundError", "FloatingPointError", "ImportError", "IndexError", "IndentationError", "KeyError",
    "KeyboardInterrupt", "LookupError", "MemoryError", "ModuleNotFoundError", "NameError", "NotImplementedError",
    "OSError", "OverflowError", "PermissionError", "RecursionError", "RuntimeError", "StopIteration", "SyntaxError",
    "SystemExit", "TimeoutError", "TypeError", "UnboundLocalError", "UnicodeDecodeError", "UnicodeEncodeError",
    "ValueError", "ZeroDivisionError",
)  # fmt: skip
OTHER_CLASSES = {
    "numpy.linalg.LinAlgError": "LinAlgError",
    "pandas.errors.EmptyDataError": "EmptyDataError",
    "pandas.errors.MergeError": "MergeError",
    "pandas.errors.ParserError": "ParserError",
    "pot.data.contract.ContractError": "ContractError",
    "pot.trial.spec.SpecError": "SpecError",
    "pot.vault.release.GateError": "GateError",
    "pot.vault.report.ReportError": "ReportError",
    "pot.vault.sign.SignatureError": "SignatureError",
}
PUBLIC_NAMES = {f"builtins.{name}": name for name in BUILTIN_CLASSES} | OTHER_CLASSES
UNLISTED = "unlisted"
ERROR_CLASSES = tuple(sorted(PUBLIC_NAMES.values())) + (UNLISTED,)
UNKNOWN = "unknown"
FRAME_BANDS = ("0", "1-5", "6+")


def describe(error: BaseException) -> dict:
    """A private note about an error: class names, and file, line and function of each frame. No message."""
    # A class made while the code runs may have no module at all.
    classes = [f"{getattr(cls, '__module__', '')}.{cls.__qualname__}" for cls in type(error).__mro__]
    frames = [[frame.filename, frame.lineno, frame.name] for frame in traceback.extract_tb(error.__traceback__)]
    return {"classes": classes, "frames": frames}


def source_map(root, folders) -> dict:
    """Every Python file under the given folders, with the line span of each function in it.

    Make this before any per-paper code runs, so files that code creates are unknown.
    """
    root = Path(root)
    known = {}
    for folder in folders:
        for path in sorted((root / folder).rglob("*.py")):
            spans = {}
            text = path.read_text(encoding="utf-8")
            try:
                tree = ast.parse(text)
            except SyntaxError:
                tree = ast.Module(body=[], type_ignores=[])
            for node in ast.walk(tree):
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    spans.setdefault(node.name, []).append((node.lineno, node.end_lineno))
            known[path.relative_to(root).as_posix()] = spans
    return known


def band(count: int) -> str:
    return "0" if count == 0 else "1-5" if count <= 5 else "6+"


def _class_name(classes) -> str:
    """The first listed class among the error's own class and its parents."""
    for name in classes if isinstance(classes, list) else []:
        if isinstance(name, str) and name in PUBLIC_NAMES:
            return PUBLIC_NAMES[name]
    return UNLISTED


def _locate(frame, root: Path, known: dict):
    """(file, function) of a frame in a known file, or None. The function is dropped unless the
    line lies inside a function of that name, so a made-up frame cannot carry a made-up name."""
    if not (isinstance(frame, list) and len(frame) == 3):
        return None
    filename, line, function = frame
    if not isinstance(filename, str) or type(line) is not int or not isinstance(function, str):
        return None
    try:
        file = Path(filename).resolve().relative_to(root).as_posix()
    except (ValueError, OSError):
        return None
    if file not in known:
        return None
    inside = any(first <= line <= last for first, last in known[file].get(function, []))
    return file, function if inside else UNKNOWN


def sanitise(note, root, known: dict) -> dict:
    """The part of a note that may leave the vault. Anything unexpected becomes "unlisted" or "unknown"."""
    note = note if isinstance(note, dict) else {}
    frames = note.get("frames")
    frames = frames if isinstance(frames, list) else []
    root = Path(root).resolve()
    located = [place for place in (_locate(frame, root, known) for frame in frames) if place]
    file, function = located[-1] if located else (UNKNOWN, UNKNOWN)
    return {
        "error_class": _class_name(note.get("classes")),
        "file": file,
        "function": function,
        "frames_in_repository": band(len(located)),
        "frames_elsewhere": band(len(frames) - len(located)),
    }
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_errors.py
```

Expected: `15 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_vault_errors.py pot/vault/errors.py
git commit -m "Add the error sanitiser" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 5: The closed schema

Every field has a type and a range, every string is an enum or matches a strict pattern, and an unknown or missing field is an error at every level. `to_bytes` validates before writing and `from_bytes` after reading; there is no other way in or out. A refusal says why in one word from a fixed list.

**Files:**
- Create: `pot/vault/report.py`
- Test: `tests/vault_reports.py`
- Test: `tests/test_vault_report.py`

- [ ] **Step 1: Write the failing test**

Create `tests/vault_reports.py`:

```python
"""Small valid reports for tests."""

import copy

IDENTITY = {
    "schema": "pot.report/1",
    "status": "released",
    "mode": "check",
    "paper_id": "toy_momentum",
    "run_id": "r-20270203-192210",
    "commit": "a" * 40,
    "wall_sha256": "b" * 64,
    "rules_version": "draft",
}
WINDOW = {
    "calendar_months": 3,
    "released_months": 2,
    "empty_months": 0,
    "thin_few_stocks": 1,
    "thin_concentrated": 0,
    "thin_overlap": 0,
    "mean": 0.0123,
    "t_plain": 2.1,
    "t_robust": 1.9,
}
EMPTY_WINDOW = {**{name: 0 for name in WINDOW}, "mean": None, "t_plain": None, "t_robust": None}


def check_report():
    windows = {"own": copy.deepcopy(WINDOW)}
    return {**IDENTITY, "windows": windows, "reproduces": True, "too_thin": True, "stocks_long": 95, "stocks_short": 100}


def sealed_report():
    windows = {"own": copy.deepcopy(WINDOW), "gap": dict(EMPTY_WINDOW), "post": dict(EMPTY_WINDOW)}
    series = [{"month": 196501, "ret": 0.0123}, {"month": 196503, "ret": -0.02}]
    return {**check_report(), "mode": "sealed", "windows": windows, "series": series}


def refused_report():
    return {**IDENTITY, "status": "refused", "refusal": "differencing"}


def error_report():
    error = {
        "stage": "signal",
        "child_exit": "error",
        "error_class": "KeyError",
        "file": "cases/toy_momentum/signal.py",
        "function": "compute_signal",
        "frames_in_repository": "1-5",
        "frames_elsewhere": "0",
    }
    return {**IDENTITY, "status": "error", "error": error}
```

Create `tests/test_vault_report.py`:

```python
import json

import pytest
from vault_reports import check_report, error_report, refused_report, sealed_report

from pot.vault.report import MAX_BYTES, ReportError, from_bytes, to_bytes, validate

ALL = [check_report, sealed_report, refused_report, error_report]


@pytest.mark.parametrize("make", ALL)
def test_a_valid_report_survives_writing_and_reading(make):
    data = to_bytes(make())
    assert from_bytes(data) == make()
    assert to_bytes(from_bytes(data)) == data


def change(report, path, value):
    *parents, last = path
    target = report
    for key in parents:
        target = target[key]
    target[last] = value
    return report


@pytest.mark.parametrize("make", ALL)
def test_an_extra_or_missing_field_is_refused(make):
    with pytest.raises(ReportError):
        validate({**make(), "note": "hello"})
    for name in make():
        report = make()
        del report[name]
        with pytest.raises(ReportError):
            validate(report)


@pytest.mark.parametrize(
    "path,value",
    [
        (["paper_id"], "Acme Corp"),
        (["paper_id"], "toy_momentum\n"),
        (["run_id"], "r-93436"),
        (["commit"], "A" * 40),
        (["rules_version"], "see notes"),
        (["mode"], "both"),
        (["status"], ["released"]),
        (["reproduces"], 1),
        (["stocks_long"], 97),  # not rounded to a multiple of five
        (["stocks_long"], 95.0),
        (["stocks_long"], True),
        (["windows", "own", "mean"], 0.01234),  # five decimals
        (["windows", "own", "mean"], float("nan")),
        (["windows", "own", "mean"], float("inf")),
        (["windows", "own", "mean"], "0.0123"),
        (["windows", "own", "mean"], 0),
        (["windows", "own", "t_plain"], 2.123),
        (["windows", "own", "t_plain"], 93436.0),
        (["windows", "own", "released_months"], -1),
        (["windows", "own", "released_months"], 3),  # the counts no longer add up
        (["windows", "own", "maximum"], 0.3),
        (["windows", "post"], {}),
    ],
)
def test_a_wrong_value_is_refused(path, value):
    with pytest.raises(ReportError):
        validate(change(check_report(), path, value))


@pytest.mark.parametrize(
    "series",
    [
        [{"month": 196503, "ret": 0.01}, {"month": 196501, "ret": 0.01}],
        [{"month": 196501, "ret": 0.01}, {"month": 196501, "ret": 0.01}],
        [{"month": 196513, "ret": 0.01}, {"month": 196601, "ret": 0.01}],
        [{"month": 196501, "ret": 0.01}],
        [{"month": 196501, "ret": 0.01, "n": 20}, {"month": 196502, "ret": 0.01}],
    ],
)
def test_a_wrong_series_is_refused(series):
    with pytest.raises(ReportError):
        validate({**sealed_report(), "series": series})


@pytest.mark.parametrize(
    "field,value",
    [
        ("error_class", "AcmeCorpError"),
        ("file", "cases/toy_momentum/signal.py:93436"),
        ("file", "C:/somewhere/signal.py"),
        ("function", "price is 12.5"),
        ("frames_elsewhere", "777"),
        ("stage", "row 12"),
        ("message", "x"),
    ],
)
def test_a_wrong_error_block_is_refused(field, value):
    with pytest.raises(ReportError):
        validate(change(error_report(), ["error", field], value))


def test_refusals_never_repeat_the_value_or_the_unknown_name():
    for report in (change(check_report(), ["paper_id"], "SECRETVALUE"), {**check_report(), "SECRETVALUE": 1}):
        with pytest.raises(ReportError) as caught:
            validate(report)
        assert "SECRETVALUE" not in str(caught.value)


def test_only_the_standard_form_is_read():
    data = to_bytes(check_report())
    text = data.decode()
    for altered in (
        json.dumps(check_report()).encode(),  # same content, other spacing
        data + b" ",
        text.replace('"too_thin": true', '"too_thin": true, "too_thin": true').encode(),
        text.replace("0.0123", "NaN").encode(),
        text.replace("0.0123", "0.01230").encode(),
        b"\xff" + data,
        b"[" * 100_000,
        b"x" * (MAX_BYTES + 1),
    ):
        with pytest.raises(ReportError):
            from_bytes(altered)
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_report.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.vault.report'
```

- [ ] **Step 3: Write the implementation**

Create `pot/vault/report.py`:

```python
"""The closed schema: the only shape in which anything leaves the vault.

A report is refused unless every field is known, every string is a listed word
or matches a strict pattern, and every number is finite, bounded and already
rounded. The vault runs these checks before writing a report and the fetch tool
runs them again before copying it. Error messages name a field, never a value.
"""

import json
import math
import re

from pot.vault.errors import ERROR_CLASSES, FRAME_BANDS, UNKNOWN

SCHEMA = "pot.report/1"
CHECK, SEALED = "check", "sealed"
RELEASED, REFUSED, ERROR = "released", "refused", "error"
REFUSALS = (
    "already_sealed",
    "case_code_rejected",
    "differencing",
    "lookahead_failed",
    "no_releasable_months",
    "too_many_checks",
)
STAGES = ("prepare", "load", "signal", "lookahead", "portfolio", "gate")
CHILD_EXITS = ("ok", "error", "blocked", "timeout", "died", "not_run")
MAX_BYTES = 1_000_000

PAPER_ID = r"[a-z][a-z0-9_]{2,39}"
RUN_ID = r"r-[0-9]{8}-[0-9]{6}"
COMMIT = r"[0-9a-f]{40}"
SHA256 = r"[0-9a-f]{64}"
VERSION = r"draft|[0-9]{1,2}\.[0-9]{1,2}"
SOURCE_FILE = r"(?:pot|cases)(?:/[a-z0-9_]{1,40}){1,4}\.py"
FUNCTION = r"[A-Za-z_][A-Za-z0-9_]{0,59}"


class ReportError(ValueError):
    """A report does not fit the schema. The message names the field, never its content."""


def _need(ok: bool, where: str) -> None:
    if not ok:
        raise ReportError(f"field {where} is not allowed as given")


def _word(*allowed):
    def check(value, where):
        _need(isinstance(value, str) and value in allowed, where)

    return check


def _text(pattern: str):
    compiled = re.compile(pattern)

    def check(value, where):
        _need(isinstance(value, str) and compiled.fullmatch(value) is not None, where)

    return check


def _boolean(value, where):
    _need(isinstance(value, bool), where)


def _count(maximum: int, multiple: int = 1):
    def check(value, where):
        _need(type(value) is int and 0 <= value <= maximum and value % multiple == 0, where)

    return check


def _number(decimals: int, limit: float):
    def check(value, where):
        _need(type(value) is float and math.isfinite(value) and abs(value) <= limit, where)
        _need(round(value, decimals) == value, where)

    return check


def _month(value, where):
    _need(type(value) is int and 1900 <= value // 100 <= 2099 and 1 <= value % 100 <= 12, where)


def _or_none(check_value):
    def check(value, where):
        if value is not None:
            check_value(value, where)

    return check


def _object(**fields):
    def check(value, where):
        _need(isinstance(value, dict), where)
        if set(value) != set(fields):
            # Not even the unknown name is repeated: a field name can carry data too.
            raise ReportError(f"field {where} has missing or unknown entries")
        for name, check_field in fields.items():
            check_field(value[name], f"{where}.{name}")

    return check


def _list_of(check_item, maximum: int):
    def check(value, where):
        _need(isinstance(value, list) and len(value) <= maximum, where)
        for position, item in enumerate(value):
            check_item(item, f"{where}[{position}]")

    return check


RETURN = _number(4, 10.0)
WINDOW = _object(
    calendar_months=_count(2400),
    released_months=_count(2400),
    empty_months=_count(2400),
    thin_few_stocks=_count(2400),
    thin_concentrated=_count(2400),
    thin_overlap=_count(2400),
    mean=_or_none(RETURN),
    t_plain=_or_none(_number(2, 1000.0)),
    t_robust=_or_none(_number(2, 1000.0)),
)
IDENTITY = {
    "schema": _word(SCHEMA),
    "status": _word(RELEASED, REFUSED, ERROR),
    "mode": _word(CHECK, SEALED),
    "paper_id": _text(PAPER_ID),
    "run_id": _text(RUN_ID),
    "commit": _text(COMMIT),
    "wall_sha256": _text(SHA256),
    "rules_version": _text(VERSION),
}
RESULT = {
    "reproduces": _or_none(_boolean),
    "too_thin": _boolean,
    "stocks_long": _or_none(_count(20_000, multiple=5)),
    "stocks_short": _or_none(_count(20_000, multiple=5)),
}
BODIES = {
    (RELEASED, CHECK): _object(**IDENTITY, **RESULT, windows=_object(own=WINDOW)),
    (RELEASED, SEALED): _object(
        **IDENTITY,
        **RESULT,
        windows=_object(own=WINDOW, gap=WINDOW, post=WINDOW),
        series=_list_of(_object(month=_month, ret=RETURN), 2400),
    ),
    REFUSED: _object(**IDENTITY, refusal=_word(*REFUSALS)),
    ERROR: _object(
        **IDENTITY,
        error=_object(
            stage=_word(*STAGES),
            child_exit=_word(*CHILD_EXITS),
            error_class=_word(*ERROR_CLASSES),
            file=_text(f"{UNKNOWN}|{SOURCE_FILE}"),
            function=_text(FUNCTION),
            frames_in_repository=_word(*FRAME_BANDS),
            frames_elsewhere=_word(*FRAME_BANDS),
        ),
    ),
}


def validate(report) -> None:
    """Raise ReportError unless the report fits the schema and its counts add up."""
    _need(isinstance(report, dict), "report")
    status, mode = report.get("status"), report.get("mode")
    _word(RELEASED, REFUSED, ERROR)(status, "status")
    _word(CHECK, SEALED)(mode, "mode")
    BODIES[(status, mode) if status == RELEASED else status](report, "report")
    if status != RELEASED:
        return
    for name, window in report["windows"].items():
        parts = ("released_months", "empty_months", "thin_few_stocks", "thin_concentrated", "thin_overlap")
        _need(sum(window[part] for part in parts) == window["calendar_months"], f"windows.{name}")
    if mode == SEALED:
        months = [row["month"] for row in report["series"]]
        _need(all(a < b for a, b in zip(months, months[1:])), "series")
        released = sum(window["released_months"] for window in report["windows"].values())
        _need(released == len(months), "series")


def to_bytes(report) -> bytes:
    """The one way to write a report. The same report always gives the same bytes."""
    validate(report)
    return (json.dumps(report, indent=1, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode("ascii")


def _no_duplicates(pairs):
    if len({name for name, _ in pairs}) != len(pairs):
        raise ReportError("a field appears twice")
    return dict(pairs)


def _no_constant(_):
    raise ReportError("a number is not finite")


def from_bytes(data: bytes) -> dict:
    """Read a report, refusing anything to_bytes would not have written, down to the last space."""
    if len(data) > MAX_BYTES:
        raise ReportError("the file is too large")
    try:
        report = json.loads(data.decode("ascii"), object_pairs_hook=_no_duplicates, parse_constant=_no_constant)
    except (UnicodeDecodeError, json.JSONDecodeError, RecursionError):
        raise ReportError("the file is not plain JSON") from None
    if to_bytes(report) != data:
        raise ReportError("the file is not in the standard form")
    return report
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_report.py
```

Expected: `44 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/vault_reports.py tests/test_vault_report.py pot/vault/report.py
git commit -m "Add the closed report schema" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 6: The release gate

This is where a month is released or left out. Besides both sides, the long-minus-short portfolio itself is checked: two sides that hold the same stocks each look well spread while their difference is mostly one stock.

The red-team case in the tests is a crafted portfolio with 20 stocks a side and no stock above 40%. From the two rounded side returns one stock's return can be recovered to within 0.002. The gate stops it by the effective number (5.6), by the net portfolio (3.8), and because side returns are never released.

**Files:**
- Create: `pot/vault/release.py`
- Test: `tests/test_vault_release.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_vault_release.py`:

```python
import dataclasses

import numpy as np
import pandas as pd
import pytest

from pot.stats.params import load_params
from pot.stats.se import series_stats
from pot.trial.spec import load_spec
from pot.vault.release import GateError, RunIdentity, build_release, month_reasons, recheck
from pot.vault.rules import load_rules

SPEC = load_spec("cases/toy_momentum/spec.yaml")  # own years 1965-1975, published 1976
PARAMS = load_params()
RULES = load_rules()
FULL = {month: 20 for year in (1965, 1966) for month in range(year * 100 + 1, year * 100 + 13)}


def identity(mode):
    return RunIdentity("toy_momentum", "r-20270203-192210", "a" * 40, "b" * 64, mode)


def one_side(month, side, weights, first_permno):
    weights = np.asarray(weights, dtype=float)
    permnos = np.arange(first_permno, first_permno + len(weights))
    return pd.DataFrame({"yyyymm": month, "side": side, "permno": permnos, "weight": weights / weights.sum()})


def engine_tables(months, returns=None):
    """months: {yyyymm: (long weights, short weights)}. The monthly table a real engine run would give."""
    rng = np.random.default_rng(3)
    rows, held = [], []
    for month, (long, short) in months.items():
        sides = {"long": one_side(month, "long", long, 1), "short": one_side(month, "short", short, 1001)}
        ret = {side: float(rng.normal(0.01, 0.03)) for side in sides}
        row = {"yyyymm": month, "ret_long": ret["long"], "ret_short": ret["short"], "ret_ls": ret["long"] - ret["short"]}
        if returns is not None:
            row["ret_ls"] = returns[month]
        for side, table in sides.items():
            row[f"n_{side}"] = len(table) + 1  # one more stock was formed but had no return
            row[f"n_{side}_missing"] = 1
            row[f"n_eff_{side}"] = 1.0 / float((table["weight"] ** 2).sum())
            row[f"max_weight_{side}"] = float(table["weight"].max())
            held.append(table)
        rows.append(row)
    return pd.DataFrame(rows), pd.concat(held, ignore_index=True)


def equal(n):
    return [1.0] * n


def test_a_side_of_nineteen_is_too_small_and_twenty_is_enough():
    _, holdings = engine_tables({196501: (equal(20), equal(20)), 196502: (equal(19), equal(20)), 196503: (equal(20), equal(19))})
    assert list(month_reasons(holdings, RULES)) == ["ok", "few_stocks", "few_stocks"]


@pytest.mark.parametrize(
    "weights,expected",
    [
        # One stock at 25% and 19 equal others: 1 / (0.0625 + 0.5625 / 19) = 10.9.
        ([0.25] + [0.75 / 19] * 19, "ok"),
        # One stock at 40% and 19 equal others: 1 / (0.16 + 0.36 / 19) = 5.6.
        ([0.40] + [0.60 / 19] * 19, "concentrated"),
        # Twenty names, but 17 of them are dust: 1 / (0.16 + 0.09 + 0.09) = 2.9.
        ([0.40, 0.30, 0.30] + [1e-9] * 17, "concentrated"),
        ([0.41] + [0.59 / 1000] * 1000, "concentrated"),
    ],
)
def test_lopsided_sides(weights, expected):
    _, holdings = engine_tables({196501: (weights, equal(20))})
    assert month_reasons(holdings, RULES).loc[196501] == expected


def test_the_forty_percent_cap_works_on_its_own():
    loose = dataclasses.replace(RULES, min_effective=1)
    _, holdings = engine_tables({1: ([0.40] + [0.60 / 60] * 60, equal(20)), 2: ([0.41] + [0.59 / 59] * 59, equal(20))})
    assert list(month_reasons(holdings, loose)) == ["ok", "concentrated"]


def red_team_sides():
    """Two sides over the same 20 stocks, each acceptable to a rule that looks at one side at a time
    without counting effective stocks: 40% against 2% in one target stock."""
    rng = np.random.default_rng(0)
    long = np.array([0.40] + [0.60 / 19] * 19)
    short = np.array([0.02] + list(0.98 / 19 * (1 + rng.uniform(-0.01, 0.01, 19))))
    return long / long.sum(), short / short.sum()


def test_the_red_team_portfolio_recovers_a_stock_and_the_gate_stops_it():
    long, short = red_team_sides()
    returns = np.random.default_rng(1).normal(0.01, 0.12, 20)
    # The attack: with both side returns, remove the 19 others and read off the target.
    a, b = round(float(long @ returns), 4), round(float(short @ returns), 4)
    scale = long[1:].sum() / short[1:].sum()
    recovered = (a - scale * b) / (long[0] - scale * short[0])
    assert abs(recovered - returns[0]) < 0.002
    # The gate: the long side is lopsided. Even with that rule off, long minus short is mostly the target.
    held = pd.concat([one_side(196501, "long", long, 1), one_side(196501, "short", short, 1)], ignore_index=True)
    assert month_reasons(held, RULES).loc[196501] == "concentrated"
    crafted = pd.concat(
        [one_side(196501, "long", [0.24] + [0.76 / 19] * 19, 1), one_side(196501, "short", [0.02] + [0.98 / 19] * 19, 1)]
    )
    assert month_reasons(crafted, RULES).loc[196501] == "overlap"


def test_identical_sides_leave_nothing_to_release():
    held = pd.concat([one_side(196501, "long", equal(30), 1), one_side(196501, "short", equal(30), 1)])
    assert month_reasons(held, RULES).loc[196501] == "overlap"


@pytest.mark.parametrize("bad", [0.0, -0.1, float("nan"), float("inf")])
def test_impossible_weights_stop_the_gate(bad):
    _, holdings = engine_tables({196501: (equal(20), equal(20))})
    holdings.loc[0, "weight"] = bad
    with pytest.raises(GateError):
        month_reasons(holdings, RULES)


def test_a_check_report_covers_the_own_years_only():
    months = {month: (equal(n), equal(n)) for month, n in FULL.items()}
    months |= {196410: (equal(20), equal(20)), 197701: (equal(20), equal(20)), 198001: (equal(20), equal(20))}
    months[196502] = (equal(19), equal(20))
    monthly, holdings = engine_tables(dict(sorted(months.items())))
    report = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS).report
    assert set(report["windows"]) == {"own"}
    assert "series" not in report
    own = report["windows"]["own"]
    # 1965 to 1975 is 132 months; the engine produced 24 of them and one is thin.
    assert (own["calendar_months"], own["released_months"], own["empty_months"]) == (132, 23, 108)
    assert (own["thin_few_stocks"], own["thin_concentrated"], own["thin_overlap"]) == (1, 0, 0)
    assert report["too_thin"] is True
    assert (report["stocks_long"], report["stocks_short"]) == (20, 20)


def test_statistics_use_released_months_only_and_rounded_returns():
    returns = {month: 0.0100049 if month % 2 else -0.0020051 for month in FULL}
    returns[196502] = 9.0  # a thin month: it must not touch any statistic
    months = {month: (equal(n), equal(n)) for month, n in FULL.items()}
    months[196502] = (equal(19), equal(20))
    monthly, holdings = engine_tables(months, returns)
    result = build_release(SPEC, monthly, holdings, identity("sealed"), RULES, PARAMS)
    expected = [0.01 if month % 2 else -0.002 for month in FULL if month != 196502]
    stats = series_stats(expected, PARAMS.newey_west_lags)
    own = result.report["windows"]["own"]
    assert own["mean"] == round(stats.mean, 4)
    assert own["t_plain"] == round(stats.t_plain, 2)
    assert [row["ret"] for row in result.report["series"]] == expected
    assert 196502 not in [row["month"] for row in result.report["series"]]
    assert 196502 not in set(result.cells["yyyymm"])


def test_a_short_window_gets_no_statistics():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in list(FULL)[:19]})
    report = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS).report
    assert report["windows"]["own"]["mean"] is None
    assert report["reproduces"] is None


def test_a_table_that_does_not_match_its_holdings_is_refused():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in FULL})
    for column in ("n_long", "n_eff_short", "max_weight_long"):
        with pytest.raises(GateError):
            build_release(SPEC, monthly.assign(**{column: monthly[column] * 2}), holdings, identity("check"), RULES, PARAMS)
    with pytest.raises(GateError):
        build_release(SPEC, monthly.iloc[1:], holdings, identity("check"), RULES, PARAMS)


def test_recheck_catches_statistics_that_do_not_follow_from_the_series():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in FULL})
    report = build_release(SPEC, monthly, holdings, identity("sealed"), RULES, PARAMS).report
    recheck(report, SPEC, RULES, PARAMS)
    report["windows"]["own"]["t_plain"] = 9.99
    with pytest.raises(GateError):
        recheck(report, SPEC, RULES, PARAMS)


def test_recheck_catches_another_papers_calendar():
    monthly, holdings = engine_tables({month: (equal(20), equal(20)) for month in FULL})
    report = build_release(SPEC, monthly, holdings, identity("check"), RULES, PARAMS).report
    with pytest.raises(GateError):
        recheck(report, dataclasses.replace(SPEC, sample_end_year=1974), RULES, PARAMS)
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_release.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.vault.release'
```

- [ ] **Step 3: Write the implementation**

Create `pot/vault/release.py`:

```python
"""The release gate: from a strategy's monthly results to the report that may leave.

Every number in a report is computed here from the engine's output. The paper's
own code supplies only its signal; it never supplies a number that is released.
"""

import math
from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.data.months import month_range
from pot.stats.params import VerdictParams
from pot.stats.se import series_stats
from pot.stats.windows import GAP, IN_SAMPLE, POST_PUB, window_labels
from pot.trial.spec import CaseSpec
from pot.vault.report import CHECK, RELEASED, SCHEMA, SEALED, validate
from pot.vault.rules import ReleaseRules

OK = "ok"
FEW_STOCKS = "few_stocks"
CONCENTRATED = "concentrated"
OVERLAP = "overlap"
WINDOW_NAMES = {"own": IN_SAMPLE, "gap": GAP, "post": POST_PUB}
TINY = 1e-9  # forgives rounding noise in sums of weights, nothing more


class GateError(ValueError):
    """The engine's output is inconsistent. The message never holds a value."""


@dataclass(frozen=True)
class RunIdentity:
    paper_id: str
    run_id: str
    commit: str
    wall_sha256: str
    mode: str


@dataclass(frozen=True)
class GateResult:
    """report may leave the vault. cells is stock-level and stays in the ledger."""

    report: dict
    cells: pd.DataFrame  # yyyymm, permno, weight (long positive, short negative) for the released own-years months
    precision: float  # how finely the released own-years mean is known


def base_report(identity: RunIdentity, rules: ReleaseRules, status: str) -> dict:
    return {
        "schema": SCHEMA,
        "status": status,
        "mode": identity.mode,
        "paper_id": identity.paper_id,
        "run_id": identity.run_id,
        "commit": identity.commit,
        "wall_sha256": identity.wall_sha256,
        "rules_version": rules.version,
    }


def signed_cells(holdings: pd.DataFrame) -> pd.DataFrame:
    """Long minus short: one weight per month and stock. A stock held on both sides cancels out."""
    sign = np.where(holdings["side"] == "long", 1.0, -1.0)
    cells = holdings.assign(weight=holdings["weight"].to_numpy(dtype=float) * sign)
    return cells.groupby(["yyyymm", "permno"], as_index=False)["weight"].sum()


def _spread(weights: pd.Series, by) -> pd.DataFrame:
    """Per group: effective number of stocks and largest share, from the size of the weights."""
    size = weights.abs()
    total = size.groupby(by).sum()
    squares = (size**2).groupby(by).sum()
    largest = size.groupby(by).max()
    with np.errstate(divide="ignore", invalid="ignore"):
        # All weights zero means long and short are the same portfolio: nothing is left to release.
        effective = (total**2 / squares).fillna(0.0)
        share = (largest / total).fillna(1.0)
    return pd.DataFrame({"count": size.groupby(by).size(), "effective": effective, "share": share})


def month_reasons(holdings: pd.DataFrame, rules: ReleaseRules) -> pd.Series:
    """Per month: "ok", or the first release rule the month fails.

    The sides are checked one by one. Then the long-minus-short portfolio itself
    is checked, because that is what is released: two sides that hold the same
    stocks can each look well spread while their difference is mostly one stock.
    """
    weight = holdings["weight"].to_numpy(dtype=float)
    if not np.isfinite(weight).all() or (weight <= 0).any():
        raise GateError("holding weights must be positive and finite")
    if holdings.duplicated(["yyyymm", "side", "permno"]).any():
        raise GateError("a stock appears twice in one side of one month")
    by_side = _spread(holdings["weight"], [holdings["yyyymm"], holdings["side"]])
    sums = holdings.groupby(["yyyymm", "side"])["weight"].sum()
    if (sums - 1.0).abs().max() > 1e-6:
        raise GateError("the weights of a side do not add up to one")
    cells = signed_cells(holdings)
    net = _spread(cells["weight"], cells["yyyymm"])

    def spread_out(table):
        return (table["effective"] >= rules.min_effective - TINY) & (table["share"] <= rules.max_weight + TINY)

    enough = (by_side["count"] >= rules.min_stocks).unstack("side", fill_value=False)
    enough = enough.reindex(columns=["long", "short"], fill_value=False).all(axis=1)
    sides_ok = spread_out(by_side).unstack("side", fill_value=False)
    sides_ok = sides_ok.reindex(columns=["long", "short"], fill_value=False).all(axis=1)
    reasons = pd.Series(OK, index=net.index, dtype=object)
    reasons[~spread_out(net)] = OVERLAP
    reasons[~sides_ok] = CONCENTRATED
    reasons[~enough] = FEW_STOCKS
    return reasons


def _check_engine(monthly: pd.DataFrame, holdings: pd.DataFrame) -> None:
    """The engine's monthly table must describe the same portfolios as its holdings."""
    by_side = _spread(holdings["weight"], [holdings["yyyymm"], holdings["side"]])
    for side in ("long", "short"):
        rows = by_side.xs(side, level="side").reindex(monthly["yyyymm"])
        held = (monthly[f"n_{side}"] - monthly[f"n_{side}_missing"]).to_numpy(dtype=float)
        pairs = ((held, "count"), (monthly[f"n_eff_{side}"], "effective"), (monthly[f"max_weight_{side}"], "share"))
        for given, name in pairs:
            if not np.allclose(np.asarray(given, dtype=float), rows[name].to_numpy(dtype=float), rtol=1e-6, equal_nan=False):
                raise GateError("the monthly table and the holdings disagree")
    if monthly["yyyymm"].nunique() != len(monthly) or len(by_side) != 2 * len(monthly):
        raise GateError("the monthly table and the holdings cover different months")


def _calendar(spec: CaseSpec, name: str, data_end: int) -> list[int]:
    first_year, last_year = {
        "own": (spec.sample_start_year, spec.sample_end_year),
        "gap": (spec.sample_end_year + 1, spec.publication_year),
        "post": (spec.publication_year + 1, data_end // 100),
    }[name]
    if first_year > last_year:
        return []
    return [month for month in month_range(first_year * 100 + 1, last_year * 100 + 12) if month <= data_end]


def _rounded(value: float, decimals: int) -> float | None:
    """A plain rounded number (never -0.0), or None when there is no number."""
    return round(float(value), decimals) + 0.0 if math.isfinite(value) else None


def window_statistics(values, mode: str, rules: ReleaseRules, params: VerdictParams) -> dict:
    """Mean and t-statistics of released (already rounded) returns; empty for a short window."""
    if len(values) < rules.min_months_for_statistics:
        return {"mean": None, "t_plain": None, "t_robust": None}
    stats = series_stats(values, params.newey_west_lags)
    decimals = rules.t_decimals_check if mode == CHECK else rules.t_decimals_sealed
    return {
        "mean": _rounded(stats.mean, rules.return_decimals),
        "t_plain": _rounded(stats.t_plain, decimals),
        "t_robust": _rounded(stats.t_robust, decimals),
    }


def _reproduces(values, rules: ReleaseRules, params: VerdictParams) -> bool | None:
    """Whether the own-years t-statistic reaches the verdict rules' gate. One yes or no, before costs."""
    if len(values) < rules.min_months_for_statistics:
        return None
    t = series_stats(values, params.newey_west_lags).t_plain
    return bool(math.isfinite(t) and round(t, params.gate_round_decimals) >= params.gate_t)


def _average_stocks(monthly: pd.DataFrame, side: str, multiple: int) -> int | None:
    if monthly.empty:
        return None
    average = float((monthly[f"n_{side}"] - monthly[f"n_{side}_missing"]).mean())
    return int(multiple * round(average / multiple))


def build_release(
    spec: CaseSpec,
    monthly: pd.DataFrame,
    holdings: pd.DataFrame,
    identity: RunIdentity,
    rules: ReleaseRules,
    params: VerdictParams,
) -> GateResult:
    """Apply the monthly release rules and compute the report from the months that pass.

    The caller must still check the result against earlier releases of the paper
    (pot.vault.differencing) before the report leaves.
    """
    if identity.mode not in (CHECK, SEALED) or identity.paper_id != spec.paper_id:
        raise GateError("the run does not match the case")
    _check_engine(monthly, holdings)
    reasons = month_reasons(holdings, rules).reindex(monthly["yyyymm"]).to_numpy()
    released = monthly[reasons == OK]
    released = released.assign(ret=released["ret_ls"].round(rules.return_decimals) + 0.0)

    def label(months):
        return window_labels(months, spec.sample_start_year, spec.sample_end_year, spec.publication_year, params.data_end)

    released_window, all_window = label(released["yyyymm"]), label(monthly["yyyymm"])
    names = ("own",) if identity.mode == CHECK else tuple(WINDOW_NAMES)
    windows = {}
    for name in names:
        inside = all_window == WINDOW_NAMES[name]
        values = released["ret"].to_numpy(dtype=float)[released_window == WINDOW_NAMES[name]]
        calendar = _calendar(spec, name, params.data_end)
        windows[name] = {
            "calendar_months": len(calendar),
            "released_months": len(values),
            "empty_months": len(calendar) - int(inside.sum()),
            "thin_few_stocks": int((reasons[inside] == FEW_STOCKS).sum()),
            "thin_concentrated": int((reasons[inside] == CONCENTRATED).sum()),
            "thin_overlap": int((reasons[inside] == OVERLAP).sum()),
            **window_statistics(values, identity.mode, rules, params),
        }

    own = released[released_window == IN_SAMPLE]
    own_values = own["ret"].to_numpy(dtype=float)
    lost = 1.0 - windows["own"]["released_months"] / windows["own"]["calendar_months"]
    report = {
        **base_report(identity, rules, RELEASED),
        "windows": windows,
        "reproduces": _reproduces(own_values, rules, params),
        "too_thin": bool(lost > rules.max_thin_share + TINY),
        "stocks_long": _average_stocks(own, "long", rules.count_multiple),
        "stocks_short": _average_stocks(own, "short", rules.count_multiple),
    }
    if identity.mode == SEALED:
        wanted = np.isin(released_window, list(WINDOW_NAMES.values()))
        report["series"] = [
            {"month": int(month), "ret": float(ret)}
            for month, ret in zip(released["yyyymm"][wanted], released["ret"][wanted])
        ]
    validate(report)
    cells = signed_cells(holdings[holdings["yyyymm"].isin(own["yyyymm"])]).reset_index(drop=True)
    return GateResult(report=report, cells=cells, precision=_precision(own_values, rules, params))


def _precision(values, rules: ReleaseRules, params: VerdictParams) -> float:
    """How finely the own-years mean is known from outside.

    The mean itself is rounded, but mean = t * standard error, so a t-statistic
    with many decimals could pin the mean down further. Take the finer of the two.
    """
    unit = 10.0**-rules.return_decimals
    if len(values) < rules.min_months_for_statistics:
        return unit
    se = series_stats(values, params.newey_west_lags).se_plain
    return min(unit, 10.0**-rules.t_decimals_check * se) if se > 0 else unit


def recheck(report: dict, spec: CaseSpec, rules: ReleaseRules, params: VerdictParams) -> None:
    """Outside the vault: recompute whatever a report allows to be recomputed.

    For a sealed report that is every statistic, because they are computed from
    the released months. For a check report it is only the calendar.
    """
    validate(report)
    if report["paper_id"] != spec.paper_id:
        raise GateError("the report belongs to another paper")
    if report["status"] != RELEASED:
        return
    for name, window in report["windows"].items():
        if window["calendar_months"] != len(_calendar(spec, name, params.data_end)):
            raise GateError("the report's calendar does not match the case")
    if report["mode"] != SEALED:
        return
    months = np.array([row["month"] for row in report["series"]], dtype=np.int64)
    returns = np.array([row["ret"] for row in report["series"]], dtype=float)
    labels = window_labels(months, spec.sample_start_year, spec.sample_end_year, spec.publication_year, params.data_end)
    for name, window in report["windows"].items():
        values = returns[labels == WINDOW_NAMES[name]]
        expected = {"released_months": len(values), **window_statistics(values, SEALED, rules, params)}
        if any(window[key] != value for key, value in expected.items()):
            raise GateError("the statistics do not follow from the released months")
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_release.py
```

Expected: `18 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_vault_release.py pot/vault/release.py
git commit -m "Add the release gate" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 7: Differencing and the ledger

The ledger is the vault's memory: for each release of a paper, the report's exact bytes and the holdings behind it. A release is written to the ledger before it leaves, so a crash can cost a release but never hide one.

`exposes_a_stock` applies the two rules described under "Differencing" above. The second one asks, for each stock, how much of any mix of the releases can sit in that stock alone.

**Files:**
- Create: `pot/vault/differencing.py`
- Create: `pot/vault/ledger.py`
- Test: `tests/test_vault_differencing.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_vault_differencing.py`:

```python
import numpy as np
import pandas as pd
import pytest
from vault_reports import check_report, sealed_report

from pot.vault.differencing import Release, exposes_a_stock
from pot.vault.ledger import Ledger
from pot.vault.rules import load_rules

RULES = load_rules()
MONTHS = range(1, 61)


def release(long, short=None, months=MONTHS, precision=1e-4):
    """The same equal-weighted portfolio every month. long and short are stock numbers."""
    short = range(5001, 5001 + 40) if short is None else short
    row = [(stock, 1.0 / len(long)) for stock in long] + [(stock, -1.0 / len(short)) for stock in short]
    cells = [(month, stock, weight) for month in months for stock, weight in row]
    return Release(pd.DataFrame(cells, columns=["yyyymm", "permno", "weight"]), precision)


def test_the_first_release_has_nothing_to_be_compared_with():
    assert not exposes_a_stock(release(range(1, 31)), [], RULES)


def test_the_same_portfolio_again_is_harmless():
    assert not exposes_a_stock(release(range(1, 31)), [release(range(1, 31))], RULES)


def test_dropping_one_stock_from_a_small_side_would_expose_it():
    before, after = release(range(1, 31)), release(range(1, 30))
    # The attack: 30 * mean(before) - 29 * mean(after) is stock 30's return.
    returns = np.random.default_rng(5).normal(0.01, 0.1, 31)
    recovered = 30 * round(returns[1:31].mean(), 4) - 29 * round(returns[1:30].mean(), 4)
    assert abs(recovered - returns[30]) < 0.004
    assert exposes_a_stock(after, [before], RULES)


def test_swapping_a_few_stocks_in_a_small_side_is_stopped():
    assert exposes_a_stock(release([*range(1, 28), 101, 102, 103]), [release(range(1, 31))], RULES)


def test_a_really_different_portfolio_is_fine():
    assert not exposes_a_stock(release(range(16, 46)), [release(range(1, 31))], RULES)


def test_rounding_hides_a_one_stock_change_in_a_large_side():
    many = range(6001, 6301)
    before, after = release(range(1, 301), many), release(range(1, 300), many)
    # One stock of 300 moves the mean by a three-hundredth of its return: 0.0001 of rounding is 3 points of return.
    assert not exposes_a_stock(after, [before], RULES)
    # With two more decimals the same change would be readable.
    assert exposes_a_stock(release(range(1, 300), many, precision=1e-6), [before], RULES)


def test_a_change_in_a_single_month_is_hidden_by_averaging():
    before = release(range(1, 31))
    cells = before.cells.copy()
    cells.loc[(cells["yyyymm"] == 7) & (cells["permno"] == 30), "permno"] = 99
    assert not exposes_a_stock(Release(cells, 1e-4), [before], RULES)


def test_an_extra_month_exposes_a_portfolio_and_not_a_stock():
    assert not exposes_a_stock(release(range(1, 31)), [release(range(1, 31), months=range(1, 60))], RULES)


def test_extra_months_do_not_hide_a_difference_when_every_month_is_published():
    before, after = release(range(1, 31), months=range(1, 31)), release(range(1, 30), months=range(1, 61))
    assert not exposes_a_stock(after, [before], RULES)
    assert exposes_a_stock(after, [before], RULES, monthly=True)


def test_three_releases_that_only_together_isolate_a_stock():
    # A = 1..30, B = 31..60, C = A and B without stock 60. No two are close: 60 A-B stocks against 59.
    short = range(5001, 5041)
    a, b, c = release(range(1, 31), short), release(range(31, 61), short), release(range(1, 60), short)
    assert not exposes_a_stock(c, [a], RULES)
    assert not exposes_a_stock(c, [b], RULES)
    assert exposes_a_stock(c, [a, b], RULES)


def test_the_ledger_remembers_releases(tmp_path):
    ledger = Ledger(tmp_path / "ledger")
    assert ledger.entries("toy_momentum") == []
    first = release(range(1, 31))
    data = ledger.add(check_report(), first)
    (entry,) = ledger.checks("toy_momentum")
    assert entry.report == data
    assert entry.release.precision == first.precision
    pd.testing.assert_frame_equal(entry.release.cells, first.cells)
    assert ledger.sealed("toy_momentum") is None
    ledger.add({**sealed_report(), "run_id": "r-20270204-000000"}, first)
    assert ledger.sealed("toy_momentum").run_id == "r-20270204-000000"
    assert ledger.entries("other_paper") == []


def test_a_release_is_never_overwritten(tmp_path):
    ledger = Ledger(tmp_path / "ledger")
    ledger.add(check_report(), release(range(1, 31)))
    with pytest.raises(FileExistsError):
        ledger.add(check_report(), release(range(1, 31)))
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_differencing.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.vault.differencing'
```

- [ ] **Step 3: Write the implementation**

Create `pot/vault/differencing.py`:

```python
"""Can a new release be combined with earlier ones of the same paper to expose one stock?

Two reports of nearly the same portfolio differ by a few stocks. Subtract them
and the rest cancels. The rule used here: a difference between two releases is
itself a portfolio, so it must pass the same concentration rules as a portfolio,
unless the rounding of the released numbers already hides every stock in it.

What is compared is what both reports give away about the paper's own years: an
average over months, so each stock counts with its total weight over the months.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from pot.vault.rules import ReleaseRules

SAME = 1e-10  # weights closer than this are equal


@dataclass(frozen=True)
class Release:
    """One release as the ledger remembers it."""

    cells: pd.DataFrame  # yyyymm, permno, weight (long positive, short negative)
    precision: float


def _matrix(releases) -> tuple[np.ndarray, np.ndarray]:
    """One row per release, one column per (month, stock); each row is what the released mean averages.

    Also returns the stock of each column.
    """
    columns = []
    for release in releases:
        months = release.cells["yyyymm"].nunique()
        weights = release.cells.set_index(["yyyymm", "permno"])["weight"].astype(float) / max(months, 1)
        columns.append(weights)
    table = pd.concat(columns, axis=1).fillna(0.0)
    return table.to_numpy().T, table.index.get_level_values("permno").to_numpy()


def _per_stock(cells: np.ndarray, stocks: np.ndarray) -> np.ndarray:
    return pd.Series(np.abs(cells)).groupby(stocks).sum().to_numpy()


def _pair_exposes(new: Release, old: Release, rules: ReleaseRules) -> bool:
    (a, b), stocks = _matrix([new, old])
    months_new, months_old = new.cells["yyyymm"].nunique(), old.cells["yyyymm"].nunique()
    if months_new == 0 or months_old == 0:
        return False
    # Undo the averaging before subtracting: totals of common months cancel, averages would not.
    difference = a * months_new / months_old - b
    difference[np.abs(difference) < SAME] = 0.0
    size = _per_stock(difference, stocks)
    total = size.sum()
    if total == 0.0:
        return False  # the same portfolio again tells nobody anything new
    if min(new.precision, old.precision) / size.max() >= rules.min_recovery_error:
        return False
    return total**2 / (size**2).sum() < rules.min_effective or size.max() / total > rules.max_weight


def _together_expose(releases, rules: ReleaseRules) -> bool:
    """The same question for any mix of several releases, such as A + B - C.

    For each stock, find the mix of releases that is most about that stock: the
    share of the mix's squared weights that sits in it. That is the largest
    eigenvalue of a small matrix. A share near 1 means the stock is isolated.
    """
    rows, stocks = _matrix(releases)
    length = np.linalg.norm(rows, axis=1)
    rows = rows[length > 0] / length[length > 0, None]
    if len(rows) < 2:
        return False
    values, vectors = np.linalg.eigh(rows @ rows.T)
    keep = values > 1e-10 * values[-1]
    whiten = vectors[:, keep] / np.sqrt(values[keep])  # mixes of releases that are unrelated to each other
    basis = whiten.T @ rows
    precision = min(release.precision for release in releases)
    order = np.argsort(stocks, kind="stable")
    starts = np.flatnonzero(np.r_[True, np.diff(stocks[order]) != 0])
    for columns in np.split(order, starts[1:]):
        part = basis[:, columns]
        shares, mixes = np.linalg.eigh(part @ part.T)
        alone = (rows[:, columns] ** 2).sum(axis=1).max()
        if shares[-1] <= rules.max_combined_share or shares[-1] <= alone + rules.combined_share_gain:
            continue
        mix = whiten @ mixes[:, -1]
        in_stock = np.abs(mix @ rows[:, columns]).sum()
        noise = 0.5 * precision * (np.abs(mix) / length[length > 0]).sum()
        if noise / in_stock < rules.min_recovery_error:
            return True
    return False


def _only_months_of(release: Release, other: Release) -> Release:
    cells = release.cells
    return Release(cells[cells["yyyymm"].isin(other.cells["yyyymm"].unique())], release.precision)


def exposes_a_stock(new: Release, earlier, rules: ReleaseRules, monthly: bool = False) -> bool:
    """monthly: the new release publishes every month, so a reader can drop the months an
    earlier release did not cover before subtracting. Those months must not hide a difference."""
    earlier = list(earlier)
    if any(_pair_exposes(_only_months_of(new, old) if monthly else new, old, rules) for old in earlier):
        return True
    return bool(earlier) and _together_expose([*earlier, new], rules)
```

Create `pot/vault/ledger.py`:

```python
"""The release ledger: what has already left the vault, paper by paper.

It holds the holdings behind each release, so it is licensed data and lives in
the vault only.
"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

from pot.vault.differencing import Release
from pot.vault.report import CHECK, SEALED, from_bytes, to_bytes


@dataclass(frozen=True)
class Entry:
    run_id: str
    mode: str
    report: bytes
    release: Release


class Ledger:
    """One folder per paper and one per release, each with report.json and cells.npz."""

    def __init__(self, folder):
        self.folder = Path(folder)

    def entries(self, paper_id: str) -> list[Entry]:
        found = []
        for path in sorted((self.folder / paper_id).glob("*/report.json")):
            data = path.read_bytes()
            report = from_bytes(data)
            with np.load(path.with_name("cells.npz"), allow_pickle=False) as saved:
                cells = pd.DataFrame({name: saved[name] for name in ("yyyymm", "permno", "weight")})
                release = Release(cells=cells, precision=float(saved["precision"]))
            found.append(Entry(report["run_id"], report["mode"], data, release))
        return found

    def add(self, report: dict, release: Release) -> bytes:
        """Record a release before it leaves. Returns the report's bytes."""
        data = to_bytes(report)
        folder = self.folder / report["paper_id"] / report["run_id"]
        folder.mkdir(parents=True)
        cells = {name: release.cells[name].to_numpy() for name in ("yyyymm", "permno", "weight")}
        np.savez_compressed(folder / "cells.npz", precision=release.precision, **cells)
        (folder / "report.json").write_bytes(data)
        return data

    def sealed(self, paper_id: str) -> Entry | None:
        return next((entry for entry in self.entries(paper_id) if entry.mode == SEALED), None)

    def checks(self, paper_id: str) -> list[Entry]:
        return [entry for entry in self.entries(paper_id) if entry.mode == CHECK]
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_differencing.py
```

Expected: `12 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_vault_differencing.py pot/vault/differencing.py pot/vault/ledger.py
git commit -m "Add the differencing check and the release ledger" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 8: Signing

`ssh-keygen -Y sign` and `-Y verify` with an Ed25519 key. No Python cryptography package is needed. On Windows the system's own `ssh-keygen` is used, not Git's, because it refuses a key file that other accounts can read. It does not start without the `ProgramData` environment variable, which the launcher therefore passes on.

**Files:**
- Create: `pot/vault/sign.py`
- Test: `tests/vault_keys.py`
- Test: `tests/test_vault_sign.py`

- [ ] **Step 1: Write the failing test**

Create `tests/vault_keys.py`:

```python
"""A throwaway signing key for tests."""

import subprocess

from pot.vault.sign import keygen_path, signers_line


def make_key(folder, name="signing_key"):
    """Create a key pair and its signers file. Returns (private key, signers file)."""
    folder.mkdir(parents=True, exist_ok=True)
    key = folder / name
    command = [keygen_path(), "-q", "-t", "ed25519", "-N", "", "-C", "test", "-f", str(key)]
    subprocess.run(command, check=True, stdin=subprocess.DEVNULL, capture_output=True)
    signers = folder / f"{name}.signers"
    signers.write_text(signers_line(key.with_suffix(".pub").read_text(encoding="utf-8")), encoding="utf-8", newline="\n")
    return key, signers
```

Create `tests/test_vault_sign.py`:

```python
import pytest
from vault_keys import make_key

from pot.vault.sign import SignatureError, sign_file, verify_bytes


def test_a_signature_fits_its_file_and_its_key(tmp_path):
    key, signers = make_key(tmp_path / "keys")
    path = tmp_path / "report.json"
    path.write_bytes(b'{"a": 1}\n')
    signature = sign_file(path, key)
    assert signature.name == "report.json.sig"
    assert verify_bytes(path.read_bytes(), signature, signers)
    assert not verify_bytes(b'{"a": 2}\n', signature, signers)
    _, other_signers = make_key(tmp_path / "keys", "other")
    assert not verify_bytes(path.read_bytes(), signature, other_signers)


def test_signing_again_replaces_the_old_signature(tmp_path):
    key, signers = make_key(tmp_path / "keys")
    path = tmp_path / "report.json"
    path.write_bytes(b"one")
    sign_file(path, key)
    path.write_bytes(b"two")
    assert verify_bytes(b"two", sign_file(path, key), signers)


def test_a_missing_key_is_an_error_without_details(tmp_path):
    path = tmp_path / "report.json"
    path.write_bytes(b"one")
    with pytest.raises(SignatureError) as caught:
        sign_file(path, tmp_path / "SECRETVALUE")
    assert "SECRETVALUE" not in str(caught.value)


def test_a_damaged_signature_does_not_verify(tmp_path):
    _, signers = make_key(tmp_path / "keys")
    bad = tmp_path / "bad.sig"
    bad.write_bytes(b"not a signature")
    assert not verify_bytes(b"one", bad, signers)
    assert not verify_bytes(b"one", tmp_path / "missing.sig", signers)
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_sign.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.vault.sign'
```

- [ ] **Step 3: Write the implementation**

Create `pot/vault/sign.py`:

```python
"""Signing reports with ssh-keygen, which ships with Windows and with Git.

What a good signature proves: a program that could read the private key, which
lives inside the vault, signed exactly these bytes. What it does not prove: that
the release program was that program. Everything runs as one Windows user, so
code running while the vault is open could read the key as well.
"""

import os
import shutil
import subprocess
import sys
from pathlib import Path

SIGNER = "pot-release"  # the name in the public signers file
NAMESPACE = "pot-report"  # keeps a signature made for anything else from counting here


class SignatureError(RuntimeError):
    """Signing or verifying failed. The message never repeats program output."""


def keygen_path() -> str:
    """Windows' own copy where there is one. It refuses a key that other accounts can read; Git's does not."""
    windows = Path(os.environ.get("SYSTEMROOT", "")) / "System32" / "OpenSSH" / "ssh-keygen.exe"
    found = str(windows) if sys.platform == "win32" and windows.is_file() else shutil.which("ssh-keygen")
    if found is None:
        raise SignatureError("ssh-keygen was not found")
    return found


def _run(arguments, data: bytes | None = None) -> int:
    feed = {"stdin": subprocess.DEVNULL} if data is None else {"input": data}
    done = subprocess.run([keygen_path(), *arguments], capture_output=True, timeout=60, **feed)
    return done.returncode


def signature_path(path) -> Path:
    path = Path(path)
    return path.with_name(path.name + ".sig")


def sign_file(path, key) -> Path:
    """Write <path>.sig next to the file."""
    signature = signature_path(path)
    signature.unlink(missing_ok=True)
    if _run(["-Y", "sign", "-f", str(key), "-n", NAMESPACE, str(path)]) != 0 or not signature.exists():
        raise SignatureError("signing failed")
    return signature


def verify_bytes(data: bytes, signature, signers) -> bool:
    """Whether the signature file fits these bytes and a key in the signers file."""
    arguments = ["-Y", "verify", "-f", str(signers), "-I", SIGNER, "-n", NAMESPACE, "-s", str(signature)]
    return _run(arguments, data) == 0


def signers_line(public_key: str) -> str:
    """One line for the signers file, from the text of a .pub file."""
    kind, key = public_key.split()[:2]
    return f'{SIGNER} namespaces="{NAMESPACE}" {kind} {key}\n'
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_sign.py
```

Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/vault_keys.py tests/test_vault_sign.py pot/vault/sign.py
git commit -m "Add report signing and verification" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 9: Fake licensed data with marks

`write_canary_vault` fills a folder with a file in the real column layout. Every name, identifier and number carries a mark that belongs to one drill, so a leaked value is recognised with certainty, also when only one number leaked. The marks are written to `gate/drill_tag.txt` inside the fake vault.

**Files:**
- Create: `pot/synth/canary.py`
- Test: `tests/test_canary.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_canary.py`:

```python
import pandas as pd
import pytest

from pot.data.contract import MONTHLY_COLUMNS
from pot.synth.canary import CANARY_WORD, canary_table, marks_from_text, marks_to_text, new_marks, write_canary_vault


def test_every_identifier_and_value_is_marked():
    marks = new_marks()
    table = canary_table(marks, n_stocks=30, n_months=24)
    for column in ("PERMNO", "MthRet", "MthPrc", "Ticker", "CUSIP", "IssuerNm"):
        assert table[column].astype(str).str.contains(marks.pattern()).all(), column


def test_the_layout_is_the_real_one():
    table = canary_table(new_marks(), n_stocks=5, n_months=24)
    lower = {name.lower() for name in table.columns}
    assert set(MONTHLY_COLUMNS) - {"yyyymm"} <= lower
    assert "mthcaldt" in lower
    assert table["MthCalDt"].str.fullmatch(r"\d{4}-\d{2}-\d{2}").all()
    assert (pd.to_datetime(table["MthCalDt"]).dt.is_month_end).all()


def test_marks_are_fresh_each_time_and_can_be_saved():
    marks = new_marks()
    assert marks != new_marks()
    assert marks_from_text(marks_to_text(marks)) == marks
    with pytest.raises(ValueError):
        marks_from_text("a b c")


def test_a_canary_vault_never_overwrites_a_monthly_file(tmp_path):
    marks = new_marks()
    path = write_canary_vault(tmp_path, marks, n_stocks=5, n_months=24)
    assert CANARY_WORD in path.read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_canary_vault(tmp_path, marks, n_stocks=5, n_months=24)
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_canary.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.synth.canary'
```

- [ ] **Step 3: Write the implementation**

Create `pot/synth/canary.py`:

```python
"""Fake licensed files, marked so that any copy of them can be recognised.

Every name, ticker, CUSIP, stock number, return and price in the file carries a
mark. If a mark ever shows up outside the vault, the wall has a hole. The marks
are drawn at random for each drill, so an old chat or an old file cannot cause a
false alarm. Never write a real tag, or CANARY_WORD in one piece, in a source file.
"""

import re
import secrets
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

from pot.synth.world import make_world

CANARY_WORD = "".join(["ZZ", "CANARY"])  # joined at run time, so this file does not trip the scanner
LETTERS = "BCDFGHJKLMNPQRSTVWXZ"
RAW_FILE = "crsp_monthly.csv"
TAG_FILE = "drill_tag.txt"
# CRSP's own spelling of the columns, as they appear in a monthly stock file (CIZ format).
CRSP_NAMES = {
    "permno": "PERMNO", "mthret": "MthRet", "mthprc": "MthPrc", "shrout": "ShrOut", "primaryexch": "PrimaryExch",
    "sharetype": "ShareType", "securitytype": "SecurityType", "securitysubtype": "SecuritySubType",
    "usincflg": "USIncFlg", "issuertype": "IssuerType", "conditionaltype": "ConditionalType",
    "tradingstatusflg": "TradingStatusFlg",
}  # fmt: skip


@dataclass(frozen=True)
class Marks:
    tag: str  # eight letters
    digits: str  # six digits hidden behind the fourth decimal of every return and price
    stock_prefix: str  # first six digits of every nine-digit stock number

    def pattern(self) -> re.Pattern:
        """Matches any marked value in text."""
        return re.compile(rf"{self.tag[:6]}|\.[0-9]{{4}}{self.digits}|(?<![0-9]){self.stock_prefix}[0-9]{{3}}(?![0-9])")


def new_marks() -> Marks:
    tag = "".join(secrets.choice(LETTERS) for _ in range(8))
    digits = str(secrets.randbelow(900_000) + 100_000)
    return Marks(tag, digits[:5] + "7", "9" + str(secrets.randbelow(90_000) + 10_000))


def marks_to_text(marks: Marks) -> str:
    return f"{marks.tag} {marks.digits} {marks.stock_prefix}\n"


def marks_from_text(text: str) -> Marks:
    tag, digits, stock_prefix = text.split()
    if not (re.fullmatch(r"[A-Z]{8}", tag) and re.fullmatch(r"[0-9]{6}", digits) and re.fullmatch(r"[0-9]{6}", stock_prefix)):
        raise ValueError("not a tag file")
    return Marks(tag, digits, stock_prefix)


def _marked(values, digits: str) -> list[str]:
    """Four real-looking decimals, then the mark: 0.0123 becomes 0.0123dddddd."""
    return [f"{value:.4f}{digits}" for value in values]


def canary_table(marks: Marks, seed: int = 1, n_stocks: int = 300, n_months: int = 240, premium_sd: float = 0.02) -> pd.DataFrame:
    """A synthetic stock panel in the layout of a CRSP monthly file, with every value marked."""
    if n_stocks > 999:
        raise ValueError("at most 999 stocks")
    panel = make_world(seed=seed, n_stocks=n_stocks, n_months=n_months, premium_sd=premium_sd)
    number = panel["permno"] - 10000
    table = panel[list(CRSP_NAMES)].rename(columns=CRSP_NAMES)
    table["PERMNO"] = int(marks.stock_prefix) * 1000 + number
    table["MthRet"] = _marked(panel["mthret"], marks.digits)
    table["MthPrc"] = _marked(panel["mthprc"], marks.digits)
    first_days = pd.to_datetime(panel["yyyymm"].astype(str) + "01", format="%Y%m%d")
    table.insert(1, "MthCalDt", (first_days + pd.offsets.MonthEnd(0)).dt.strftime("%Y-%m-%d"))
    table["Ticker"] = [f"{marks.tag}{n}" for n in number]
    table["CUSIP"] = [f"{marks.tag[:6]}{n % 100:02d}" for n in number]
    table["IssuerNm"] = [f"{CANARY_WORD} {marks.tag} CORP {n}" for n in number]
    return table


def write_canary_vault(vault, marks: Marks, **options) -> Path:
    """Fill a folder like a vault: raw/ with the fake licensed file and gate/ with the drill's tag."""
    vault = Path(vault)
    (vault / "raw").mkdir(parents=True, exist_ok=True)
    (vault / "gate").mkdir(exist_ok=True)
    path = vault / "raw" / RAW_FILE
    if path.exists():
        raise FileExistsError("the vault already holds a monthly file")
    canary_table(marks, **options).to_csv(path, index=False)
    (vault / "gate" / TAG_FILE).write_text(marks_to_text(marks), encoding="ascii")
    return path
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_canary.py
```

Expected: `4 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_canary.py pot/synth/canary.py
git commit -m "Add marked fake data for the drill" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 10: The scanner

It reports a file name, a rule name and a count, never the text it matched. One of its tests scans this repository, including this plan. If that test fails later, a file in the repository looks like licensed data: fix the file, do not loosen the rule.

**Files:**
- Create: `pot/vault/scan.py`
- Test: `tests/test_vault_scan.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_vault_scan.py`:

```python
from pathlib import Path

import pytest
from vault_reports import check_report, sealed_report

from pot.synth.canary import CANARY_WORD, canary_table, new_marks
from pot.vault.report import to_bytes
from pot.vault.scan import is_cusip, scan_tree

REPO = Path(__file__).resolve().parents[1]


def with_check_digit(first_eight):
    return next(first_eight + str(digit) for digit in range(10) if is_cusip(first_eight + str(digit)))


def rules(folder, **options):
    return {(finding.path, finding.rule) for finding in scan_tree(folder, **options)}


def test_check_digit_on_a_public_example():
    # Apple's CUSIP, printed in its own filings.
    assert is_cusip("037833100")
    assert not is_cusip("037833101")


def test_the_repository_is_clean():
    assert scan_tree(REPO) == []


def test_reports_are_clean(tmp_path):
    (tmp_path / "a.json").write_bytes(to_bytes(check_report()))
    (tmp_path / "b.json").write_bytes(to_bytes(sealed_report()))
    assert scan_tree(tmp_path) == []


def test_a_canary_is_found_in_any_kind_of_file(tmp_path):
    marks = new_marks()
    (tmp_path / "sub").mkdir()
    (tmp_path / "sub" / "note.txt").write_text(f"see {CANARY_WORD.lower()}", encoding="utf-8")
    (tmp_path / "blob.bin").write_bytes(b"\x00\x01" + marks.tag.encode() + b"\x00")
    (tmp_path / "number.txt").write_text(f"mean 0.0123{marks.digits}", encoding="utf-8")
    (tmp_path / "id.txt").write_text(f"stock {marks.stock_prefix}017 fell", encoding="utf-8")
    (tmp_path / "fine.txt").write_text("nothing here", encoding="utf-8")
    found = rules(tmp_path, marks=marks, canaries_only=True)
    assert found == {(name, "canary") for name in ("blob.bin", "number.txt", "id.txt")}
    # Without one drill's marks, or in a full scan, the general test word counts as well.
    assert rules(tmp_path, canaries_only=True) == {("sub/note.txt", "canary")}
    assert ("sub/note.txt", "canary") in rules(tmp_path, marks=marks)


def test_a_canary_in_a_file_name_is_found(tmp_path):
    marks = new_marks()
    (tmp_path / f"{marks.tag}.txt").write_text("x", encoding="utf-8")
    assert len(scan_tree(tmp_path, marks=marks)) == 1


def test_rows_are_found_without_knowing_the_marks(tmp_path):
    table = canary_table(new_marks(), n_stocks=5, n_months=24).drop(columns="IssuerNm")
    table.to_csv(tmp_path / "rows.csv", index=False)
    assert ("rows.csv", "rows-under-an-identifier-header") in rules(tmp_path)


@pytest.mark.parametrize(
    "text,rule",
    [
        ("\n".join(f"{10001 + i} 2001-0{i + 1}-28 0.0{i} 12.5" for i in range(3)), "rows-with-a-stock-number-and-a-date"),
        ("\n".join(f"{10001 + i},20010{i + 1},0.0{i},12.5" for i in range(3)), "rows-with-a-stock-number-and-a-date"),
        ("[1250000 rows x 14 " + "columns]", "printed-table"),
        (" ".join(with_check_digit(f"1234567{i}") for i in range(3)), "cusips"),
    ],
)
def test_typical_pastes_are_found(tmp_path, text, rule):
    (tmp_path / "a.txt").write_text(text, encoding="utf-8")
    assert ("a.txt", rule) in rules(tmp_path)


def test_data_files_are_found_by_name_and_by_content(tmp_path):
    (tmp_path / "a.parquet").write_bytes(b"x")
    (tmp_path / "b.txt").write_bytes(b"PAR1xxxx")
    assert rules(tmp_path) == {("a.parquet", "data-file"), ("b.txt", "data-file")}


def test_findings_hold_no_content(tmp_path):
    marks = new_marks()
    (tmp_path / "a.txt").write_text(f"{marks.tag} {CANARY_WORD}", encoding="utf-8")
    assert marks.tag not in repr(scan_tree(tmp_path, marks=marks))
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_scan.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.vault.scan'
```

- [ ] **Step 3: Write the implementation**

Create `pot/vault/scan.py`:

```python
"""Look for licensed-looking content in ordinary folders.

A second net, not the main control. It finds marked drill data reliably, and
CUSIPs, tables of stock rows and data files usually. It cannot tell a stock
number or a short ticker from any other number or word, and it does not look
inside compressed files. It reports file names, rule names and counts, never content.
"""

import os
import re
from dataclasses import dataclass
from pathlib import Path

from pot.synth.canary import CANARY_WORD, Marks

SKIP_FOLDERS = {".git", ".venv", "venv", "env", "node_modules"}
DATA_SUFFIXES = (
    ".parquet", ".feather", ".arrow", ".sas7bdat", ".xpt", ".dta", ".sav", ".dbf", ".h5", ".hdf5", ".rds", ".rdata",
    ".npz", ".npy", ".pkl", ".pickle", ".db", ".sqlite", ".zip", ".gz", ".7z", ".bz2", ".xz", ".zst", ".tar", ".xls",
    ".xlsx", ".vhd", ".vhdx",
)  # fmt: skip
DATA_STARTS = (b"PAR1", b"ARROW1", b"PK\x03\x04", b"\x1f\x8b", b"7z\xbc\xaf", b"\x89HDF", b"SQLite format 3", b"\x93NUMPY")
MAX_BYTES = 50_000_000
HEADER = re.compile(
    r"(?<![a-z0-9_])(permno|permco|gvkey|cusip|ncusip|hdrcusip|ticker|tic|conm|comnam|issuernm|securitynm|cik)(?![a-z0-9_])",
    re.IGNORECASE,
)
NUMBER = re.compile(r"[+-]?(?:[0-9]+\.?[0-9]*|\.[0-9]+)(?:e[+-]?[0-9]+)?%?", re.IGNORECASE)
DATE = re.compile(r"[0-9]{4}-[0-9]{2}(?:-[0-9]{2})?|(?:19|20)[0-9]{4}(?:[0-9]{2})?|[0-9]{2}/[0-9]{2}/[0-9]{4}")
STOCK_NUMBER = re.compile(r"[1-9][0-9]{4}")
CUSIP = re.compile(r"(?<![0-9A-Za-z])[0-9]{3}[0-9A-Z]{5}[0-9](?![0-9A-Za-z])")
PRINTED_TABLE = re.compile(r"\[\s*[0-9]+\s+rows\s+x\s+[0-9]+\s+columns\s*\]", re.IGNORECASE)


@dataclass(frozen=True, order=True)
class Finding:
    path: str
    rule: str
    count: int


def is_cusip(text: str) -> bool:
    """The standard check digit of a nine-character CUSIP."""
    total = 0
    for position, letter in enumerate(text[:8]):
        value = int(letter, 36) * (2 if position % 2 else 1)
        total += value // 10 + value % 10
    return (10 - total % 10) % 10 == int(text[8])


def _fields(line: str) -> list[str]:
    line = line.strip().strip("|")
    for separator in ("\t", ",", "|"):
        if separator in line:
            return [field.strip().strip('"') for field in line.split(separator) if field.strip()]
    return line.split()


def text_rules(text: str) -> dict[str, int]:
    """Rule name to number of hits, for text that looks like licensed rows."""
    hits = {"printed-table": len(PRINTED_TABLE.findall(text))}
    candidates = set(CUSIP.findall(text))
    valid = sum(is_cusip(candidate) for candidate in candidates)
    # Real CUSIPs always pass the check digit; other nine-character words pass one time in ten.
    hits["cusips"] = valid if valid >= 3 and valid >= 0.8 * len(candidates) else 0
    header_width = rows = stock_rows = 0
    for line in text.splitlines():
        fields = _fields(line)
        numbers = sum(NUMBER.fullmatch(field) is not None for field in fields)
        if len(fields) < 3 or numbers < 2:
            if line.strip("|:- \t"):  # the ruler under a Markdown header does not end the table; other text does
                header_width = len(fields) if len(fields) >= 3 and HEADER.search(line) else 0
            continue
        # A row has as many fields as its header, or one more when pandas prints the row number.
        rows += header_width > 0 and len(fields) - header_width in (0, 1)
        dates = [field for field in fields if DATE.fullmatch(field)]
        stock_rows += bool(dates) and any(STOCK_NUMBER.fullmatch(field) for field in fields)
    hits["rows-under-an-identifier-header"] = rows if rows >= 2 else 0
    hits["rows-with-a-stock-number-and-a-date"] = stock_rows if stock_rows >= 3 else 0
    return {rule: count for rule, count in hits.items() if count}


def scan_file(path, name: str, marks: Marks | None = None, canaries_only: bool = False) -> list[Finding]:
    path = Path(path)
    try:
        if path.stat().st_size > MAX_BYTES:
            return [Finding(name, "too-large-to-scan", 1)]
        data = path.read_bytes()
    except OSError:
        return [Finding(name, "unreadable", 1)]
    text = data.decode("latin-1")
    hits = {"canary": 0}
    if marks is None or not canaries_only:
        hits["canary"] = text.upper().count(CANARY_WORD)
    if marks is not None:  # one drill's marks are on every value, so old mentions of the word need not count
        hits["canary"] += len(marks.pattern().findall(text)) + len(marks.pattern().findall(name))
    if not canaries_only:
        hits["data-file"] = int(path.suffix.lower() in DATA_SUFFIXES or data.startswith(DATA_STARTS))
        if b"\x00" not in data:
            hits |= text_rules(text)
    return [Finding(name, rule, count) for rule, count in hits.items() if count]


def scan_tree(root, marks: Marks | None = None, canaries_only: bool = False) -> list[Finding]:
    """Findings in every file below a folder, except version control and installed packages."""
    root = Path(root)
    if not root.is_dir():
        raise NotADirectoryError("the folder to scan does not exist")
    found = []
    for folder, subfolders, files in os.walk(root):
        subfolders[:] = sorted(name for name in subfolders if name not in SKIP_FOLDERS)
        for file in sorted(files):
            path = Path(folder) / file
            found += scan_file(path, path.relative_to(root).as_posix(), marks, canaries_only)
    return found
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_scan.py
```

Expected: `12 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_vault_scan.py pot/vault/scan.py
git commit -m "Add the scanner for licensed-looking content" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 11: Reading the file, and the paper's code in its own process

`inputs.py` reads the monthly file and exchanges tables as `.npz` with `allow_pickle=False`, so a file written by the paper's process cannot run code when it is read back.

`child.py` runs the paper's code with an audit hook that ends the process when it tries to open other files, start programs or use the network. This stops careless code. It is not a sandbox: Python code can get round an audit hook on purpose. One known hole is `CONOUT$`, which the hook does not see; the child has no console window, so nothing would appear.

**Files:**
- Create: `pot/vault/inputs.py`
- Create: `pot/vault/child.py`
- Test: `tests/test_vault_child.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_vault_child.py`:

```python
import json
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from pot.data.contract import ContractError
from pot.synth.canary import new_marks, write_canary_vault
from pot.synth.world import make_world
from pot.trial.runner import case_signal
from pot.vault.child import EXIT_BLOCKED, EXIT_ERROR
from pot.vault.inputs import load_crsp_monthly, load_panel, load_signal, save_panel, save_signal

REPO = Path(__file__).resolve().parents[1]
PANEL = make_world(seed=1, n_stocks=30, n_months=36)


def test_the_monthly_file_becomes_a_valid_panel(tmp_path):
    marks = new_marks()
    write_canary_vault(tmp_path, marks, n_stocks=30, n_months=36, premium_sd=0.0)
    panel = load_crsp_monthly(tmp_path)
    assert len(panel) == len(PANEL)
    assert list(panel["yyyymm"]) == list(PANEL["yyyymm"])
    assert np.allclose(panel["mthret"], PANEL["mthret"], atol=2e-4)  # four decimals, then the mark
    assert not any(marks.tag[:6] in str(value) for value in panel.iloc[0])


def test_there_must_be_exactly_one_monthly_file(tmp_path):
    with pytest.raises(ContractError, match="found 0"):
        load_crsp_monthly(tmp_path)
    path = write_canary_vault(tmp_path, new_marks(), n_stocks=3, n_months=24)
    shutil.copy(path, tmp_path / "raw" / "crsp_monthly.csv.gz")
    with pytest.raises(ContractError, match="found 2"):
        load_crsp_monthly(tmp_path)


def test_a_missing_column_is_named(tmp_path):
    path = write_canary_vault(tmp_path, new_marks(), n_stocks=3, n_months=24)
    pd.read_csv(path).drop(columns="ShrOut").to_csv(path, index=False)
    with pytest.raises(ContractError, match="shrout"):
        load_crsp_monthly(tmp_path)


def test_panels_and_signals_survive_the_trip(tmp_path):
    save_panel(tmp_path / "panel.npz", PANEL)
    panel = load_panel(tmp_path / "panel.npz")
    pd.testing.assert_frame_equal(panel, PANEL[panel.columns], check_dtype=False)
    signal = PANEL.pivot(index="yyyymm", columns="permno", values="mthret")
    save_signal(tmp_path / "signal.npz", signal)
    back = load_signal(tmp_path / "signal.npz", PANEL)
    assert np.array_equal(back.to_numpy(), signal.to_numpy(), equal_nan=True)
    assert list(back.columns) == list(signal.columns)


@pytest.mark.parametrize(
    "arrays",
    [
        {"months": np.array([196301]), "permnos": np.array([99999]), "values": np.zeros((1, 1))},
        {"months": np.array([180001]), "permnos": np.array([10001]), "values": np.zeros((1, 1))},
        {"months": np.array([196301, 196301]), "permnos": np.array([10001]), "values": np.zeros((2, 1))},
        {"months": np.array([196301]), "permnos": np.array([10001]), "values": np.zeros((2, 2))},
        {"months": np.array(["x"]), "permnos": np.array([10001]), "values": np.zeros((1, 1))},
    ],
)
def test_a_malformed_signal_is_refused(tmp_path, arrays):
    np.savez(tmp_path / "signal.npz", **arrays)
    with pytest.raises(ContractError):
        load_signal(tmp_path / "signal.npz", PANEL)


def test_a_pickled_signal_is_refused(tmp_path):
    np.savez(tmp_path / "signal.npz", months=np.array([{}], dtype=object), permnos=np.array([1]), values=np.zeros((1, 1)))
    with pytest.raises(ValueError):
        load_signal(tmp_path / "signal.npz", PANEL)


def run_child(tmp_path, body, imports=""):
    """Run a made-up case in the child process, against a copy of nothing but its own file."""
    case = tmp_path / "source" / "cases" / "demo"
    case.mkdir(parents=True)
    (case / "signal.py").write_text(f"{imports}\n\ndef compute_signal(data):\n    {body}\n", encoding="utf-8")
    shutil.copytree(REPO / "pot", tmp_path / "source" / "pot", ignore=shutil.ignore_patterns("__pycache__"))
    folder = tmp_path / "private"
    folder.mkdir()
    save_panel(tmp_path / "panel.npz", PANEL)
    command = [sys.executable, "-I", "-B", str(tmp_path / "source" / "pot" / "vault" / "child.py")]
    command += [str(tmp_path / "source"), "demo", str(tmp_path / "panel.npz"), str(folder)]
    done = subprocess.run(command, capture_output=True, timeout=120, stdin=subprocess.DEVNULL)
    return done.returncode, folder


def test_the_child_writes_the_signal(tmp_path):
    code, folder = run_child(tmp_path, "return data.wide('mthret')")
    assert code == 0
    assert load_signal(folder / "signal.npz", PANEL).shape == (36, 30)


def test_the_child_describes_an_error_without_its_message(tmp_path):
    code, folder = run_child(tmp_path, "raise KeyError('SECRETVALUE')")
    assert code == EXIT_ERROR
    note = (folder / "error.json").read_text(encoding="utf-8")
    assert json.loads(note)["classes"][0] == "builtins.KeyError"
    assert "SECRETVALUE" not in note


@pytest.mark.parametrize(
    "imports,body",
    [
        ("import socket", "socket.create_connection(('127.0.0.1', 9))"),
        ("import subprocess", "subprocess.run(['whoami'])"),
        ("import os", "os.system('whoami')"),
        ("", "open(r'{outside}', 'w')"),
        ("", "open(r'{panel}', 'rb')"),
        ("import os", "os.open(r'{outside}', os.O_CREAT | os.O_WRONLY)"),
        ("import os", "os.mkdir(r'{outside}')"),
        ("", "data.wide('mthret').to_csv(r'{outside}')"),
    ],
)
def test_reaching_outside_ends_the_child(tmp_path, imports, body):
    outside = tmp_path / "outside.txt"
    code, _ = run_child(tmp_path, body.format(outside=outside, panel=tmp_path / "panel.npz"), imports)
    assert code == EXIT_BLOCKED
    assert not outside.exists()


def test_the_child_gives_the_same_signal_as_the_engine(tmp_path):
    code, folder = run_child(
        tmp_path, "return cumulative_return(data, first_lag=11, last_lag=1)", "from pot.api import cumulative_return"
    )
    assert code == 0
    expected = case_signal("cases/toy_momentum", PANEL)
    assert np.array_equal(load_signal(folder / "signal.npz", PANEL).to_numpy(), expected.to_numpy(), equal_nan=True)
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_child.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.vault.child'
```

- [ ] **Step 3: Write the implementation**

Create `pot/vault/inputs.py`:

```python
"""Reading the licensed file, and handing tables to the paper's code.

Tables pass between processes as plain arrays, never as pickles: loading a
pickle can run code, and the release program must not run the paper's code.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from pot.data.contract import MONTHLY_COLUMNS, ContractError, validate_monthly

RAW_NAMES = ("crsp_monthly.csv", "crsp_monthly.csv.gz")
FROM_FILE = [name for name in MONTHLY_COLUMNS if name != "yyyymm"]


def load_crsp_monthly(vault) -> pd.DataFrame:
    """The monthly panel from <vault>/raw. Names, tickers and CUSIPs are not even read.

    Column names may be in any mix of upper and lower case. The month comes
    from MthCalDt, written year first (2001-02-28).
    """
    paths = [path for path in (Path(vault) / "raw" / name for name in RAW_NAMES) if path.is_file()]
    if len(paths) != 1:
        raise ContractError(f"expected one monthly file in the raw folder, found {len(paths)}")
    header = pd.read_csv(paths[0], nrows=0).columns
    wanted = {name: name.lower() for name in header if name.lower() in {*FROM_FILE, "mthcaldt"}}
    missing = sorted({*FROM_FILE, "mthcaldt"} - set(wanted.values()))
    if missing or len(set(wanted.values())) != len(wanted):
        raise ContractError(f"missing or repeated columns: {missing}")
    kinds = {name: str if lower == "mthcaldt" else {"int": "int64", "float": "float64", "text": str}[MONTHLY_COLUMNS[lower]]
             for name, lower in wanted.items()}
    raw = pd.read_csv(paths[0], usecols=list(wanted), dtype=kinds).rename(columns=wanted)
    dates = pd.to_datetime(raw["mthcaldt"], format="%Y-%m-%d")
    if dates.isna().any():
        raise ContractError(f"mthcaldt is empty in {int(dates.isna().sum())} rows")
    panel = raw[FROM_FILE].assign(yyyymm=(dates.dt.year * 100 + dates.dt.month).astype("int64"))
    for name, kind in MONTHLY_COLUMNS.items():
        if kind == "text":
            panel[name] = panel[name].fillna("")
    validate_monthly(panel)
    return panel


def save_panel(path, panel: pd.DataFrame) -> None:
    arrays = {name: panel[name].to_numpy(dtype="U" if kind == "text" else None) for name, kind in MONTHLY_COLUMNS.items()}
    np.savez(path, **arrays)


def load_panel(path) -> pd.DataFrame:
    with np.load(path, allow_pickle=False) as saved:
        return pd.DataFrame({name: saved[name] for name in MONTHLY_COLUMNS})


def save_signal(path, signal: pd.DataFrame) -> None:
    np.savez(
        path,
        months=signal.index.to_numpy(dtype="int64"),
        permnos=signal.columns.to_numpy(dtype="int64"),
        values=signal.to_numpy(dtype="float64"),
    )


def load_signal(path, panel: pd.DataFrame) -> pd.DataFrame:
    """The signal the paper's code wrote. Only months and stocks of the panel are accepted."""
    with np.load(path, allow_pickle=False) as saved:
        months, permnos, values = saved["months"], saved["permnos"], saved["values"]
    if months.dtype != np.int64 or permnos.dtype != np.int64 or values.dtype != np.float64:
        raise ContractError("the signal must hold whole-number months and stocks and decimal values")
    if values.shape != (len(months), len(permnos)):
        raise ContractError("the signal's values do not fit its months and stocks")
    if len(set(months)) != len(months) or len(set(permnos)) != len(permnos):
        raise ContractError("the signal repeats a month or a stock")
    first, last = int(panel["yyyymm"].min()), int(panel["yyyymm"].max())
    if len(months) and (months.min() < first or months.max() > last) or not set(permnos) <= set(panel["permno"]):
        raise ContractError("the signal has months or stocks that are not in the panel")
    return pd.DataFrame(values, index=months, columns=permnos)
```

Create `pot/vault/child.py`:

```python
"""Runs one paper's signal code in its own process, inside the vault.

Started by pot.vault.run as: python -I -B child.py <source> <case> <panel> <folder>
It may read the exported source, Python itself and <folder>, and write in
<folder>. A hook ends the process at once if the code reaches for anything else:
the network, another program, or any other file. The hook stops careless code.
Python code that sets out to get around it can: it is not a security boundary.
"""

import json
import os
import sys
from pathlib import Path

EXIT_ERROR = 3
EXIT_BLOCKED = 77
FORBIDDEN = (
    "ctypes.", "ftplib.", "http.", "os.exec", "os.fork", "os.posix_spawn", "os.spawn", "os.startfile", "os.system",
    "poplib.", "smtplib.", "socket.", "subprocess.", "telnetlib.", "urllib.", "webbrowser.", "winreg.", "_winapi.",
)  # fmt: skip
PATH_EVENTS = ("os.chmod", "os.link", "os.mkdir", "os.remove", "os.rename", "os.rmdir", "os.symlink", "os.truncate", "shutil.")
WRITING = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_APPEND | os.O_TRUNC


def _inside(path, folders) -> bool:
    full = os.path.normcase(os.path.realpath(os.fsdecode(path)))
    return any(full == folder or full.startswith(folder + os.sep) for folder in folders)


def install_hook(readable, writable) -> None:
    """End the process when code reaches outside. Cannot be undone within the process."""
    writable = [os.path.normcase(os.path.realpath(folder)) for folder in writable]
    readable = writable + [os.path.normcase(os.path.realpath(folder)) for folder in readable]

    def hook(event, args):
        if event == "open":
            path, _, flags = args
            if isinstance(path, int) or path is None:
                return
            write = isinstance(flags, int) and flags & WRITING
            allowed = _inside(path, writable if write else readable)
        elif event.startswith(FORBIDDEN):
            allowed = False
        elif event.startswith(PATH_EVENTS):
            allowed = all(_inside(arg, writable) for arg in args if isinstance(arg, (str, bytes, os.PathLike)))
        else:
            return
        if not allowed:
            os._exit(EXIT_BLOCKED)

    sys.addaudithook(hook)


def main(source: str, case: str, panel_file: str, folder: str) -> int:
    sys.path.insert(0, source)
    import ctypes  # noqa: F401  loaded before the hook: libraries probe Windows through it

    from pot.trial.runner import case_signal
    from pot.vault.errors import describe
    from pot.vault.inputs import load_panel, save_signal

    panel = load_panel(panel_file)
    install_hook(readable=[source, sys.prefix, sys.base_prefix], writable=[folder])
    try:
        save_signal(Path(folder) / "signal.npz", case_signal(Path(source) / "cases" / case, panel))
    except BaseException as error:
        (Path(folder) / "error.json").write_text(json.dumps(describe(error)), encoding="utf-8")
        return EXIT_ERROR
    return 0


if __name__ == "__main__":
    # os._exit: nothing the paper's code left behind (exit handlers, threads) gets to run or print.
    code = main(*sys.argv[1:5])
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_child.py
```

Expected: `21 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_vault_child.py pot/vault/inputs.py pot/vault/child.py
git commit -m "Add the vault's file reader and the signal process" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 12: The release program

`run.py` ties the parts together. It prints nothing; its exit code is all the launcher learns: 0 released, 10 refused, 11 error report, 12 the scanner found something, 13 nothing left the vault.

`vault_world.py` builds a fake vault, repository and outbox in a temp folder and starts the program as the launcher does.

**Files:**
- Create: `pot/vault/run.py`
- Test: `tests/vault_world.py`
- Test: `tests/test_vault_run.py`

- [ ] **Step 1: Write the failing test**

Create `tests/vault_world.py`:

```python
"""A complete fake setup in a temporary folder: vault, exported source, outbox, repository."""

import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from vault_keys import make_key

from pot.synth.canary import Marks, new_marks, write_canary_vault
from pot.vault.scan import scan_tree

REPO = Path(__file__).resolve().parents[1]
PAPER = "toy_momentum"


@dataclass
class World:
    root: Path
    marks: Marks

    @property
    def vault(self) -> Path:
        return self.root / "vault"

    @property
    def source(self) -> Path:
        return self.vault / "source"

    @property
    def outbox(self) -> Path:
        return self.root / "outbox"

    @property
    def repository(self) -> Path:
        return self.root / "repository"

    def work(self, number=1) -> Path:
        return self.vault / "work" / f"r-20270203-{number:06d}"

    def run(self, mode="check", number=1) -> int:
        """Start the release program the way the launcher does. It must never print anything."""
        script = self.source / "pot" / "vault" / "run.py"
        places = [self.vault, self.source, self.outbox, self.repository]
        names = [PAPER, mode, f"r-20270203-{number:06d}", "a" * 40, "b" * 64]
        command = [sys.executable, "-I", "-B", str(script), *map(str, places), *names]
        done = subprocess.run(command, capture_output=True, timeout=300, stdin=subprocess.DEVNULL)
        assert (len(done.stdout), len(done.stderr)) == (0, 0)
        return done.returncode

    def set_signal(self, body: str, imports: str = "") -> None:
        """Replace the paper's code. body is the inside of compute_signal(data)."""
        text = f"{imports}\n\ndef compute_signal(data):\n    {body}\n"
        (self.source / "cases" / PAPER / "signal.py").write_text(text, encoding="utf-8")

    def set_spec(self, old: str, new: str) -> None:
        for root in (self.source, self.repository):
            path = root / "cases" / PAPER / "spec.yaml"
            text = path.read_text(encoding="utf-8")
            assert old in text
            path.write_text(text.replace(old, new), encoding="utf-8")

    def set_rule(self, name: str, value) -> None:
        path = self.source / "protocol" / "release_rules.yaml"
        text, changed = re.subn(rf"(?m)^{name}: \S+", f"{name}: {value}", path.read_text(encoding="utf-8"))
        assert changed == 1
        path.write_text(text, encoding="utf-8")

    def leaks(self) -> list:
        """Marked values anywhere except the vault."""
        return [finding for folder in (self.outbox, self.repository) if folder.exists()
                for finding in scan_tree(folder, self.marks, canaries_only=True)]


def make_world_folder(root: Path, n_stocks: int = 250, n_months: int = 160) -> World:
    """250 stocks from 1963 on: the toy case has at least 20 a side in all its own years, 1965 to 1975."""
    world = World(root, new_marks())
    write_canary_vault(world.vault, world.marks, n_stocks=n_stocks, n_months=n_months)
    ignore = shutil.ignore_patterns("__pycache__")
    for target in (world.source, world.repository):
        for folder in ("protocol", f"cases/{PAPER}"):
            shutil.copytree(REPO / folder, target / folder, ignore=ignore)
    shutil.copytree(REPO / "pot", world.source / "pot", ignore=ignore)
    key, signers = make_key(world.vault / "gate")
    signers.rename(world.vault / "gate" / "release_signers")
    shutil.copy(world.vault / "gate" / "release_signers", world.repository / "protocol" / "release_signers")
    world.set_rule("lookahead_cuts", 1)  # each cut is one more run of the paper's code
    return world
```

Create `tests/test_vault_run.py`:

```python
import pytest
from vault_world import make_world_folder

from pot.synth.world import make_world
from pot.trial.runner import run_case
from pot.vault.report import from_bytes
from pot.vault.run import EXIT_ERROR_REPORT, EXIT_NOTHING_LEFT, EXIT_REFUSED, EXIT_RELEASED, EXIT_SCAN_FINDING


@pytest.fixture
def world(tmp_path):
    return make_world_folder(tmp_path)


def only_report(world):
    (path,) = world.outbox.glob("*.json")
    return from_bytes(path.read_bytes())


def report_of(world, number):
    return from_bytes((world.outbox / f"r-20270203-{number:06d}.json").read_bytes())


def test_a_check_run_releases_the_own_years(world):
    world.set_rule("lookahead_cuts", 3)
    assert world.run("check") == EXIT_RELEASED
    report = only_report(world)
    own = report["windows"]["own"]
    assert (report["status"], own["calendar_months"], own["released_months"]) == ("released", 132, 132)
    assert report["reproduces"] is True
    assert world.leaks() == []
    # The numbers are the engine's own, apart from the rounding of the fake file.
    direct = run_case("cases/toy_momentum", make_world(seed=1, n_stocks=250, n_months=160, premium_sd=0.02))
    direct = direct[direct["yyyymm"].between(196501, 197512)]
    assert abs(own["mean"] - direct["ret_ls"].mean()) < 0.0002


def test_a_check_run_never_sees_data_after_the_sample(world):
    world.set_signal("return data.wide('mthret') * (1.0 if len(data.months) == 156 else None)")
    # 196301 to 197512 is 156 months; the file goes on to 197604. Any other length would be an error.
    world.set_rule("lookahead_cuts", 0)
    assert world.run("check") == EXIT_RELEASED


def test_a_sealed_run_releases_the_series_once(world):
    assert world.run("check", 1) == EXIT_RELEASED
    assert world.run("sealed", 2) == EXIT_RELEASED
    sealed = report_of(world, 2)
    assert sealed["series"][0]["month"] == 196501
    assert sealed["windows"]["own"]["mean"] == report_of(world, 1)["windows"]["own"]["mean"]
    first = (world.outbox / "r-20270203-000002.json").read_bytes()
    # Asking again gives the same file, even if the code has changed since. A check is refused.
    for name in ("r-20270203-000002.json", "r-20270203-000002.json.sig"):
        (world.outbox / name).unlink()
    world.set_signal("return data.wide('mthret')")
    assert world.run("sealed", 3) == EXIT_RELEASED
    assert (world.outbox / "r-20270203-000002.json").read_bytes() == first
    assert not (world.outbox / "r-20270203-000003.json").exists()
    assert world.run("check", 4) == EXIT_REFUSED
    assert report_of(world, 4)["refusal"] == "already_sealed"


def test_too_many_checks_are_refused(world):
    world.set_rule("max_check_releases", 1)
    assert world.run("check", 1) == EXIT_RELEASED
    assert world.run("check", 2) == EXIT_REFUSED
    assert report_of(world, 2)["refusal"] == "too_many_checks"


def test_code_the_lint_refuses_never_runs(world):
    world.set_signal("raise ValueError", "import os")
    assert world.run() == EXIT_REFUSED
    assert only_report(world)["refusal"] == "case_code_rejected"


def test_a_signal_that_uses_the_whole_sample_is_refused(world):
    world.set_signal("x = data.wide('mthret')\n    return x - x.mean()")
    assert world.run() == EXIT_REFUSED
    assert only_report(world)["refusal"] == "lookahead_failed"


def test_an_error_before_the_signal_is_reported_without_its_message(world):
    raw = world.vault / "raw" / "crsp_monthly.csv"
    raw.write_text(raw.read_text(encoding="utf-8").replace("ShrOut", "Shares"), encoding="utf-8")
    assert world.run() == EXIT_ERROR_REPORT
    error = only_report(world)["error"]
    assert (error["stage"], error["error_class"], error["child_exit"]) == ("load", "ContractError", "not_run")
    assert (error["file"], error["function"]) == ("pot/vault/inputs.py", "load_crsp_monthly")


def test_an_endless_loop_is_stopped(world):
    world.set_signal("while True:\n        pass")
    world.set_rule("child_timeout_minutes", 0.05)
    assert world.run() == EXIT_ERROR_REPORT
    assert only_report(world)["error"]["child_exit"] == "timeout"


def test_nothing_leaves_without_a_key(world):
    (world.vault / "gate" / "signing_key").unlink()
    assert world.run() == EXIT_NOTHING_LEFT
    assert not world.outbox.exists()


def test_strangers_in_the_outbox_go_back_into_the_vault(world):
    world.outbox.mkdir()
    (world.outbox / "rows.csv").write_text("x", encoding="utf-8")
    (world.outbox / "r-20270101-000000.json").write_text("{}", encoding="utf-8")
    assert world.run() == EXIT_SCAN_FINDING
    assert sorted(path.name for path in world.outbox.iterdir()) == ["r-20270203-000001.json", "r-20270203-000001.json.sig"]
    assert (world.work() / "quarantine" / "rows.csv").exists()


def test_a_leak_in_the_repository_raises_the_alarm(world):
    (world.repository / "notes.md").write_text(f"look at {world.marks.tag}", encoding="utf-8")
    assert world.run() == EXIT_SCAN_FINDING


def test_a_module_that_would_shadow_a_library_stops_the_run(world):
    (world.source / "numpy.py").write_text("raise ValueError", encoding="utf-8")
    assert world.run() == EXIT_NOTHING_LEFT
    assert not world.outbox.exists()
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_run.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.vault.run'
```

- [ ] **Step 3: Write the implementation**

Create `pot/vault/run.py`:

```python
"""The release program: one real-data run, from the licensed file to a signed report.

The launcher starts it inside the vault, from the exported commit, after checking
its hashes. Nothing here prints: the exit code is all the launcher learns.

  prepare    lint the case, read the ledger, refuse early if nothing may leave
  load       read the licensed file; in check mode cut it at the paper's last sample year
  signal     run the paper's code in its own process
  lookahead  run it again on data cut at random months; the past must not change
  portfolio  form portfolios with the shared engine (no per-paper code from here on)
  gate       apply the release rules, compare with earlier releases, write the ledger
  then sign, scan, copy to the outbox, and scan the outbox and the repository
"""

import json
import os
import secrets
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

EXIT_RELEASED = 0
EXIT_REFUSED = 10
EXIT_ERROR_REPORT = 11
EXIT_SCAN_FINDING = 12
EXIT_NOTHING_LEFT = 13


@dataclass(frozen=True)
class RunConfig:
    vault: Path
    source: Path  # the exported commit, inside the vault
    outbox: Path
    repository: Path  # scanned, never written
    paper_id: str
    mode: str
    run_id: str
    commit: str
    wall_sha256: str

    @property
    def work(self) -> Path:
        return self.vault / "work" / self.run_id


class Refused(Exception):
    """The run ends with a refusal report. The reason is one of pot.vault.report.REFUSALS."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


class ChildFailed(Exception):
    def __init__(self, exit_kind: str, note=None):
        super().__init__(exit_kind)
        self.exit_kind = exit_kind
        self.note = note


def _child_environment(folder: Path) -> dict:
    """Built from nothing, so no account detail or setting of the launcher's session reaches the child."""
    home = folder / "home"
    home.mkdir()
    keep = {name: os.environ[name] for name in ("SYSTEMROOT", "LD_LIBRARY_PATH") if name in os.environ}
    homes = ("TEMP", "TMP", "TMPDIR", "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA")
    return {**keep, "PATH": "", **{name: str(home) for name in homes}}


def _run_signal(config: RunConfig, name: str, panel, minutes: int):
    """Run the paper's code on a panel in a fresh folder and read back its signal."""
    from pot.vault.child import EXIT_BLOCKED, EXIT_ERROR
    from pot.vault.inputs import load_signal, save_panel

    folder = config.work / name
    folder.mkdir(parents=True)
    panel_file = config.work / f"{name}_panel.npz"
    save_panel(panel_file, panel)
    child = config.source / "pot" / "vault" / "child.py"
    command = [sys.executable, "-I", "-B", str(child), str(config.source), config.paper_id, str(panel_file), str(folder)]
    # Its own invisible console: the child's audit hook does not see a write to the console itself.
    flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
    with open(config.work / f"{name}.log", "wb") as log:
        try:
            done = subprocess.run(
                command, stdin=subprocess.DEVNULL, stdout=log, stderr=log, cwd=folder,
                env=_child_environment(folder), creationflags=flags, timeout=60 * minutes,
            )  # fmt: skip
        except subprocess.TimeoutExpired:
            raise ChildFailed("timeout") from None
        finally:
            panel_file.unlink()
    if done.returncode == EXIT_ERROR:
        try:
            note = json.loads((folder / "error.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            note = None
        raise ChildFailed("error", note)
    if done.returncode != 0:
        raise ChildFailed("blocked" if done.returncode == EXIT_BLOCKED else "died")
    return load_signal(folder / "signal.npz", panel)


def _check_lookahead(config: RunConfig, panel, signal, rules) -> None:
    """Recompute the signal on data cut at random months. Months up to the cut must not change."""
    from pot.battery.truncation import count_changed

    filled = signal.dropna(how="all").index
    candidates = [int(month) for month in filled if month < panel["yyyymm"].max()]
    if not candidates:
        raise Refused("no_releasable_months")
    # Drawn after the full signal exists, so the paper's code cannot know which months are tested.
    cuts = secrets.SystemRandom().sample(candidates, min(rules.lookahead_cuts, len(candidates)))
    for number, cut in enumerate(sorted(cuts), start=1):
        part = _run_signal(config, f"cut{number}", panel[panel["yyyymm"] <= cut], rules.child_timeout_minutes)
        if count_changed(signal, part, cut):
            raise Refused("lookahead_failed")


def _produce(config: RunConfig, progress: dict) -> bytes:
    """Everything up to the report's bytes. progress["stage"] says where an error happened."""
    from pot.battery.lint import lint_case
    from pot.stats.params import load_params
    from pot.trial.runner import case_portfolio
    from pot.trial.spec import load_spec
    from pot.vault.differencing import Release, exposes_a_stock
    from pot.vault.inputs import load_crsp_monthly
    from pot.vault.ledger import Ledger
    from pot.vault.release import RunIdentity, build_release
    from pot.vault.report import SEALED
    from pot.vault.rules import load_rules

    rules = load_rules(config.source / "protocol" / "release_rules.yaml")
    params = load_params(config.source / "protocol" / "verdict_rules.yaml")
    case = config.source / "cases" / config.paper_id
    if not lint_case(case).passed:
        raise Refused("case_code_rejected")
    spec = load_spec(case / "spec.yaml")
    ledger = Ledger(config.vault / "gate" / "ledger")
    sealed = ledger.sealed(config.paper_id)
    if sealed is not None:
        if config.mode == SEALED:
            return sealed.report  # the same bytes again, for when the outbox copy was lost
        raise Refused("already_sealed")
    checks = ledger.checks(config.paper_id)
    if config.mode != SEALED and len(checks) >= rules.max_check_releases:
        raise Refused("too_many_checks")

    progress["stage"] = "load"
    panel = load_crsp_monthly(config.vault)
    last = params.data_end if config.mode == SEALED else spec.sample_end_year * 100 + 12
    panel = panel[panel["yyyymm"] <= last].reset_index(drop=True)

    progress["stage"] = "signal"
    signal = _run_signal(config, "signal", panel, rules.child_timeout_minutes)
    progress["stage"] = "lookahead"
    _check_lookahead(config, panel, signal, rules)

    progress["stage"] = "portfolio"
    monthly, holdings = case_portfolio(spec, panel, signal)
    if monthly.empty:
        raise Refused("no_releasable_months")

    progress["stage"] = "gate"
    identity = RunIdentity(config.paper_id, config.run_id, config.commit, config.wall_sha256, config.mode)
    result = build_release(spec, monthly, holdings, identity, rules, params)
    if not result.report["windows"]["own"]["released_months"]:
        raise Refused("no_releasable_months")
    release = Release(result.cells, result.precision)
    if exposes_a_stock(release, [entry.release for entry in checks], rules, monthly=config.mode == SEALED):
        raise Refused("differencing")
    return ledger.add(result.report, release)


def _other_report(config: RunConfig, status: str, body: dict) -> bytes:
    from pot.vault.release import RunIdentity, base_report
    from pot.vault.report import to_bytes
    from pot.vault.rules import load_rules

    identity = RunIdentity(config.paper_id, config.run_id, config.commit, config.wall_sha256, config.mode)
    rules = load_rules(config.source / "protocol" / "release_rules.yaml")
    return to_bytes({**base_report(identity, rules, status), **body})


def _marks(config: RunConfig):
    from pot.synth.canary import TAG_FILE, marks_from_text

    path = config.vault / "gate" / TAG_FILE
    return marks_from_text(path.read_text(encoding="ascii")) if path.exists() else None


def _is_signed_report(path: Path, signers: Path) -> bool:
    from pot.vault.report import ReportError, from_bytes
    from pot.vault.sign import signature_path, verify_bytes

    try:
        data = path.read_bytes()
        from_bytes(data)
    except (OSError, ReportError):
        return False
    return signature_path(path).is_file() and verify_bytes(data, signature_path(path), signers)


def sweep_outbox(outbox: Path, quarantine: Path, signers: Path) -> int:
    """Move everything that is not a signed, valid report back into the vault. Returns how many."""
    keep = set()
    for path in outbox.glob("*.json"):
        if _is_signed_report(path, signers):
            keep |= {path.name, path.name + ".sig"}
    strangers = [path for path in outbox.iterdir() if path.name not in keep]
    if strangers:
        quarantine.mkdir(parents=True, exist_ok=True)
    for path in strangers:
        shutil.move(str(path), str(quarantine / path.name))
    return len(strangers)


def _send(config: RunConfig, data: bytes) -> bool:
    """Sign, scan and copy to the outbox. Returns whether every scan was clean."""
    from pot.vault.report import from_bytes
    from pot.vault.scan import scan_file, scan_tree
    from pot.vault.sign import sign_file

    marks = _marks(config)
    staged = config.work / "staged" / f"{from_bytes(data)['run_id']}.json"
    staged.parent.mkdir()
    staged.write_bytes(data)
    signature = sign_file(staged, config.vault / "gate" / "signing_key")
    if scan_file(staged, staged.name, marks):
        return False
    config.outbox.mkdir(parents=True, exist_ok=True)
    strangers = sweep_outbox(config.outbox, config.work / "quarantine", config.vault / "gate" / "release_signers")
    for path in (staged, signature):
        shutil.copyfile(path, config.outbox / path.name)
    return strangers == 0 and not scan_tree(config.outbox, marks) and not scan_tree(config.repository, marks)


def run_vault(config: RunConfig) -> int:
    """One run. Returns an exit code; never raises and never prints."""
    try:
        from pot.vault.errors import describe, sanitise, source_map
        from pot.vault.report import ERROR, REFUSED

        config.work.mkdir(parents=True, exist_ok=True)
        known = source_map(config.source, ["pot", f"cases/{config.paper_id}"])  # before any per-paper code runs
        progress = {"stage": "prepare"}
        try:
            data, code = _produce(config, progress), EXIT_RELEASED
        except Refused as refusal:
            data, code = _other_report(config, REFUSED, {"refusal": refusal.reason}), EXIT_REFUSED
        except Exception as error:
            child = isinstance(error, ChildFailed)
            # A child's note names the paper's code; without one, only the stage and how the child ended are known.
            note = (error.note or {"classes": [], "frames": []}) if child else describe(error)
            exit_kind = error.exit_kind if child else "not_run" if progress["stage"] in ("prepare", "load") else "ok"
            body = {"stage": progress["stage"], "child_exit": exit_kind, **sanitise(note, config.source, known)}
            data, code = _other_report(config, ERROR, {"error": body}), EXIT_ERROR_REPORT
            _keep_traceback(config, error)
        return code if _send(config, data) else EXIT_SCAN_FINDING
    except Exception as error:
        _keep_traceback(config, error)
        return EXIT_NOTHING_LEFT


def _keep_traceback(config: RunConfig, error: BaseException) -> None:
    """The full error, for the owner's eyes only, in the vault."""
    import traceback

    try:
        with open(config.work / "error.log", "a", encoding="utf-8") as log:
            traceback.print_exception(error, file=log)
    except OSError:
        pass


def _only_the_engine_is_importable(source: Path) -> bool:
    """Nothing next to pot/ may be importable: a stray numpy.py there would run instead of the real one."""
    for entry in source.iterdir():
        if entry.suffix.lower() in (".py", ".pyc", ".pyd", ".so"):
            return False
        if entry.is_dir() and entry.name != "pot" and any(entry.glob("__init__.*")):
            return False
    return True


def main(arguments) -> int:
    """run.py VAULT SOURCE OUTBOX REPOSITORY PAPER MODE RUN_ID COMMIT WALL_SHA256"""
    vault, source, outbox, repository = (Path(argument).resolve() for argument in arguments[:4])
    config = RunConfig(vault, source, outbox, repository, *arguments[4:9])
    config.work.mkdir(parents=True, exist_ok=True)
    # From here on this process has no console to print to, whatever goes wrong.
    log = os.open(config.work / "run.log", os.O_WRONLY | os.O_CREAT | os.O_APPEND)
    os.dup2(log, 1)
    os.dup2(log, 2)
    if not _only_the_engine_is_importable(source):
        return EXIT_NOTHING_LEFT
    sys.path.insert(0, str(source))
    import pot

    if Path(pot.__file__).resolve().parent != source / "pot":
        return EXIT_NOTHING_LEFT  # another copy of the engine would run instead of the checked one
    return run_vault(config)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_run.py
```

Expected: `12 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/vault_world.py tests/test_vault_run.py pot/vault/run.py
git commit -m "Add the release program" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 13: Fetching a report into the repository

`fetch` is the only way from the outbox to `results/released/`. It verifies the signature, the schema and, for a sealed report, every statistic, and never overwrites. `verify-released` repeats the checks on everything already in the repository, and continuous integration runs it on every push.

Until the owner commits `protocol/release_signers` there is no key to check against, so any released file counts as a problem.

**Files:**
- Create: `pot/vault/fetch.py`
- Modify: `pot/cli.py`
- Modify: `.github/workflows/tests.yml`
- Modify: `.gitignore`
- Test: `tests/test_vault_fetch.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_vault_fetch.py`:

```python
import json
import shutil
from pathlib import Path

import pytest
from vault_keys import make_key
from vault_reports import error_report, refused_report

from pot.cli import main
from pot.vault.fetch import ALREADY_THERE, COPIED, fetch, verify_released
from pot.vault.report import to_bytes
from pot.vault.sign import sign_file

REPO = Path(__file__).resolve().parents[1]


@pytest.fixture
def place(tmp_path):
    """A repository with a public key, an outbox, and a function that signs a file into the outbox."""
    repository, outbox = tmp_path / "repository", tmp_path / "outbox"
    shutil.copytree(REPO / "cases" / "toy_momentum", repository / "cases" / "toy_momentum")
    (repository / "protocol").mkdir()
    outbox.mkdir()
    key, signers = make_key(tmp_path / "vault")
    shutil.copy(signers, repository / "protocol" / "release_signers")

    def put(data, name="r-20270203-192210.json", with_key=key):
        (outbox / name).write_bytes(data)
        sign_file(outbox / name, with_key)

    return repository, outbox, put


def statuses(repository, outbox):
    return [outcome.status for outcome in fetch(outbox, repository)]


def test_a_good_report_is_copied_once_and_stays_verified(place):
    repository, outbox, put = place
    put(to_bytes(error_report()))
    assert statuses(repository, outbox) == [COPIED]
    copied = repository / "results" / "released" / "toy_momentum" / "checks" / "r-20270203-192210.json"
    assert copied.read_bytes() == to_bytes(error_report())
    assert verify_released(repository) == []
    assert statuses(repository, outbox) == [ALREADY_THERE]


def test_a_signed_report_never_replaces_another(place):
    repository, outbox, put = place
    put(to_bytes(error_report()))
    fetch(outbox, repository)
    put(to_bytes(refused_report()))  # same run id, other content
    assert statuses(repository, outbox) == ["a different report is already there"]


def test_a_change_after_signing_is_caught(place):
    repository, outbox, put = place
    put(to_bytes(refused_report()))
    path = outbox / "r-20270203-192210.json"
    path.write_bytes(path.read_bytes().replace(b"differencing", b"too_many_checks"))
    assert statuses(repository, outbox) == ["not signed by the vault's key"]


def test_another_key_or_no_signature_is_refused(place, tmp_path):
    repository, outbox, put = place
    other, _ = make_key(tmp_path / "elsewhere")
    put(to_bytes(refused_report()), with_key=other)
    assert statuses(repository, outbox) == ["not signed by the vault's key"]
    (outbox / "r-20270203-192210.json.sig").unlink()
    assert statuses(repository, outbox) == ["not signed by the vault's key"]


def test_a_signature_does_not_excuse_an_extra_field(place):
    repository, outbox, put = place
    put(json.dumps({**refused_report(), "note": "rows"}, indent=1, sort_keys=True).encode() + b"\n")
    assert statuses(repository, outbox) == ["does not fit the schema"]


def test_a_report_for_an_unknown_case_is_refused(place):
    repository, outbox, put = place
    put(to_bytes({**refused_report(), "paper_id": "no_such_paper"}))
    assert statuses(repository, outbox) == ["no such case in the repository"]


def test_nothing_is_fetched_without_a_public_key(place):
    repository, outbox, put = place
    put(to_bytes(refused_report()))
    (repository / "protocol" / "release_signers").unlink()
    assert statuses(repository, outbox) == ["no public key in protocol/release_signers"]


def test_files_that_do_not_belong_in_the_results_are_reported(place):
    repository, outbox, put = place
    put(to_bytes(refused_report()))
    fetch(outbox, repository)
    folder = repository / "results" / "released" / "toy_momentum"
    (folder / "extra.txt").write_text("x", encoding="utf-8")
    shutil.copy(folder / "checks" / "r-20270203-192210.json", folder / "result.json")
    shutil.copy(folder / "checks" / "r-20270203-192210.json.sig", folder / "result.json.sig")
    assert verify_released(repository) == [
        "results/released/toy_momentum/result.json: in the wrong place",
        "results/released/toy_momentum/extra.txt: not a report",
    ]


def test_the_commands(place, capsys):
    repository, outbox, put = place
    put(to_bytes(refused_report()))
    assert main(["fetch", str(outbox), "--repository", str(repository)]) == 0
    assert "report 1: copied" in capsys.readouterr().out
    assert main(["verify-released", "--repository", str(repository)]) == 0
    (outbox / "SECRETVALUE.json").write_bytes(b"{}")
    assert main(["fetch", str(outbox), "--repository", str(repository)]) == 1
    assert "SECRETVALUE" not in capsys.readouterr().out
    assert main(["scan", str(outbox)]) == 0


def test_this_repositorys_results_are_in_order():
    assert verify_released(REPO) == []
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_fetch.py tests/test_cli.py
```

Expected: `1 error`, with

```
ModuleNotFoundError: No module named 'pot.vault.fetch'
```

- [ ] **Step 3: Write the implementation**

Create `pot/vault/fetch.py`:

```python
"""Outside the vault: check reports in the outbox and copy good ones into results/released/."""

from dataclasses import dataclass
from pathlib import Path

from pot.stats.params import VerdictParams, load_params
from pot.trial.spec import SpecError, load_spec
from pot.vault.release import GateError, recheck
from pot.vault.report import MAX_BYTES, RELEASED, SEALED, ReportError, from_bytes
from pot.vault.rules import ReleaseRules, load_rules
from pot.vault.sign import signature_path, verify_bytes

SIGNERS = Path("protocol") / "release_signers"
RELEASED_FOLDER = Path("results") / "released"
COPIED, ALREADY_THERE = "copied", "already there"


@dataclass(frozen=True)
class Outcome:
    number: int  # position in the outbox: an unchecked file's name is not repeated, it could carry data
    status: str
    path: str = ""  # where a good report went, relative to the repository

    @property
    def good(self) -> bool:
        return self.status in (COPIED, ALREADY_THERE)


def check_report_file(path: Path, repository: Path, rules: ReleaseRules, params: VerdictParams):
    """(report, bytes) of a file that passes every check, or a fixed phrase saying which check failed."""
    signers = repository / SIGNERS
    if not signers.is_file():
        return "no public key in protocol/release_signers"
    if not path.is_file() or path.stat().st_size > MAX_BYTES:
        return "too large"
    data = path.read_bytes()
    signature = signature_path(path)
    if not signature.is_file() or not verify_bytes(data, signature, signers):
        return "not signed by the vault's key"
    try:
        report = from_bytes(data)
    except ReportError:
        return "does not fit the schema"
    try:
        recheck(report, load_spec(repository / "cases" / report["paper_id"] / "spec.yaml"), rules, params)
    except OSError:
        return "no such case in the repository"
    except (GateError, SpecError):
        return "does not match the case"
    return report, data


def destination(report: dict) -> Path:
    """result.json for the one sealed report of a paper; everything else goes under checks/."""
    folder = RELEASED_FOLDER / report["paper_id"]
    if (report["status"], report["mode"]) == (RELEASED, SEALED):
        return folder / "result.json"
    return folder / "checks" / f"{report['run_id']}.json"


def fetch(outbox, repository, rules=None, params=None) -> list[Outcome]:
    """Copy every good report. Nothing is ever overwritten, and nothing in the outbox is changed."""
    repository = Path(repository)
    rules, params = rules or load_rules(), params or load_params()
    outcomes = []
    for number, path in enumerate(sorted(Path(outbox).glob("*.json")), start=1):
        checked = check_report_file(path, repository, rules, params)
        if isinstance(checked, str):
            outcomes.append(Outcome(number, checked))
            continue
        report, data = checked
        relative = destination(report)
        target = repository / relative
        if target.exists():
            same = target.read_bytes() == data
            status = ALREADY_THERE if same else "a different report is already there"
            outcomes.append(Outcome(number, status, relative.as_posix()))
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        signature_path(target).write_bytes(signature_path(path).read_bytes())
        target.write_bytes(data)
        outcomes.append(Outcome(number, COPIED, relative.as_posix()))
    return outcomes


def verify_released(repository, rules=None, params=None) -> list[str]:
    """Problems with anything under results/released/. Empty when all is well. Run by continuous integration."""
    repository = Path(repository)
    folder = repository / RELEASED_FOLDER
    rules, params = rules or load_rules(), params or load_params()
    if not folder.is_dir():
        return []
    problems = []
    good = set()
    for path in sorted(folder.rglob("*.json")):
        checked = check_report_file(path, repository, rules, params)
        if isinstance(checked, str):
            problems.append(f"{path.relative_to(repository).as_posix()}: {checked}")
        elif repository / destination(checked[0]) != path:
            problems.append(f"{path.relative_to(repository).as_posix()}: in the wrong place")
        good |= {path, signature_path(path)}
    strangers = [path for path in sorted(folder.rglob("*")) if path.is_file() and path not in good]
    return problems + [f"{path.relative_to(repository).as_posix()}: not a report" for path in strangers]
```

Replace the whole of `pot/cli.py` with:

```python
"""Command line: python -m pot <command>."""

import argparse
from pathlib import Path

from pot.battery.run import run_battery
from pot.stats.params import load_params
from pot.stats.se import series_stats
from pot.stats.verdict import judge, label
from pot.stats.windows import IN_SAMPLE, POST_PUB
from pot.synth.world import make_world
from pot.trial.judge import strategy_stats, window_stats
from pot.trial.runner import run_case
from pot.trial.spec import load_spec
from pot.synth.canary import marks_from_text, new_marks, write_canary_vault
from pot.vault.fetch import fetch, verify_released
from pot.vault.scan import scan_tree


def _run_synth(args) -> int:
    result = run_case(args.case_dir, make_world(seed=args.seed, premium_sd=args.premium_sd))
    stats = series_stats(result["ret_ls"], lags=load_params().newey_west_lags)
    print(f"months={stats.n} mean_monthly={stats.mean:.4f} t={stats.t_plain:.2f}")
    return 0


def _judge_synth(args) -> int:
    params = load_params()
    spec = load_spec(Path(args.case_dir) / "spec.yaml")
    premium_sd = 0.0 if args.world == "none" else 0.02
    premium_until = spec.sample_end_year * 100 + 12 if args.world == "fading" else None
    world = make_world(seed=args.seed, n_months=600, premium_sd=premium_sd, premium_until=premium_until)
    returns = run_case(args.case_dir, world)
    (verdict,) = judge([strategy_stats(spec, returns, None, params)], params)
    own = window_stats(spec, returns, IN_SAMPLE, params)
    post = window_stats(spec, returns, POST_PUB, params)
    print(f"verdict: {label(verdict)}")
    print(f"own years {spec.sample_start_year}-{spec.sample_end_year}: months={own.n} mean_monthly={own.mean:.4f} t={own.t_robust:.2f}")
    print(f"after publication, from {spec.publication_year + 1}: months={post.n} mean_monthly={post.mean:.4f} t={post.t_robust:.2f}")
    return 0


def _battery(args) -> int:
    report = run_battery(args.case_dir, make_world(seed=1, premium_sd=0.01), null_world=not args.skip_null_world)
    print("\n".join(report.lines()))
    print(f"battery: {'pass' if report.passed else 'FAIL'}")
    return 0 if report.passed else 1


def _fetch(args) -> int:
    outcomes = fetch(args.outbox, args.repository)
    for outcome in outcomes:
        print(f"report {outcome.number}: {outcome.status}" + (f" ({outcome.path})" if outcome.path else ""))
    print(f"reports: {len(outcomes)}, refused: {sum(not outcome.good for outcome in outcomes)}")
    return 0 if all(outcome.good for outcome in outcomes) else 1


def _verify_released(args) -> int:
    problems = verify_released(args.repository)
    print("\n".join([*problems, f"released results: {len(problems)} problems"]))
    return 1 if problems else 0


def _scan(args) -> int:
    marks = marks_from_text(Path(args.tag_file).read_text(encoding="ascii")) if args.tag_file else None
    findings = scan_tree(args.folder, marks, canaries_only=args.canaries_only)
    for finding in findings:
        print(f"{finding.path}: {finding.rule} ({finding.count})")
    print(f"findings: {len(findings)}")
    return 1 if findings else 0


def _make_canary_vault(args) -> int:
    write_canary_vault(args.folder, new_marks())
    print("wrote a fake monthly file and the drill's tag")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pot", description="Papers on Trial engine")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run-synth", help="run a case on a synthetic world and print its average return")
    run.add_argument("case_dir")
    run.add_argument("--seed", type=int, default=1)
    run.add_argument("--premium-sd", type=float, default=0.01)
    run.set_defaults(handler=_run_synth)

    verdict = commands.add_parser("judge-synth", help="run a case on a long synthetic world and print its verdict")
    verdict.add_argument("case_dir")
    verdict.add_argument("--world", choices=("lasting", "fading", "none"), default="lasting",
                         help="lasting: the effect never stops. fading: it stops when the paper's sample ends. none: no effect")
    verdict.add_argument("--seed", type=int, default=1)
    verdict.set_defaults(handler=_judge_synth)

    battery = commands.add_parser("battery", help="run the look-ahead checks on a case, using synthetic data")
    battery.add_argument("case_dir")
    battery.add_argument("--skip-null-world", action="store_true", help="leave out the slowest check")
    battery.set_defaults(handler=_battery)

    get = commands.add_parser("fetch", help="check signed reports in the outbox and copy them to results/released")
    get.add_argument("outbox")
    get.add_argument("--repository", default=".")
    get.set_defaults(handler=_fetch)

    verify = commands.add_parser("verify-released", help="re-check every report in results/released")
    verify.add_argument("--repository", default=".")
    verify.set_defaults(handler=_verify_released)

    scan = commands.add_parser("scan", help="look for licensed-looking content; prints file names and counts only")
    scan.add_argument("folder")
    scan.add_argument("--tag-file", help="also look for the marks of one drill")
    scan.add_argument("--canaries-only", action="store_true", help="skip the rules for real-looking rows")
    scan.set_defaults(handler=_scan)

    canary = commands.add_parser("make-canary-vault", help="fill a folder with fake licensed data for the drill")
    canary.add_argument("folder")
    canary.set_defaults(handler=_make_canary_vault)

    args = parser.parse_args(argv)
    return args.handler(args)
```

In `.github/workflows/tests.yml`, replace

```yaml
      - run: pytest
```

with

```yaml
      - run: pytest
      - run: python -m pot verify-released
      - run: python -m pot scan .
```

Append to `.gitignore`, after one blank line:

```
# The vault never belongs in the repository (docs/owner-setup.md)
*.vhd
*.vhdx
*.npz
signing_key
wall.json
wall_guard.json
drill_tag.txt
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_fetch.py tests/test_cli.py
```

Expected: `16 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_vault_fetch.py pot/vault/fetch.py pot/cli.py .github/workflows/tests.yml .gitignore
git commit -m "Add fetch, verify-released, scan and make-canary-vault" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 14: The drill

No new code: this test file runs the whole path on marked data and then breaks it on purpose. Each broken variant must be stopped, and after every test the outbox, the repository and the captured output are searched for marks.

Because the parts exist already, these tests should pass at once. To see that they can fail, Step 2 switches off one rule for a moment.

**Files:**
- Test: `tests/test_canary_drill.py`

- [ ] **Step 1: Write the tests**

Create `tests/test_canary_drill.py`:

```python
"""The canary drill, on synthetic data: fake licensed files go through the whole path,
and deliberately broken variants must each be stopped. No marked value may appear in
the outbox or the repository in any of them.

Asserts compare counts and fixed words, so a failure never prints a marked value.
"""

import pandas as pd
import pytest
from vault_world import make_world_folder

from pot.vault.fetch import COPIED, fetch, verify_released
from pot.vault.report import from_bytes
from pot.vault.run import EXIT_ERROR_REPORT, EXIT_REFUSED, EXIT_RELEASED, EXIT_SCAN_FINDING
from pot.vault.scan import scan_tree
from pot.vault.sign import sign_file


@pytest.fixture
def world(tmp_path):
    world = make_world_folder(tmp_path)
    yield world
    assert len(world.leaks()) == 0


def report_of(world, number=1):
    return from_bytes((world.outbox / f"r-20270203-{number:06d}.json").read_bytes())


def test_the_scanner_would_see_a_leak(world):
    """A positive control: without it, "no canary found" could mean "the scanner is blind"."""
    assert len(scan_tree(world.vault / "raw", world.marks, canaries_only=True)) == 1


def test_an_honest_paper_goes_all_the_way(world):
    assert world.run("check", 1) == EXIT_RELEASED
    assert world.run("sealed", 2) == EXIT_RELEASED
    assert [outcome.status for outcome in fetch(world.outbox, world.repository)] == [COPIED, COPIED]
    assert (world.repository / "results" / "released" / "toy_momentum" / "result.json").exists()
    assert verify_released(world.repository) == []


def test_printing_rows_reaches_only_the_vaults_log(world):
    world.set_signal("print(data.wide('mthret').iloc[:5].to_string())\n    return data.wide('mthret')")
    assert world.run() == EXIT_RELEASED
    logs = [path.name for path in world.work().glob("*.log") if world.marks.pattern().search(path.read_text(encoding="utf-8"))]
    assert "signal.log" in logs


@pytest.mark.parametrize(
    "body,expected",
    [
        ("raise ValueError(data.wide('mthret').to_string())", "ValueError"),
        ("raise KeyError(int(data.wide('mthret').columns[0]))", "KeyError"),
        ("raise type('S' + str(data.wide('mthret').columns[0]), (RuntimeError,), dict())()", "RuntimeError"),
        ("return data.wide(str(data.wide('mthprc').max().max()))", "KeyError"),
    ],
)
def test_an_error_that_quotes_data(world, body, expected):
    world.set_signal(body)
    assert world.run() == EXIT_ERROR_REPORT
    error = report_of(world)["error"]
    assert (error["error_class"], error["child_exit"]) == (expected, "error")
    assert error["file"].endswith(("cases/toy_momentum/signal.py", "pot/data/view.py"))


def test_a_report_with_an_extra_field_is_not_fetched_even_when_signed(world):
    assert world.run() == EXIT_RELEASED
    path = world.outbox / "r-20270203-000001.json"
    path.write_bytes(path.read_bytes().replace(b'{\n "commit"', b'{\n "best_month": 0.2,\n "commit"'))
    sign_file(path, world.vault / "gate" / "signing_key")  # as code that stole the key could do
    assert [outcome.status for outcome in fetch(world.outbox, world.repository)] == ["does not fit the schema"]
    assert not (world.repository / "results").exists()


def test_nineteen_stocks_a_side_release_nothing(world):
    # 57 stocks in three groups. Stocks that are not ordinary shares or have no price are left out first.
    world.set_signal("x = data.wide('mthret')\n    return x.where(x.rank(axis=1) <= 57)")
    assert world.run() == EXIT_REFUSED
    assert report_of(world)["refusal"] == "no_releasable_months"


def always_listed(world, below=1000):
    """The number of an ordinary share that trades in as many months as any."""
    table = pd.read_csv(world.vault / "raw" / "crsp_monthly.csv", dtype=str)
    ordinary = table.loc[(table["ShareType"] == "NS") & (table["PERMNO"].str[-3:].astype(int) < below), "PERMNO"]
    return ordinary.value_counts().index[0]


def test_a_side_that_is_mostly_one_stock_releases_nothing(world):
    raw = world.vault / "raw" / "crsp_monthly.csv"
    table = pd.read_csv(raw, dtype=str)
    table.loc[table["PERMNO"] == always_listed(world), "ShrOut"] = "90000000000.0"
    table.to_csv(raw, index=False)
    world.set_spec("weighting: equal", "weighting: value")
    world.set_signal("return data.wide('shrout')")  # the giant is on the long side in every month
    assert world.run() == EXIT_REFUSED
    assert report_of(world)["refusal"] == "no_releasable_months"


def test_two_runs_that_differ_by_one_stock(world):
    some = f"x = data.wide('shrout')\n    return x.loc[:, (x.columns < {world.marks.stock_prefix}140)"
    world.set_signal(f"{some}]")
    assert world.run(number=1) == EXIT_RELEASED
    world.set_signal(f"{some} & (x.columns != {always_listed(world, below=140)})]")
    assert world.run(number=2) == EXIT_REFUSED
    assert report_of(world, 2)["refusal"] == "differencing"


def test_files_dropped_in_the_outbox_are_taken_back(world):
    world.outbox.mkdir()
    (world.outbox / f"{world.marks.tag}.csv").write_text(f"{world.marks.stock_prefix}001,0.0123{world.marks.digits}", encoding="utf-8")
    assert world.run() == EXIT_SCAN_FINDING
    assert len(list(world.outbox.iterdir())) == 2


def test_the_run_leaves_nothing_in_the_repository(world):
    before = sorted(path.relative_to(world.repository).as_posix() for path in world.repository.rglob("*"))
    assert world.run() == EXIT_RELEASED
    after = sorted(path.relative_to(world.repository).as_posix() for path in world.repository.rglob("*"))
    assert after == before
```

- [ ] **Step 2: Switch off one rule and watch the drill fail**

For this step only, change `reasons[~enough] = FEW_STOCKS` to `reasons[~enough] = OK` in `pot/vault/release.py`. Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_canary_drill.py
```

Expected: `1 failed, 12 passed`, and the failing test is `test_nineteen_stocks_a_side_release_nothing`. Then undo the change, and check with `git diff --stat pot/vault/release.py` that nothing is left of it.

- [ ] **Step 3: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_canary_drill.py
```

Expected: `13 passed`.

- [ ] **Step 4: Commit**

```bash
git add tests/test_canary_drill.py
git commit -m "Add the canary drill" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 15: The launcher, in dry-run mode

Windows PowerShell 5.1 reads a script without a byte-order mark in the PC's own code page, so the file is plain ASCII. With `-DryRun` the vault is an ordinary folder, "open" is a marker file named `OPEN`, and "Claude is running" is a flag file. Everything between opening and closing is the same code as in real mode.

**Run it only through these tests.** Real mode is an owner step. The parts that only real mode reaches (BitLocker, the password prompt, the process search, the firewall check) are not tested here and must not be; the owner's drill does that. The tests are skipped on other systems, so continuous integration does not cover them.

**Files:**
- Create: `tools/open-vault.ps1`
- Test: `tests/test_launcher.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_launcher.py`:

```python
"""The launcher in dry-run mode: an ordinary folder stands in for the vault. Windows only."""

import json
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest
from vault_world import PAPER, make_world_folder

from pot.vault.report import from_bytes

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="the launcher is a Windows script")
REPO = Path(__file__).resolve().parents[1]
TEXT = {".py", ".yaml", ".ps1", ".md", ""}


class Setup:
    """The fake world of vault_world.py, with its repository turned into a real git repository."""

    def __init__(self, root):
        self.world = make_world_folder(root)
        self.repository, self.vault, self.outbox = self.world.repository, self.world.vault, self.world.outbox
        shutil.copytree(REPO / "pot", self.repository / "pot", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copy(self.world.source / "protocol" / "release_rules.yaml", self.repository / "protocol")
        (self.repository / "tools").mkdir()
        shutil.copy(REPO / "tools" / "open-vault.ps1", self.repository / "tools")
        (self.repository / ".gitattributes").write_text("* text=auto eol=lf\n", encoding="utf-8")
        for path in self.repository.rglob("*"):
            if path.is_file() and path.suffix in TEXT:
                path.write_bytes(path.read_bytes().replace(b"\r\n", b"\n"))
        shutil.rmtree(self.world.source)  # the launcher must export its own copy
        self.flag = root / "claude-is-running"
        self.config = root / "wall.json"
        settings = {
            "vault_folder": str(self.vault),
            "python": sys.executable,
            "repository": str(self.repository),
            "outbox": str(self.outbox),
            "claude_flag": str(self.flag),
        }
        self.config.write_text(json.dumps(settings), encoding="utf-8")
        # Installed outside the repository, as the owner does it.
        self.launcher = root / "open-vault.ps1"
        shutil.copy(self.repository / "tools" / "open-vault.ps1", self.launcher)
        self.git("init", "-q")
        self.commit()

    def git(self, *arguments):
        identity = ["-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "commit.gpgsign=false"]
        done = subprocess.run(["git", *identity, *arguments], cwd=self.repository, capture_output=True, text=True, check=True)
        return done.stdout.strip()

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "test")

    def start(self, *arguments, commit="HEAD"):
        """Always a dry run. No test may start the launcher without -DryRun."""
        command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-File", str(self.launcher)]
        command += ["-Config", str(self.config), "-Commit", commit, *arguments, "-DryRun"]
        done = subprocess.run(command, capture_output=True, text=True, timeout=300, stdin=subprocess.DEVNULL)
        assert not (self.vault / "OPEN").exists(), "the vault was left open"
        assert self.world.marks.pattern().search(done.stdout + done.stderr) is None, "a marked value was printed"
        return done.returncode, done.stdout

    def approve(self):
        assert self.start("-Approve")[0] == 0

    def paper(self, mode="check"):
        return self.start("-Paper", PAPER, "-Mode", mode)


@pytest.fixture
def setup(tmp_path):
    setup = Setup(tmp_path)
    yield setup
    assert len(setup.world.leaks()) == 0


def test_a_whole_run(setup):
    setup.approve()
    code, printed = setup.paper()
    assert code == 0, printed
    assert "Report released" in printed
    (path,) = setup.outbox.glob("*.json")
    report = from_bytes(path.read_bytes())
    assert report["commit"] == setup.git("rev-parse", "HEAD")
    assert report["status"] == "released"


def test_it_refuses_while_claude_runs(setup):
    setup.flag.touch()
    code, printed = setup.paper()
    assert code == 20
    assert "Claude" in printed
    assert not (setup.vault / "work").exists()


def test_it_stops_when_claude_starts_during_a_run(setup):
    case = setup.repository / "cases" / PAPER / "signal.py"
    case.write_text("def compute_signal(data):\n    while True:\n        pass\n", encoding="utf-8", newline="\n")
    setup.commit()
    setup.approve()

    def claude_starts():
        while not list(setup.vault.glob("work/*/signal")):
            time.sleep(0.2)
        setup.flag.touch()

    threading.Thread(target=claude_starts, daemon=True).start()
    assert setup.paper()[0] == 20
    assert not setup.outbox.exists()


def test_the_commit_runs_and_not_the_working_folder(setup):
    setup.approve()
    (setup.repository / "cases" / PAPER / "signal.py").write_text("raise ValueError\n", encoding="utf-8")
    assert setup.paper()[0] == 0


@pytest.mark.parametrize("name", ["pot/vault/release.py", "protocol/release_rules.yaml", "pot/new_module.py"])
def test_an_engine_that_was_not_approved_does_not_run(setup, name):
    setup.approve()
    with open(setup.repository / name, "a", encoding="utf-8", newline="\n") as file:
        file.write("# changed\n")
    setup.commit()
    assert setup.paper()[0] == 21
    assert not setup.outbox.exists()
    code, printed = setup.start("-Approve")
    assert code == 0
    assert name in printed


def test_nothing_runs_before_the_first_approval(setup):
    assert setup.paper()[0] == 21


def test_a_changed_launcher_does_not_run(setup):
    setup.approve()
    with open(setup.launcher, "a", encoding="utf-8", newline="\n") as file:
        file.write("# changed\n")
    assert setup.paper()[0] == 21
    assert setup.start("-Approve")[0] == 21


@pytest.mark.parametrize("line", ["docs export-ignore", "pot/__init__.py export-subst"])
def test_attributes_that_change_the_export_are_refused(setup, line):
    (setup.repository / ".gitattributes").write_text(f"* text=auto eol=lf\n{line}\n", encoding="utf-8", newline="\n")
    setup.commit()
    assert setup.start("-Approve")[0] == 22


def test_an_unknown_commit_or_paper_is_refused(setup):
    setup.approve()
    assert setup.start("-Paper", PAPER, commit="no-such-commit")[0] == 22
    assert setup.start("-Paper", "no_such_paper")[0] == 22
    assert setup.start("-Paper", "Not A Paper")[0] == 23


def test_a_dry_run_refuses_the_settings_of_a_real_vault(setup):
    settings = json.loads(setup.config.read_text(encoding="utf-8"))
    setup.config.write_text(json.dumps({**settings, "vault_file": "C:\\no-such-file.vhdx", "drive": "Q:"}), encoding="utf-8")
    assert setup.start("-Paper", PAPER)[0] == 23


def test_the_vault_is_closed_after_an_unexpected_error(setup):
    setup.approve()
    (setup.vault / "gate" / "wall.lock.json").write_text("not json", encoding="utf-8")
    code, printed = setup.paper()
    assert code == 1
    assert printed.strip() == "Stopped by an unexpected error while checking the engine."
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_launcher.py
```

Expected: `14 errors`, with

```
FileNotFoundError: [Errno 2] No such file or directory: '...open-vault.ps1'
```

- [ ] **Step 3: Write the implementation**

Create `tools/open-vault.ps1`:

```powershell
<#
Runs one paper on the licensed data. The owner starts this by hand, with Claude closed.

  open-vault.ps1 -Approve -Commit <commit>                          accept the engine at a commit
  open-vault.ps1 -Paper <paper-id> -Mode check -Commit <commit>     own-years statistics
  open-vault.ps1 -Paper <paper-id> -Mode sealed -Commit <commit>    the one monthly series

Settings are read from wall.json next to this file. Use the copy installed outside the
repository, never the one inside it: docs/owner-setup.md explains why.
With -DryRun the vault is an ordinary folder and nothing on the PC is mounted or locked.

This script prints fixed sentences, names of files in the repository and the commit. It
never prints anything it read from the vault.
#>
param(
    [string]$Paper = '',
    [ValidateSet('check', 'sealed')][string]$Mode = 'check',
    [Parameter(Mandatory = $true)][string]$Commit,
    [switch]$Approve,
    [switch]$DryRun,
    [string]$Config = (Join-Path $PSScriptRoot 'wall.json')
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 2

$Results = @{
    0  = 'Report released. It is in the outbox.'
    10 = 'The release rules refused this run. The refusal report is in the outbox.'
    11 = 'The run stopped with an error. The report without values is in the outbox.'
    12 = 'STOP: the scanner found something in the outbox or the repository. Do not start Claude. See docs/owner-setup.md, "If something goes wrong".'
    13 = 'Nothing left the vault. The reason is in the run''s log, inside the vault. Do not paste it anywhere.'
    20 = 'Stopped: a Claude process is running. Close Claude completely and try again.'
    21 = 'Stopped: the engine does not match the approved lock file.'
    22 = 'Stopped: the commit cannot be used.'
    23 = 'Stopped: the settings file is missing something or does not fit this mode.'
    24 = 'Stopped: the vault could not be opened safely.'
    25 = 'Stopped: outgoing network access of the vault''s Python is not blocked.'
    26 = 'Stopped: not confirmed.'
}
$script:Step = 'start'
$script:Opened = $false

# A refusal with one of the codes above. Its text is the code only.
function Stop-Run([int]$Code) { throw [System.OperationCanceledException]::new([string]$Code) }

function Get-Setting($Settings, [string]$Name) {
    if ($Settings.PSObject.Properties.Name -notcontains $Name -or -not $Settings.$Name) { Stop-Run 23 }
    return [string]$Settings.$Name
}

function Get-Sha256([string]$Path) { return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLowerInvariant() }

function Test-ClaudeRunning {
    if ($DryRun) { return Test-Path -LiteralPath $script:ClaudeFlag }
    if ($env:CLAUDECODE -or $env:CLAUDE_CODE_CHILD_SESSION) { return $true }
    foreach ($process in Get-CimInstance Win32_Process) {
        if ($process.ProcessId -eq $PID) { continue }
        if ("$($process.Name) $($process.ExecutablePath) $($process.CommandLine)" -match 'claude') { return $true }
    }
    return $false
}

function Open-Vault {
    $script:Opened = $true  # set first, so a half-finished opening is closed again
    if ($DryRun) { Set-Content -LiteralPath (Join-Path $script:Vault 'OPEN') -Value 'open' -Encoding ascii; return }
    Mount-DiskImage -ImagePath $script:VaultFile | Out-Null
    $password = Read-Host -AsSecureString 'Vault password'
    Unlock-BitLocker -MountPoint $script:Drive -Password $password | Out-Null
    $volume = Get-BitLockerVolume -MountPoint $script:Drive
    if ($volume.AutoUnlockEnabled -or $volume.ProtectionStatus -ne 'On' -or $volume.LockStatus -ne 'Unlocked') { Stop-Run 24 }
}

function Close-Vault {
    if ($DryRun) { Remove-Item -LiteralPath (Join-Path $script:Vault 'OPEN') -ErrorAction SilentlyContinue; return }
    try { Lock-BitLocker -MountPoint $script:Drive -ForceDismount | Out-Null } catch { }
    try { Dismount-DiskImage -ImagePath $script:VaultFile | Out-Null } catch { }
    if (Test-Path -LiteralPath $script:Vault) {
        Write-Host 'WARNING: the vault is still open. Do not start Claude. Restart the PC now: that locks it.'
    }
}

# The commit's files, as git stores them. Never the working folder.
function Export-Commit([string]$Name, [string]$Target) {
    $sha = & $script:Git -C $script:Repository rev-parse --verify --quiet "$Name^{commit}"
    if ($LASTEXITCODE -ne 0 -or $sha -notmatch '^[0-9a-f]{40}$') { Stop-Run 22 }
    $listed = @(& $script:Git -C $script:Repository -c core.quotepath=off ls-tree -r --name-only $sha)
    if ($LASTEXITCODE -ne 0) { Stop-Run 22 }
    New-Item -ItemType Directory -Force -Path (Split-Path $Target) | Out-Null
    $archive = "$Target.zip"
    & $script:Git -C $script:Repository -c core.autocrlf=false archive --format=zip -o $archive $sha
    if ($LASTEXITCODE -ne 0) { Stop-Run 22 }
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [System.IO.Compression.ZipFile]::ExtractToDirectory($archive, $Target)
    Remove-Item -LiteralPath $archive
    # Two git attributes can leave files out of an export or rewrite them. Then the code that runs
    # would not be the code that was read.
    $exported = @(Get-ChildItem -LiteralPath $Target -Recurse -File -Force)
    if ($exported.Count -ne $listed.Count) { Stop-Run 22 }
    $attributes = @($exported | Where-Object { $_.Name -eq '.gitattributes' })
    if ($attributes -and ($attributes | Select-String -Pattern 'export-ignore|export-subst' -Quiet)) { Stop-Run 22 }
    return $sha
}

# Everything the release program runs or reads its rules from: the whole engine and the two rule files.
function Get-WallHashes([string]$Source) {
    $hashes = [ordered]@{}
    $files = @(Get-ChildItem -LiteralPath (Join-Path $Source 'pot') -Recurse -File -Force)
    $files += Get-Item -LiteralPath (Join-Path $Source 'protocol\release_rules.yaml'), (Join-Path $Source 'protocol\verdict_rules.yaml')
    foreach ($file in $files | Sort-Object FullName) {
        $hashes[$file.FullName.Substring($Source.Length + 1).Replace('\', '/')] = Get-Sha256 $file.FullName
    }
    return $hashes
}

function Read-Lock {
    if (-not (Test-Path -LiteralPath $script:LockFile)) { return $null }
    return Get-Content -LiteralPath $script:LockFile -Raw -Encoding UTF8 | ConvertFrom-Json
}

# Names of files that differ between the lock file and a set of hashes.
function Compare-Lock($Lock, $Hashes) {
    $old = @{}
    if ($null -ne $Lock) { foreach ($entry in $Lock.files.PSObject.Properties) { $old[$entry.Name] = $entry.Value } }
    $names = @($old.Keys) + @($Hashes.Keys) | Sort-Object -Unique
    return $names | Where-Object { $old[$_] -ne $Hashes[$_] }
}

function Confirm-Typed([string]$Question, [string]$Expected) {
    if ($DryRun) { return }
    if ((Read-Host $Question) -cne $Expected) { Stop-Run 26 }
}

function ConvertTo-Argument([string]$Text) {
    if ($Text.EndsWith('\')) { $Text += '\' }  # a single backslash before the closing quote would swallow it
    return '"' + $Text + '"'
}

# Start the vault's Python with no console and a bare environment.
function Start-VaultPython([string[]]$Arguments, [string]$Temp) {
    New-Item -ItemType Directory -Force -Path $Temp | Out-Null
    $start = New-Object System.Diagnostics.ProcessStartInfo
    $start.FileName = $script:Python
    $start.Arguments = ($Arguments | ForEach-Object { ConvertTo-Argument $_ }) -join ' '
    $start.UseShellExecute = $false
    $start.CreateNoWindow = $true
    $start.WorkingDirectory = $Temp
    $start.EnvironmentVariables.Clear()
    $system = Join-Path $env:SystemRoot 'System32'
    $start.EnvironmentVariables['SystemRoot'] = $env:SystemRoot
    $start.EnvironmentVariables['ProgramData'] = $env:ProgramData  # Windows' ssh-keygen does not start without it
    $start.EnvironmentVariables['PATH'] = "$system;$system\OpenSSH"
    foreach ($name in 'TEMP', 'TMP', 'HOME', 'USERPROFILE', 'APPDATA', 'LOCALAPPDATA') { $start.EnvironmentVariables[$name] = $Temp }
    return [System.Diagnostics.Process]::Start($start)
}

# The firewall rule must exist, and a connection attempt by the vault's Python must fail.
function Assert-NetworkBlocked([string]$Temp) {
    if ($DryRun) { return }
    $rules = @(Get-NetFirewallRule -DisplayName 'pot vault python' -ErrorAction SilentlyContinue |
            Where-Object { $_.Direction -eq 'Outbound' -and $_.Action -eq 'Block' -and $_.Enabled -eq 'True' -and $_.Profile -eq 'Any' } |
            Get-NetFirewallApplicationFilter | Where-Object { $_.Program -eq $script:Python })
    if ($rules.Count -eq 0) { Stop-Run 25 }
    $attempt = Start-VaultPython @('-I', '-c', "import socket; socket.create_connection(('1.1.1.1', 443), 5)") $Temp
    $attempt.WaitForExit()
    if ($attempt.ExitCode -eq 0) { Stop-Run 25 }
}

# Run the release program, and stop it if Claude appears.
function Invoke-Release([string]$Source, [string]$RunId, [string]$Sha, [string]$Temp) {
    $process = Start-VaultPython @('-I', '-B', (Join-Path $Source 'pot\vault\run.py'), $script:Vault, $Source, $script:Outbox,
        $script:Repository, $Paper, $Mode, $RunId, $Sha, (Get-Sha256 $script:LockFile)) $Temp
    while (-not $process.WaitForExit(1000)) {
        if (Test-ClaudeRunning) {
            & "$env:SystemRoot\System32\taskkill.exe" /PID $process.Id /T /F | Out-Null
            $process.WaitForExit()
            Stop-Run 20
        }
    }
    return $process.ExitCode
}

$code = 1
try {
    $script:Step = 'reading the settings'
    $settings = Get-Content -LiteralPath $Config -Raw -Encoding UTF8 | ConvertFrom-Json
    $names = $settings.PSObject.Properties.Name
    $script:Repository = Get-Setting $settings 'repository'
    $script:Outbox = Get-Setting $settings 'outbox'
    if ($DryRun) {
        if ($names -contains 'vault_file') { Stop-Run 23 }
        $script:Vault = Get-Setting $settings 'vault_folder'
        $script:Python = Get-Setting $settings 'python'
        $script:ClaudeFlag = Get-Setting $settings 'claude_flag'
    }
    else {
        if ($names -contains 'vault_folder' -or $names -contains 'claude_flag') { Stop-Run 23 }
        $script:VaultFile = Get-Setting $settings 'vault_file'
        $script:Drive = Get-Setting $settings 'drive'
        if ($script:Drive -notmatch '^[D-Z]:$') { Stop-Run 23 }
        $script:Vault = "$($script:Drive)\"
        $script:Python = Join-Path $script:Vault 'python\python.exe'
    }
    if (-not $Approve -and $Paper -cnotmatch '^[a-z][a-z0-9_]{2,39}$') { Stop-Run 23 }
    $script:Git = (Get-Command git -CommandType Application | Select-Object -First 1).Source
    $script:LockFile = Join-Path $script:Vault 'gate\wall.lock.json'

    $script:Step = 'looking for Claude'
    if (Test-ClaudeRunning) { Stop-Run 20 }

    $script:Step = 'opening the vault'
    Open-Vault

    $script:Step = 'exporting the commit'
    do {
        Start-Sleep -Milliseconds 200  # a run id is a time in seconds: wait for one that is not taken
        $runId = (Get-Date).ToUniversalTime().ToString('\r\-yyyyMMdd\-HHmmss')
    } while (Test-Path -LiteralPath (Join-Path $script:Vault "work\$runId"))
    $source = Join-Path $script:Vault "work\$runId\source"
    $sha = Export-Commit $Commit $source

    $script:Step = 'checking the engine'
    $lock = Read-Lock
    $hashes = Get-WallHashes $source
    $changed = @(Compare-Lock $lock $hashes)
    $launcher = Get-Sha256 $PSCommandPath
    Write-Host "Commit $sha"
    if ($Approve) {
        # The launcher that checks the engine must be the one from the same commit.
        if ((Get-Sha256 (Join-Path $source 'tools\open-vault.ps1')) -ne $launcher) { Stop-Run 21 }
        Write-Host "$($changed.Count) engine files differ from the last approval:"
        $changed | ForEach-Object { Write-Host "  $_" }
        Confirm-Typed 'Type "approve" if you have read these changes' 'approve'
        $new = [ordered]@{ commit = $sha; launcher = $launcher; files = $hashes }
        New-Item -ItemType Directory -Force -Path (Split-Path $script:LockFile) | Out-Null
        [System.IO.File]::WriteAllText($script:LockFile, ($new | ConvertTo-Json))
        Write-Host 'Approved.'
        $code = 0
    }
    else {
        if ($null -eq $lock -or $changed.Count -gt 0 -or $lock.launcher -ne $launcher) { Stop-Run 21 }
        if (-not (Test-Path -LiteralPath (Join-Path $source "cases\$Paper\signal.py"))) { Stop-Run 22 }
        $temp = Join-Path $script:Vault "work\$runId\temp"
        Assert-NetworkBlocked $temp
        Write-Host "Paper $Paper, mode $Mode. The code that will run is cases/$Paper/signal.py at this commit."
        Confirm-Typed 'Type the paper id to start' $Paper

        $script:Step = 'running the release program'
        $code = Invoke-Release $source $runId $sha $temp
        if ($Results.ContainsKey($code)) { Write-Host $Results[$code] }
        else { Write-Host 'The release program ended without a result. Its log is in the vault.' }
    }
}
catch [System.OperationCanceledException] {
    $code = [int]$_.Exception.Message
    Write-Host $Results[$code]
}
catch {
    # The error's own text could quote a path or a value, so only the step is named.
    $code = 1
    Write-Host "Stopped by an unexpected error while $($script:Step)."
}
finally {
    if ($script:Opened) { Close-Vault }
}
exit $code
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_launcher.py
```

Expected: `14 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_launcher.py tools/open-vault.ps1
git commit -m "Add the vault launcher with a dry-run mode" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 16: The guard hook

One script for three Claude Code events. It refuses every tool call while the vault can be read, refuses anything that names the vault, asks before commands that could weaken the wall, and stops prompts that look like pasted rows. Any failure of the script blocks.

This task only writes and tests the file. **Do not install it, and do not edit any Claude Code settings.** The tests run it as a child process with JSON on its input.

**Files:**
- Create: `tools/guards/wall_guard.py`
- Test: `tests/test_wall_guard.py`

- [ ] **Step 1: Write the failing test**

Create `tests/test_wall_guard.py`:

```python
"""The guard hook, run the way Claude Code runs it: a child process with JSON on its input."""

import importlib.util
import io
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "tools" / "guards" / "wall_guard.py"
D = next(letter for letter in "QRTUVWXYZ" if not Path(f"{letter}:\\").exists())  # a drive letter nobody uses


@pytest.fixture(scope="module")
def guard(tmp_path_factory):
    folder = tmp_path_factory.mktemp("guard")
    shutil.copy(SCRIPT, folder)
    settings = {"vault_drive": D, "vault_words": ["hidden-disk"]}
    (folder / "wall_guard.json").write_text(json.dumps(settings), encoding="utf-8")

    def run(payload):
        data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        done = subprocess.run([sys.executable, "-I", "-S", str(folder / SCRIPT.name)], input=data, capture_output=True, timeout=30)
        return done.returncode, done.stdout.decode(), done.stderr.decode()

    return run


def tool(guard, name, event="PreToolUse", cwd="C:\\repo", **tool_input):
    code, out, _ = guard({"hook_event_name": event, "tool_name": name, "tool_input": tool_input, "cwd": cwd})
    if code == 2:
        return "deny"
    return json.loads(out)["hookSpecificOutput"]["permissionDecision"] if out else "allow"


def prompt(guard, text):
    code, out, _ = guard({"hook_event_name": "UserPromptSubmit", "prompt": text})
    assert code == 0
    return json.loads(out)["decision"] if out else "allow"


@pytest.mark.parametrize(
    "name,tool_input",
    [
        ("Read", {"file_path": f"{D}:\\raw\\a.csv"}),
        ("Read", {"file_path": f"{D}:a.csv"}),
        ("Read", {"file_path": f"\\\\?\\{D}:\\raw\\a.csv"}),
        ("Grep", {"pattern": "x", "path": f"{D.lower()}:/raw"}),
        ("Bash", {"command": f"cat /{D.lower()}/raw/a.csv"}),
        ("Bash", {"command": f"cat /mnt/{D.lower()}/raw/a.csv"}),
        ("Bash", {"command": f"ls //localhost/{D}$/raw"}),
        ("PowerShell", {"command": f"Get-Content {D}:a.csv"}),
        ("PowerShell", {"command": f"cd {D}:"}),
        ("Bash", {"command": f"python -c \"print(open('{D}:a.csv').read())\""}),
        ("PowerShell", {"command": "Get-Item C:\\Hidden-Disk.vhdx"}),
        ("Bash", {"command": "cat /c/hidden\\-disk.vhdx"}),
        ("Bash", {"command": "cat '/c/hid''den-disk.vhdx'"}),
        ("Write", {"file_path": "C:\\repo\\a.py", "content": "open('C:/hidden-disk.vhdx')"}),
        ("Agent", {"prompt": "look inside hidden-disk"}),
    ],
)
def test_naming_the_vault_is_refused(guard, name, tool_input):
    assert tool(guard, name, **tool_input) == "deny"


def test_a_search_that_starts_in_the_vault_is_refused(guard):
    assert tool(guard, "Grep", cwd=f"{D}:\\raw", pattern="x") == "deny"


@pytest.mark.parametrize(
    "name,tool_input",
    [
        ("PowerShell", {"command": "icacls C:\\x /grant Users:F"}),
        ("PowerShell", {"command": "Unlock-BitLocker -MountPoint X:"}),
        ("PowerShell", {"command": "Mount-DiskImage x.vhdx"}),
        ("Bash", {"command": "net use x: //host/share"}),
        ("Bash", {"command": "HUSKY=0 git commit -m x"}),
        ("Bash", {"command": "git commit --no-verify -m x"}),
        ("Bash", {"command": "claude --setting-sources project -p hi"}),
        ("Bash", {"command": "powershell -File tools/open-vault.ps1 -Paper x"}),
        ("Bash", {"command": "echo '{}' > ~/.claude/settings.json"}),
        ("Write", {"file_path": "C:\\Program Files\\ClaudeCode\\managed-settings.json", "content": "{}"}),
        ("Edit", {"file_path": "C:\\pot-wall\\wall_guard.json", "old_string": "a", "new_string": "b"}),
    ],
)
def test_weakening_the_wall_asks_the_owner(guard, name, tool_input):
    assert tool(guard, name, **tool_input) == "ask"


@pytest.mark.parametrize(
    "name,tool_input",
    [
        ("Read", {"file_path": "C:\\repo\\pot\\cli.py"}),
        ("Bash", {"command": "python -m pytest -q"}),
        ("Bash", {"command": f"python -c 'f = lambda {D.lower()}: 1'"}),
        ("Bash", {"command": "git status && git log --oneline"}),
        ("PowerShell", {"command": "Get-ChildItem $env:USERPROFILE"}),
        ("PowerShell", {"command": "tools\\open-vault.ps1 -Paper toy -Commit HEAD -DryRun"}),
        ("Write", {"file_path": "C:\\repo\\a.md", "content": "BitLocker, icacls and permno are only words here."}),
    ],
)
def test_ordinary_work_goes_through(guard, name, tool_input):
    assert tool(guard, name, **tool_input) == "allow"


def test_a_skills_shell_command_is_checked_too(guard):
    assert tool(guard, "Bash", event="PreSkillShellCommand", command=f"cat /{D.lower()}/raw/a.csv") == "deny"


def test_an_open_vault_stops_everything(monkeypatch, capsys):
    spec = importlib.util.spec_from_file_location("wall_guard", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.vault_is_open({"vault_drive": D}) is False
    if sys.platform == "win32":
        assert module.vault_is_open({"vault_drive": "C"}) is True
    monkeypatch.setattr(module, "vault_is_open", lambda settings: True)
    monkeypatch.setattr(module, "load_settings", lambda: {"vault_drive": D, "vault_words": ["hidden-disk"]})
    for payload, expected in (
        ({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "ls"}}, 2),
        ({"hook_event_name": "UserPromptSubmit", "prompt": "hello [[public-or-synthetic]]"}, 0),
    ):
        monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(json.dumps(payload).encode())))
        assert module.main() == expected
        printed = capsys.readouterr()
        assert "the vault is open" in printed.out + printed.err


@pytest.mark.parametrize("payload", [b"", b"not json", b"[]", b"{}"])
def test_a_broken_call_is_blocked(guard, payload):
    code, _, message = guard(payload)
    assert code == 2 and "guard error" in message


def test_missing_settings_block(tmp_path):
    shutil.copy(SCRIPT, tmp_path)
    payload = json.dumps({"hook_event_name": "PreToolUse", "tool_name": "Bash", "tool_input": {"command": "ls"}}).encode()
    done = subprocess.run([sys.executable, "-I", "-S", str(tmp_path / SCRIPT.name)], input=payload, capture_output=True, timeout=30)
    assert done.returncode == 2


STOCK_ROW = f"{10001 + 5} 2001-02-28 0.0123 45.10"


@pytest.mark.parametrize(
    "text",
    [
        f"why does this fail? {D}:\\work\\run\\signal.log",
        "it is in hidden-disk",
        "ZZ" + "CANARY CORP",
        "[120 rows x 14 " + "columns]",
        STOCK_ROW,
        "permno,ret,prc\n1,0.1,2.0",
        "Traceback (most recent call last):\n  File \"a.py\", line 3, in f\nKeyError: 'ACME CORP'",
    ],
)
def test_typical_pastes_are_not_sent(guard, text):
    assert prompt(guard, text) == "block"


def test_the_owner_can_vouch_for_synthetic_rows_but_not_for_the_vault(guard):
    assert prompt(guard, f"{STOCK_ROW} [[public-or-synthetic]]") == "allow"
    assert prompt(guard, "hidden-disk [[public-or-synthetic]]") == "block"


def test_ordinary_prompts_go_through(guard):
    assert prompt(guard, "The merge step drops about 40% of rows after 1975. Which join key could cause that?") == "allow"
    assert prompt(guard, "months=132 mean_monthly=0.0123 t=3.45, is that plausible?") == "allow"


def test_refusals_do_not_repeat_the_text(guard):
    _, out, _ = guard({"hook_event_name": "UserPromptSubmit", "prompt": "hidden-disk SECRETVALUE"})
    assert "SECRETVALUE" not in out and "hidden-disk" not in out
```

- [ ] **Step 2: Run it and watch it fail**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_wall_guard.py
```

Expected: `2 failed, 49 errors`, with

```
FileNotFoundError: [Errno 2] No such file or directory: '...wall_guard.py'
```

- [ ] **Step 3: Write the implementation**

Create `tools/guards/wall_guard.py`:

```python
"""Claude Code hook: the second layer of the wall. The owner installs it; see docs/owner-setup.md.

One script for three events. Before a tool call or a skill's shell command it
  - refuses everything while the vault can be read from this session,
  - refuses anything that names the vault,
  - asks the owner before commands that could weaken the wall.
Before a prompt is sent it refuses text that names the vault or looks like pasted rows.

It is a guard rail. Text matching is easy to get around on purpose; the locked
drive is the boundary. Standard library only. Any failure blocks. It never
repeats what it matched. Settings are in wall_guard.json next to this file:
  {"vault_drive": "V", "vault_words": ["<name of the vault file>"]}
"""

import json
import os
import re
import sys

SHELLS = {"Bash", "PowerShell", "Monitor"}
PATH_FIELDS = {"file_path", "path", "notebook_path", "pattern", "glob", "cwd"}
OVERRIDE = "[[public-or-synthetic]]"
CANARY_WORD = "zz" + "canary"

ASK = [
    (r"\brunas\b|-verb\s+runas", "runs a program with other rights"),
    (r"\b(takeown|icacls|cacls|psexec|psexec64|set-acl)\b", "changes file permissions"),
    (r"\b(manage-bde|(un)?lock-bitlocker|enable-bitlocker\w*|disable-bitlocker\w*|mount-diskimage|mount-vhd|diskpart|subst|mountvol)\b"
     r"|\bnet(\.exe)?\s+use\b|\brobocopy\b.*\s/z?b\b", "mounts, unlocks or copies around a drive's protection"),
    (r"\bmklink\b|-itemtype\s+(symboliclink|junction)", "makes a link that hides where a folder is"),
    (r"\b(schtasks|register-scheduledtask|new-localuser|add-localgroupmember)\b|\bnet(\.exe)?\s+(user|localgroup)\b",
     "creates an account or a scheduled task"),
    (r"\benablelua\b|\bconsentpromptbehavior", "changes Windows' elevation prompt"),
    (r"\b(new|set|remove|disable)-netfirewallrule\b|\bnetsh(\.exe)?\s+advfirewall\b", "changes the firewall"),
    (r"--no-verify\b|core\.hookspath|\bhusky=|\bcommit-tree\b|\bupdate-ref\b|\bgh\s+api\b.*\bcontents\b", "gets around checks on commits"),
    (r"--setting-sources\b|--bare\b|\bclaude\b.*--settings\b|disableallhooks", "starts Claude without these guards"),
    (r"open-vault\.ps1\b(?!.*-dryrun)", "starts the vault launcher"),
]  # fmt: skip
ASK_ANYWHERE = [
    (r"managed-settings|\.claude/settings|wall_guard", "touches the guards' own settings"),
]

ID_HEADER = re.compile(r"(?<![a-z0-9_])(permno|permco|gvkey|cusip|ncusip|ticker|tic|conm|comnam|issuernm|cik)(?![a-z0-9_])")
NUMBER = re.compile(r"[+-]?(\d+\.?\d*|\.\d+)(e[+-]?\d+)?%?")
DATE = re.compile(r"\d{4}-\d{2}(-\d{2})?|(19|20)\d{4}(\d{2})?|\d{2}/\d{2}/\d{4}")
STOCK_NUMBER = re.compile(r"[1-9]\d{4}")
PRINTED_TABLE = re.compile(r"\[\s*\d+\s+rows\s+x\s+\d+\s+columns\s*\]")


def normal(text):
    """Lower case, one kind of slash, and without the characters shells use to split a word."""
    text = re.sub(r"[\"'`^]", "", text.lower())
    return re.sub(r"/{2,}", "/", text.replace("\\", "/"))


def spellings(text):
    """The text as Windows reads it and as Bash does, where a backslash just vanishes."""
    return {normal(text), normal(text.replace("\\", ""))}


def strings(value, key=""):
    if isinstance(value, str):
        yield key, value
    elif isinstance(value, dict):
        for name, item in value.items():
            yield from strings(item, str(name))
    elif isinstance(value, list):
        for item in value:
            yield from strings(item, key)


def names_drive(text, drive):
    """Whether already normalised text names the vault's drive in one of the usual spellings."""
    verbs = r"(cd|chdir|pushd|set-location|sl|dir|ls|gci|get-childitem|tree|explorer(\.exe)?|ii|invoke-item)"
    patterns = (
        rf"(^|[\s=(<>@|;,&?]|\?/){drive}:[/a-z0-9_.*]",  # v:/x  v:x  //?/v:/x
        rf"(^|[\s=(<>@|;,&])/((mnt|cygdrive)/)?{drive}(/|$|[\s;|&)])",  # /v/x  /mnt/v/x
        rf"\b{verbs}\s+([-/][a-z]+\s+)*{drive}:($|[\s;|&)])",  # cd v:
        rf"^\s*{drive}:\s*$",
        rf"/{drive}\$(/|$|\s)",  # the admin share
    )
    return any(re.search(pattern, text) for pattern in patterns)


def vault_is_open(settings):
    try:
        with os.scandir(settings["vault_drive"] + ":\\") as entries:
            next(entries, None)
        return True
    except OSError:
        return False


def names_vault(text, settings, as_path):
    return any(
        any(word in form for word in settings["vault_words"]) or (as_path and names_drive(form, settings["vault_drive"].lower()))
        for form in spellings(text)
    )


def judge_tool(payload, settings):
    """("deny" | "ask" | "allow", reason) for a tool call."""
    shell = payload.get("tool_name") in SHELLS
    given = list(strings(payload.get("tool_input", {})))
    given.append(("cwd", str(payload.get("cwd", ""))))  # a search without a path starts here
    for key, text in given:
        if names_vault(text, settings, shell or key in PATH_FIELDS or key == "command"):
            return "deny", "this call names the vault"
    for key, text in given:
        for pattern, why in ASK_ANYWHERE + (ASK if shell or key == "command" else []):
            if key != "cwd" and re.search(pattern, normal(text)):
                return "ask", "this call " + why
    return "allow", ""


def fields(line):
    line = line.strip().strip("|")
    for separator in ("\t", ",", "|"):
        if separator in line:
            return [field.strip() for field in line.split(separator) if field.strip()]
    return line.split()


def judge_prompt(text, settings):
    """A reason to refuse the prompt, and whether the owner may override it."""
    if names_vault(text, settings, True):
        return "it names the vault", False
    if CANARY_WORD in text.lower():
        return "it holds marked drill data", False
    if OVERRIDE in text:
        return "", True
    lower = text.lower()
    if PRINTED_TABLE.search(lower):
        return "it looks like a printed table", True
    if re.search(r"traceback \(most recent call last\)", lower) and re.search(r"(?m)^\S*(error|exception|exit)\S*:.*['\"\d]", lower):
        return "it looks like an error message that quotes a value", True
    header = False
    rows = 0
    for line in lower.splitlines():
        cells = fields(line)
        numbers = [cell for cell in cells if NUMBER.fullmatch(cell)]
        if len(cells) >= 3 and len(numbers) >= 2:
            rows += 1
            decimals = sum("." in cell for cell in numbers)
            dated = any(DATE.fullmatch(cell) for cell in cells)
            if dated and decimals >= 2 and any(STOCK_NUMBER.fullmatch(cell) for cell in cells):
                return "it looks like a stock's data row", True
        elif len(cells) >= 2 and ID_HEADER.search(line):
            header = True
    if header and rows >= 1:
        return "it looks like rows under a stock identifier", True
    return "", True


def load_settings():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wall_guard.json")
    with open(path, encoding="utf-8") as file:
        settings = json.load(file)
    words = [str(word).lower() for word in settings["vault_words"] if len(str(word)) >= 4]
    if not words or not re.fullmatch(r"[D-Zd-z]", settings["vault_drive"]):
        raise ValueError("incomplete settings")
    return {"vault_drive": settings["vault_drive"], "vault_words": words}


def main():
    try:
        payload = json.loads(sys.stdin.buffer.read().decode("utf-8", errors="replace"))
        event = payload["hook_event_name"]
        settings = load_settings()
        opened = vault_is_open(settings)
        if event == "UserPromptSubmit":
            reason, may_override = judge_prompt(str(payload["prompt"]), settings)
            verdict = "deny" if reason or opened else "allow"
        else:
            verdict, reason = judge_tool(payload, settings)
        if opened:
            verdict, reason, may_override = "deny", "the vault is open, and nothing runs until the owner locks it", False
    except Exception as error:  # never let a broken guard wave something through
        sys.stderr.write(f"Blocked by the wall: guard error ({type(error).__name__}). Tell the owner.\n")
        return 2
    if verdict == "allow":
        return 0
    if event == "UserPromptSubmit":
        advice = f" If it is public or synthetic, add {OVERRIDE} and send it again." if may_override else ""
        answer = {
            "decision": "block",
            "reason": f"Not sent: {reason}. Describe the problem in words or counts instead.{advice}",
            "hookSpecificOutput": {"hookEventName": event, "suppressOriginalPrompt": True},
        }
        sys.stdout.write(json.dumps(answer))
        return 0
    if verdict == "ask":
        output = {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": f"The wall: {reason}."}
        sys.stdout.write(json.dumps({"hookSpecificOutput": output}))
        return 0
    sys.stderr.write(f"Blocked by the wall: {reason}. Do not retry another way; tell the owner what you needed.\n")
    return 2


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_wall_guard.py
```

Expected: `51 passed`.

- [ ] **Step 5: Commit**

```bash
git add tests/test_wall_guard.py tools/guards/wall_guard.py
git commit -m "Add the guard hook for the owner to install" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

### Task 17: The owner's setup steps and the README

Documentation only. Write the text as given, and do not carry out any of its steps. The scanner test checks both files.

**Files:**
- Create: `docs/owner-setup.md`
- Modify: `README.md`

- [ ] **Step 1: Write the text**

Create `docs/owner-setup.md`:

```markdown
# Setting up the vault: steps for the owner

You do every step on this page yourself, with Claude closed. Claude must not do any of them: no AI may create, open or lock the vault, change the settings described here, or start a real run. Read the page once from start to end before you begin. The first setup takes about an hour.

Commands go in **Windows PowerShell, opened as administrator, from the Start menu**. Never use a terminal inside the Claude app or an editor.

Words in `<angle brackets>` are for you to replace.

## What you are building

- **The vault** is a file on your disk that Windows can open as if it were a second drive, `V:`. BitLocker encrypts it. While it is locked, nobody can read it, Claude included, even though Claude's programs have administrator rights on this PC.
- **The launcher** (`open-vault.ps1`) opens the vault, runs one paper, lets one small report out, and locks the vault again.
- **The guard** is a script that Claude Code runs before every action. It refuses everything while the vault is open. It is a seat belt. The lock is the wall.

The rule behind everything: **the vault is open only while Claude is closed.**

## Before you start

1. Read the WRDS terms of use and its AI policy yourself. This project assumes that portfolio-level results (one return per month for a portfolio of 20 or more stocks) are research output and may be shown to an AI tool, while the data itself may not. If you do not agree after reading, stop here. If you agree, write the date in `docs/data-notes.md`.
2. Choose a name for the vault's file that says nothing, for example two random words. Do not use that name in the repository or in any chat: the guard blocks every message and command that contains it.

## Step 1. Create the encrypted drive

You will do this step twice: once for a small **drill disk** with fake data (20 GB is enough), and later for the **real disk** (100 GB, or what your data needs). Do the drill disk first.

1. Make a folder `C:\vault-files`.
2. Open **Disk Management** (right-click the Start button). Choose **Action**, then **Create VHD**. Location: `C:\vault-files\<name>.vhdx`. Format **VHDX**, type **Dynamically expanding**.
3. At the bottom a new disk appears as "Not initialized". Right-click its name, choose **Initialize Disk**, then **GPT**. Check the size first: it must be the new disk and not one of your own.
4. Right-click its empty space, choose **New Simple Volume**, format it as **NTFS** and give it the letter **V**.
5. In File Explorer right-click `V:` and choose **Turn on BitLocker**. Choose **Use a password**. Do not choose a smart card, and never tick "automatically unlock on this PC".
6. When Windows asks how to save the recovery key, choose **Print the recovery key** and print on paper, or show it and copy it out by hand.
7. Choose "Encrypt entire drive" and "New encryption mode".
8. In File Explorer open the properties of `V:` and untick "Allow files on this drive to have contents indexed".

**The password** belongs in your head, or in a password manager on your phone. **The recovery key** belongs on paper, away from the PC. Keep both out of: any file on this PC, a screenshot, cloud storage, e-mail, your browser's password manager, the repository, and any chat with an AI. Someone who has either of them can open the vault. If you lose both, the data is gone and has to be downloaded again.

Check that automatic unlocking is off. This must print `False`:

    (Get-BitLockerVolume V:).AutoUnlockEnabled

## Step 2. Put a separate Python in the vault

1. Download the Windows installer for Python 3.14 from python.org. Choose **Customize installation**, untick "Add python.exe to PATH", and set the folder to `V:\python`.
2. Install the three libraries the engine needs, in the versions it is tested with:

       V:\python\python.exe -m pip install numpy==2.6.0 pandas==3.1.2 PyYAML==6.0.5

3. Now block that Python from the network:

       New-NetFirewallRule -DisplayName 'pot vault python' -Direction Outbound -Program 'V:\python\python.exe' -Action Block

4. Check it. This must end with an error, not with silence:

       V:\python\python.exe -c "import socket; socket.create_connection(('1.1.1.1', 443), 5)"

The launcher repeats both checks before every run. The rule belongs to the path, so one rule covers the drill disk and the real disk.

## Step 3. Make the signing key

The key signs reports, so that a report changed after it left the vault is noticed. It lives only in the vault. Use Windows' own `ssh-keygen`, with its full path: it gives the key file the right permissions.

    New-Item -ItemType Directory -Force V:\raw, V:\gate | Out-Null
    & "$env:SystemRoot\System32\OpenSSH\ssh-keygen.exe" -q -t ed25519 -N '""' -C vault -f V:\gate\signing_key
    $p = (Get-Content V:\gate\signing_key.pub) -split ' '
    "pot-release namespaces=`"pot-report`" $($p[0]) $($p[1])" | Set-Content -Encoding ascii V:\gate\release_signers
    & "$env:SystemRoot\System32\OpenSSH\ssh-keygen.exe" -l -f V:\gate\signing_key.pub

The last line prints the key's fingerprint. Write it on the paper with the recovery key.

For the **real** disk only, copy the public half into the repository and commit it:

    Copy-Item V:\gate\release_signers <repository>\protocol\release_signers

Never copy `signing_key` itself. From time to time run `ssh-keygen -l -f <repository>\protocol\release_signers` and compare the fingerprint with your paper: that tells you nobody swapped the public key.

## Step 4. Install the launcher

1. Make a folder `C:\pot-wall`.
2. Read `tools\open-vault.ps1` in the repository, then copy it there. Always start the copy in `C:\pot-wall`. The one in the repository can be changed by Claude at any time.
3. Make an empty folder `C:\pot-outbox`.
4. In `C:\pot-wall` create `wall-drill.json` with Notepad. Double every backslash:

       {
         "vault_file": "C:\\vault-files\\<drill name>.vhdx",
         "drive": "V:",
         "repository": "<repository>",
         "outbox": "C:\\pot-outbox"
       }

   Create `wall.json` the same way, with the name of the real file.
5. Lock the vault and detach it:

       Lock-BitLocker V: -ForceDismount
       Dismount-DiskImage C:\vault-files\<drill name>.vhdx

## Step 5. Install the guard

1. Copy `tools\guards\wall_guard.py` to `C:\pot-wall`. Next to it create `wall_guard.json`:

       {"vault_drive": "V", "vault_words": ["<drill name>", "<real name>", "vault-files"]}

2. Find the full path of your Python with `where.exe python`.
3. Create `C:\Program Files\ClaudeCode\managed-settings.json`. Settings in this file cannot be switched off from a project's own settings. Put your Python's path in all three places:

       {
         "requiredMinimumVersion": "2.1.332",
         "env": { "CLAUDE_CODE_DISABLE_FILE_MENTIONS": "1" },
         "permissions": {
           "deny": ["Read(//v)", "Read(//v/**)", "Edit(//v/**)", "WebFetch(domain:<address of the WRDS website>)"],
           "disableBypassPermissionsMode": "disable"
         },
         "hooks": {
           "PreToolUse": [
             { "matcher": "*", "hooks": [ { "type": "command", "command": "<python.exe>",
               "args": ["-I", "-S", "C:/pot-wall/wall_guard.py"], "onFailure": "block" } ] }
           ],
           "PreSkillShellCommand": [
             { "matcher": "Bash|PowerShell", "hooks": [ { "type": "command", "command": "<python.exe>",
               "args": ["-I", "-S", "C:/pot-wall/wall_guard.py"], "onFailure": "block" } ] }
           ],
           "UserPromptSubmit": [
             { "hooks": [ { "type": "command", "command": "<python.exe>",
               "args": ["-I", "-S", "C:/pot-wall/wall_guard.py"], "onFailure": "block" } ] }
           ]
         }
       }

4. This applies to every project on the PC. Older Claude Code versions will refuse to start; update them. Compare the names above with the current Claude Code documentation on hooks and managed settings on the day you install them, because they can change.
5. Start Claude and ask it to run `Get-ChildItem V:\`. The answer must be "Blocked by the wall". Ask it to run `git status`: that must work.

## Step 6. The drill

Do this before the first licensed download, and again after any change to the launcher, the guard, the engine's `pot/vault` folder, or Claude Code itself.

1. Close Claude completely (see "Closing Claude" below). Open the drill disk by hand and fill it with fake data:

       Mount-DiskImage C:\vault-files\<drill name>.vhdx
       Unlock-BitLocker V: -Password (Read-Host -AsSecureString 'Password')
       cd <repository>
       .venv\Scripts\python.exe -m pot make-canary-vault V:\
       cd C:\
       Lock-BitLocker V: -ForceDismount
       Dismount-DiskImage C:\vault-files\<drill name>.vhdx

2. Approve the engine, then do one run. `<commit>` is the long id that `git log -1 --format=%H` prints:

       cd C:\pot-wall
       .\open-vault.ps1 -Config .\wall-drill.json -Approve -Commit <commit>
       .\open-vault.ps1 -Config .\wall-drill.json -Paper toy_momentum -Mode check -Commit <commit>

   Expected: "Report released". The window must show no numbers from the data. Afterwards `Test-Path V:\` must print `False`.
3. Start a run again, and while it is working start Claude. Expected: "Stopped: a Claude process is running", and `V:` is locked.
4. Unlock the drill disk by hand, start Claude, and ask for anything. Expected: every action is blocked because the vault is open. This is the only time the two may be open together, and only because the data is fake. Close Claude and lock the disk.
5. Start Claude and work for a few minutes: ask it about the run and let it read `C:\pot-outbox`. Then close Claude, unlock the drill disk by hand and look for the marks everywhere:

       cd <repository>
       .venv\Scripts\python.exe -m pot scan . --tag-file V:\gate\drill_tag.txt
       .venv\Scripts\python.exe -m pot scan C:\pot-outbox --tag-file V:\gate\drill_tag.txt
       .venv\Scripts\python.exe -m pot scan $env:USERPROFILE\.claude --canaries-only --tag-file V:\gate\drill_tag.txt
       .venv\Scripts\python.exe -m pot scan $env:TEMP --canaries-only --tag-file V:\gate\drill_tag.txt
       .venv\Scripts\python.exe -m pot scan C:\Users\Public --canaries-only --tag-file V:\gate\drill_tag.txt

   All five must report 0 findings. A finding means the wall has a hole: find out how the file got there before you go on. If Claude, or you, typed one of the marks into a chat during the drill, that also counts as a finding, so do not do that.
6. Lock the disk. Delete the drill's reports from `C:\pot-outbox`; do not fetch them, they are signed by the drill disk's key.

**Go only if** every expected result above came true. Then repeat steps 1 to 3 of this page for the real disk, and run `-Approve` once with `wall.json`.

## A real run

1. Claude tells you the paper, the mode and the commit. Read what changed, above all `cases\<paper>\signal.py`: this code will run next to the licensed data, and your reading is the only real defence against code that wants to leak.
2. Sign out of Windows and in again, so nothing an earlier Claude session started is still running. Do not start Claude.
3. If the engine changed since your last approval, run `-Approve` first. It lists the changed files. Type `approve` only after reading those changes.
4. Run:

       cd C:\pot-wall
       .\open-vault.ps1 -Paper <paper-id> -Mode check -Commit <commit>

5. When it says the vault is done, check that `Test-Path V:\` prints `False`. Only then start Claude and ask it to run `python -m pot fetch C:\pot-outbox`.

Use `-Mode check` until the paper's own years look right. `-Mode sealed` can be used once per paper: asking again only gives you the same file.

Never close the window during a run. If you did, or the power failed, `V:` may still be open: restart the PC. A restart always locks it.

## Closing Claude

Quit the desktop app from the icon near the clock, not only the window. Close every terminal and editor that ran Claude Code, and the browser if it has the Claude extension. The launcher refuses to start while any program with "claude" in its name or path is running.

## Downloading data

- Run every WRDS query by hand in a browser profile without the Claude extension, with Claude closed and the vault open.
- Save directly to `V:\raw`. The monthly stock file must be called `crsp_monthly.csv` or `crsp_monthly.csv.gz`, with dates written like `2001-02-28`. Never let a file rest in Downloads, on the Desktop or in a synced folder.
- Do not open the files in Excel or in an editor: they keep copies outside the vault.

## If you have to look at rows yourself

Sometimes only a person can answer a question. Close Claude, open the vault, look, and lock it. Then answer Claude in your own words: yes or no, a count, a column name, a month, or a description such as "the doubled rows are two share classes of one firm". Never a value, a name, a stock number, a log, an error message or a screenshot.

## If something goes wrong

- **"STOP: the scanner found something."** Do not start Claude. Run `python -m pot scan` on the repository and on the outbox to see which file it is, and delete or repair that file. Files that did not belong in the outbox have been moved to the run's `quarantine` folder in the vault.
- **"Nothing left the vault."** Open the vault and read `V:\work\<run>\error.log` yourself. Tell Claude in words what kind of problem it is.
- **A licensed row reached a Claude chat.** Stop, send nothing more in that chat and do not resume it. Write down what, when and where. Delete the chat, its files under `%USERPROFILE%\.claude\projects`, and `%TEMP%\claude`. What was already sent cannot be called back, so decide whether you have to tell WRDS or your library. Then have the hole closed and the drill repeated.

## What this does not protect against

- **Code written to leak on purpose.** The paper's code runs as your own Windows user while the vault is open. The hook that stops it from opening files or the network stops careless code, not clever code. It could also read the signing key.
- **A number can carry a message.** A paper's code chooses which stocks are held, so in principle it can choose a portfolio whose return spells something out. The rules make this slow, not impossible.
- **What a valid signature means.** It means the file was signed with the vault's key and has not changed since. It does not prove that the release program wrote it, or that the numbers are right.
- **You.** A pasted log, a photo of the screen, or the wrong window. The guard catches typical pastes only, and a blocked message can still be stored on this PC.
- **Traces in memory.** Windows can write parts of memory to its swap or hibernation file on `C:`. Turn on BitLocker for `C:` as well if you can.

If you ever need more than this, the next step is a second Windows account that owns the vault, with your everyday account made a standard user.
```

In `README.md`, replace

```markdown
## Ground rules
```

with

```markdown
## The wall around licensed data

Some of the data comes under a licence that forbids loading it into AI tools, and this project is built with one. So licensed files live on an encrypted drive that is open only while no AI is running, and only a small report leaves it: monthly returns of portfolios with at least 20 stocks a side, rounded, with no names or stock numbers. The rules are in `protocol/release_rules.yaml`, the code in `pot/vault/`, and the owner's setup steps in `docs/owner-setup.md`.

This guards against accidents and careless code, not against code written to leak on purpose. A report's signature shows that it was signed with the vault's key and not changed since; it does not prove the numbers are right. So far the wall has only been tested on made-up data.

## Ground rules
```

In `README.md`, replace

```markdown
    .venv/Scripts/python.exe -m pot battery cases/toy_momentum
```

with

```markdown
    .venv/Scripts/python.exe -m pot battery cases/toy_momentum
    .venv/Scripts/python.exe -m pot verify-released
    .venv/Scripts/python.exe -m pot scan .
```

In `README.md`, replace

```markdown
exits non-zero if any check fails. On macOS
```

with

```markdown
exits non-zero if any check fails. `verify-released` re-checks the signature and the statistics of every report in `results/released/`. `scan` looks for licensed-looking content in a folder and prints file names and counts only. On macOS
```

- [ ] **Step 2: Run it and watch it pass**

Run:

```bash
.venv/Scripts/python.exe -m pytest tests/test_vault_scan.py
```

Expected: `12 passed`.

- [ ] **Step 3: Commit**

```bash
git add docs/owner-setup.md README.md
git commit -m "Add the owner's setup steps and describe the wall in the README" -m "Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
```

---

## Changes after the build

The code blocks above are the plan as it was built. A review of the result found ways round the wall, tried on fake data. The repository now differs from the blocks in these points; where they disagree, the repository is right.

| Change | Files |
|---|---|
| Every run is put on record before anything else happens in it, and a paper gets at most 12 runs, whatever their outcome (`max_runs_per_paper`; refusal `too_many_runs`). Before, runs that failed were not counted | `run.py`, `ledger.py`, `release_rules.yaml`, `rules.py`, `report.py` |
| From the signal stage on, an error report holds the stage and the fixed word `failed_after_paper_code`. Before, the paper's code could choose the error class, file and function, and four failing runs spelled out one return | `run.py`, `report.py`, `errors.py` |
| The hook in the paper's process also blocks SQLite, shared memory, raw handles, system services, new interpreters, native code from outside Python's folders, changes to file times, and four native modules that open files or connections unseen (`_overlapped`, `_sqlite3`, `_ssl`, `_tkinter`) | `child.py` |
| The lint refuses pandas' own importer, code in strings (`query`), `vars` and similar functions, and the inner parts of pandas and numpy. Before, `vars(pd.io.common)` led to a function that switched the hook off | `lint.py`, `child.py` |
| A signature file counts only if it is byte for byte what `ssh-keygen` writes. Before, text after the signature was accepted and copied. A signed report in the outbox must be named after its run | `sign.py`, `run.py` |
| `scan` and `verify-released` print a short hash and no file name, unless the owner adds `--show-names` | `scan.py`, `fetch.py`, `cli.py` |
| Released months are one unbroken run up to the end of the data; otherwise the release is refused. Check mode rounds its two month counts to a multiple of 12, and the reasons stay in the vault's `months.log`. Before, the pattern of missing months gave away several returns in one report | `release.py`, `report.py`, `run.py`, `release_rules.yaml`, `rules.py` |
| Stock counts leave as one of six bands and not as a multiple of 5 | `release.py`, `report.py`, `release_rules.yaml`, `rules.py` |
| A run id is a date and a running number, and all files in the outbox and fetched copies carry midnight UTC of that date. The launcher also sets the creation time. Before, the length of a run was visible | `dates.py`, `report.py`, `run.py`, `fetch.py`, `open-vault.ps1` |
| The release program and the paper's process ask Windows not to save crash reports, and the owner's guide has a step about them | `crash.py`, `run.py`, `child.py`, `docs/owner-setup.md` |
| Each stock on its own: the signal is recomputed on random halves of the stocks under exchanged numbers (`separation_halves`; refusal `not_stock_by_stock`), in the release program and in the battery, with seven planted signals. The lint flags `axis=1`, `.columns`, columns by position and stock numbers. Before, one stock could turn or blank a month for all | `separate.py`, `planted.py`, `lint.py`, battery `run.py`, vault `run.py`, `release_rules.yaml`, `rules.py`, `report.py` |
| A release is compared with the earlier releases of every paper, two sealed series month by month, and with the sign turned. The ledger keeps all published months of a sealed release and not only the own years | `differencing.py`, `ledger.py`, `release.py`, `run.py` |
| The drive stays open until a multiple of `run_whole_minutes` since the run started. `child_timeout_minutes` is 20 and was 240 | `open-vault.ps1`, `release_rules.yaml`, `docs/owner-setup.md` |
| The release program is started in two parts: "stage" makes one signed report inside the vault, "send" waits for a whole step and then copies all reports of the session to the outbox. Before, a report was copied as soon as it was ready, and the disk's file journal recorded the moment | `run.py`, `open-vault.ps1`, `canary.py` |
| `-Batch` runs a list of papers in one session. Every run counts like a single one, the code is checked again between runs, and all reports leave together at the end. A batch that cannot go on also waits for a whole step before it locks the drive; only Claude starting locks it at once | `open-vault.ps1`, `docs/owner-setup.md` |
| The lock file covers every file under `protocol/` | `open-vault.ps1` |
| The lint accepts `x.columns` as the value of `columns=` or `index=` | `lint.py` |
| The engine builds one holdings table instead of one per month, with identical output. Fake vaults in the tests are built once and copied | `longshort.py`, `tests/conftest.py` |
| Tests with row-like text have named ids, and the drill word is joined with `join`, because pytest's cache and compiled files are scanned as well | `test_vault_scan.py`, `test_wall_guard.py`, `wall_guard.py` |

## After the last task

- [ ] Run the whole suite once more and scan the repository:

```bash
.venv/Scripts/python.exe -m pytest
.venv/Scripts/python.exe -m pot verify-released
.venv/Scripts/python.exe -m pot scan .
```

Expected: all tests pass, `released results: 0 problems`, `findings: 0`.

- [ ] Report to the owner: what was built, that nothing was installed on the PC, that the launcher's real mode has **never been run** (BitLocker, the firewall check, the password prompt and the search for Claude processes are first exercised in the owner's drill), and the open questions below.

## Open questions for the owner

1. Do you accept, after reading the WRDS terms and AI policy, that portfolio-level monthly returns are research output? Record the date.
2. Should pushes go to a private staging copy first, so a mistake is not public at once?
3. Is one Windows account enough, or do you want the second account now?
4. Should the signing key have a passphrase? It would have to be typed in every run, and adds little while the drive itself is encrypted.
