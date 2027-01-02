# Writing a case

A case is one paper's trading strategy, written so that the engine can test it. The engine is the shared code in `pot/`. It loads the data, forms the portfolios and measures the returns. This guide says what goes into the files of a case and how to check them.

## The files

Each case is a folder, `cases/<paper id>/`:

| File | What it holds | Who writes it |
|---|---|---|
| `spec.yaml` | the rules of the strategy | the reader, from the paper |
| `paper.yaml` | which copy of the paper was read | the librarian |
| `targets.yaml` | the numbers the paper reports | the reader; the coder never sees it |
| `decisions.md` | every choice made, and the headings "Engine gaps" and "Data needed" | the reader |
| `signal.py` | the code | the coder, from `spec.yaml` alone |
| `test_signal.py` | tests that the code does what the rules say | the coder |
| `test_breaker.py` | tests that try to show it does not | the breaker, before seeing the code |
| `review.md` | what the breaker found, and what was done about it | the breaker |
| `readings/a/`, `readings/b/` | in the pilot, the two separate readings of the paper: `spec.yaml`, `targets.yaml` and `decisions.md` of each | the two readers |
| `agreement.yaml` | where the two readings agree and where they differ | the command `compare-readings` |
| `frozen.yaml` | a fingerprint of the finished files | the command `freeze-case` |

The reader writes down the rules, the coder turns them into code, and the breaker tries to find mistakes in it.

The formats of `targets.yaml` and `decisions.md` are in `docs/roles/reader.md`. The seven folders `cases/toy_*` are small made-up examples of everything below.

There are two kinds of case. A **stock case** ranks single stocks, buys some and sells others. A **market case** decides how much of a whole market, or of a few funds or factors, to hold on each date. A factor is the return of a ready-made portfolio.

## `spec.yaml` for a stock case

The file is YAML, a plain text format of names and values. A dot in the tables means "inside": `sample.start_year` is the line `start_year` under `sample`. Two brackets, as in `rules[].id`, mean "in each entry of the list".

| Field | Allowed values | If left out | Meaning |
|---|---|---|---|
| `paper_id` | text | refused | the name of the folder |
| `title` | text | refused | the title of the paper |
| `kind` | `stock` | refused | the kind of case |
| `sample` | the two lines below | refused | the years the paper studied |
| `sample.start_year` | a year | refused | the first of them |
| `sample.end_year` | a year, not before the first | refused | the last of them |
| `publication_year` | a year, not before the last of the sample | refused | the year the paper came out |
| `signal` | the two lines below | refused | the number each stock is ranked by |
| `signal.name` | text | refused | a short name for it |
| `signal.sign` | `1` or `-1` | refused | `1`: stocks with a high signal are bought. `-1`: stocks with a low signal are bought. Must be `1` when `portfolio.sort` is `thresholds` |
| `universe` | `ff_common`, or the lines below | refused | which stocks may be traded. `ff_common`: ordinary shares of US companies on the three big exchanges |
| `universe.base` | `ff_common` | refused, if `universe` has lines of its own | the same, as a starting point for the limits below |
| `universe.exchanges` | a list out of `N`, `A`, `Q` | all three | NYSE, AMEX and NASDAQ |
| `universe.exclude_financials` | `true` or `false` | `false` | leave out banks, insurers and the like (industry codes 6000 to 6999) |
| `universe.min_price` | a number above zero | no limit | lowest share price, in dollars, in the month the portfolio is formed |
| `accounts` | one or both parts below | no accounting data | the numbers from company accounts that the signal uses |
| `accounts.annual` | the two lines below | none | numbers from yearly accounts |
| `accounts.annual.timing` | `june` or `fixed_lag` | refused | when a yearly number may be used first. `june`: a fiscal year that ended in calendar year y-1 is used from June of year y through May of y+1. `fixed_lag`: from six months after the fiscal year end, until a newer year takes its place, and never more than 17 months after it |
| `accounts.annual.items` | a list of names | refused | the database names of the items, such as `at` for total assets. Lower-case letters and digits, beginning with a letter |
| `accounts.quarterly` | the line below | none | numbers from quarterly accounts. Each is used from the month it was announced in, or from three months after the quarter's end if the date is not known, and never more than eight months after that end |
| `accounts.quarterly.items` | a list of names | refused | the database names of the items, such as `ibq` for income, written in the same way |
| `portfolio` | the lines below | refused | how the portfolios are made |
| `portfolio.sort` | `quantiles` or `thresholds` | `quantiles` | `quantiles`: split the stocks into groups of equal number. `thresholds`: buy and sell by fixed limits |
| `portfolio.n_quantiles` | a whole number from 2 | refused with `quantiles`; not allowed with `thresholds` | how many groups. The two outermost are traded |
| `portfolio.breakpoints` | `all` or `nyse` | refused with `quantiles`; not allowed with `thresholds` | whose values set the borders between the groups: all stocks of the universe, or only those on the NYSE. `nyse` needs `N` among the exchanges |
| `portfolio.long` | one of the two lines below | refused with `thresholds`; not allowed with `quantiles` | the limit for stocks that are bought |
| `portfolio.long.at_least` | a number | | buy where the signal is this or more |
| `portfolio.long.at_most` | a number | | buy where the signal is this or less |
| `portfolio.short` | the other one of the two | refused with `thresholds`; not allowed with `quantiles` | the limit for stocks that are sold. The two sides may not overlap |
| `portfolio.short.at_least` | a number | | sell where the signal is this or more |
| `portfolio.short.at_most` | a number | | sell where the signal is this or less |
| `portfolio.weighting` | `equal` or `value` | refused | `equal`: the same amount in each stock. `value`: in proportion to market value, which is price times number of shares |
| `portfolio.formation_months` | `all`, or a list of months from 1 to 12 | `all` | the calendar months at whose end a portfolio is formed |
| `portfolio.holding_months` | a whole number from 1 to 60 | 1 | how long each is held. It must be long enough that no month is without a portfolio |
| `portfolio.rebalance` | `monthly` | not needed | the old way to say: every month, held for one month. Not together with the two lines above |
| `rules` | a list with at least one entry | refused | everything the paper does, one step per entry |
| `rules[].id` | `R1`, `R2`, and so on, each once | refused | the name of the rule |
| `rules[].text` | text | refused | the rule, precise enough to code from |
| `rules[].source` | text that names a page, such as "p. 12" or "pp. 12-13" | refused | where the paper says it. A made-up case writes "synthetic example" instead |
| `rules[].basis` | `stated` or `translation` | refused | `stated`: in the paper's own words. `translation`: in ours |
| `ambiguities` | a list, which may be empty | empty | what the paper leaves open |
| `ambiguities[].id` | `A1`, `A2`, and so on, each once | refused | the name of the open point |
| `ambiguities[].text` | text | refused | what is open |
| `ambiguities[].options` | a list of at least two different readings | refused | the readings that were considered |
| `ambiguities[].choice` | text or a number | refused | the one that was taken |
| `ambiguities[].reason` | text | refused | why |
| `ambiguities[].source` | text that names a page | refused | where in the paper the question comes up |

Any other name is refused, at the top level and inside every part, and the message lists the names that are allowed.

A column that says which company, date or industry a row belongs to, such as `gvkey`, `fyear` or `sic`, is not an accounting item, so the loader refuses it there. `NOT_ITEMS` in `pot/trial/spec.py` is the full list.

## `spec.yaml` for a market case

| Field | Allowed values | If left out | Meaning |
|---|---|---|---|
| `paper_id` | text | refused | the name of the folder |
| `title` | text | refused | the title of the paper |
| `kind` | `market` | refused | the kind of case |
| `calendar` | `daily` or `monthly` | refused | how often the strategy decides |
| `series` | a list with at least one entry | refused | every series of numbers the strategy uses, one value per date. A traded series holds returns less the Treasury bill rate |
| `series[].name` | text | refused | its name, such as `mkt` for the stock market or `rf` for the Treasury bill rate |
| `series[].lag` | a whole number from 0 | refused | how many dates after its own date a value is known. The engine does the shifting. 0 for anything traded |
| `events` | a list of names | none | lists of dated events, such as scheduled meetings |
| `traded` | a name, or a list of names | `mkt` | the series the strategy holds. Each must be in `series` |
| `benchmark` | a name, or weights above zero by name, such as `{mkt: 0.6, bond: 0.4}` | `mkt` | what the strategy is compared with. Each must be in `series` |
| `judged` | `excess`, `timing` or `alpha` | refused | which return the verdict looks at. `excess`: the whole return above the Treasury bill rate. `timing`: only what comes from moving in and out, so the average position is taken off. `alpha`: what is left after the part that moves with the benchmark |
| `sample` | the two lines below | refused | the years the paper studied |
| `sample.start_year` | a year | refused | the first of them |
| `sample.end_year` | a year, not before the first | refused | the last of them |
| `publication_year` | a year, not before the last of the sample | refused | the year the paper came out |
| `sign` | `1` or `-1` | refused | `1`: hold the weights as the code returns them. `-1`: hold the opposite |
| `rules` | a list with at least one entry | refused | as for a stock case |
| `rules[].id` | `R1`, `R2`, and so on, each once | refused | as for a stock case |
| `rules[].text` | text | refused | as for a stock case |
| `rules[].source` | text that names a page | refused | as for a stock case |
| `rules[].basis` | `stated` or `translation` | refused | as for a stock case |
| `ambiguities` | a list, which may be empty | empty | as for a stock case |
| `ambiguities[].id` | `A1`, `A2`, and so on, each once | refused | as for a stock case |
| `ambiguities[].text` | text | refused | as for a stock case |
| `ambiguities[].options` | a list of at least two different readings | refused | as for a stock case |
| `ambiguities[].choice` | text or a number | refused | as for a stock case |
| `ambiguities[].reason` | text | refused | as for a stock case |
| `ambiguities[].source` | text that names a page | refused | as for a stock case |

Any other name is refused.

## `paper.yaml`

The record of the copy that was read. Every case from a real paper needs one. A made-up case has none.

| Field | Allowed values | If left out | Meaning |
|---|---|---|---|
| `paper_id` | text | refused | the name of the folder |
| `citation` | text | refused | authors, year, title, journal and pages |
| `copy` | the lines below | refused | the file that was read |
| `copy.version` | `published`, `working paper, <date>` or `later reprint, <date>` | refused | which version of the paper it is. The date holds a year of four digits |
| `copy.source` | `publisher`, `author's page`, `institution`, `NBER`, `SSRN` or `working-paper series` | refused | what kind of place it came from |
| `copy.url` | a web address | refused | where exactly |
| `copy.fetched` | a date such as 2027-01-31 | refused | when |
| `copy.supplied_by` | `librarian` or `owner` | refused | who fetched it |
| `copy.pages` | a whole number from 1 | refused | the number of pages in the file |
| `copy.sha256` | 64 digits out of 0 to 9 and a to f | refused | the SHA-256 of the file, a long number worked out from its content |
| `copy.note` | text | empty | anything else a reader of the record must know |

`version_read` in `targets.yaml` must say the same as `copy.version`. The file itself is `papers/<paper id>/paper.pdf` in the main folder. It is never committed. Where it is present, its SHA-256 must be the recorded one.

## `agreement.yaml`

In the pilot two readers read each paper. `python -m pot compare-readings cases/<id>` loads both readings and writes what it finds to this file. It says where they differ and never who is right (`docs/roles/settling.md` says what happens next). If a file of a reading does not load, the command names it, writes nothing and ends with exit code 1.

- `fields_agree`: on how many of the fields that the engine acts on the two agree, such as "20 of 22".
- `fields`: each of these fields by its name in `spec.yaml`, with both values where they differ. What counts is what the engine would do: a default that is left out equals the same value written out, and the order of a list of names does not matter.
- `rules` and `open_points`: how many entries each reading has under `rules` and `ambiguities`. Their texts are not compared.
- `numbers`: the claims of the two `targets.yaml`.
  - `claims`: how many each reading has.
  - `same_in_both`: how many are in both, with the same value, t-statistic, unit and sample.
  - `in_conflict` and `conflicts`: claims from the same page, for the same unit and sample, with another value or t-statistic. Each entry gives the ids in both readings and the sources. When one table holds several such numbers they stand together in one entry, because the command cannot know which belong together.
  - `only_in_one` and `ids_only_in_one`: the claims with no partner in the other reading.
  - `same_primary_number`: whether both readings chose the same number as the primary claim.

## What `signal.py` must be

One function, with any helpers and plain constants it needs. It gets `data` and returns a table. It reads no files and keeps nothing between calls.

**A stock case** has `compute_signal(data)`. It returns a pandas table with one row per month and one column per stock, as `data.wide` gives it. The value in a row may use only what was known at the end of that month. Where a stock has no signal the cell is empty (NaN). It may import `pot.api`, `numpy`, `pandas` and `math`.

```python
from pot.api import cumulative_return


def compute_signal(data):
    return cumulative_return(data, first_lag=11, last_lag=1)
```

Do not rank, pick stocks, lag the result by a month or look at the universe. The engine does all of that from `spec.yaml`. The signal of month t decides what is held from month t+1.

**A market case** has `compute_weights(data)`. It returns one weight per date: 1 means fully invested, 0 means all in Treasury bills, and values between, above and below are allowed. With one traded series it is a pandas Series. With several it is a table with exactly one column for each. The weight of a date earns the return of the next date, so do not shift it yourself. It may import `pot.market.api`, `numpy`, `pandas` and `math`.

```python
MONTHS = 10


def compute_weights(data):
    level = (1.0 + data.series("mkt") + data.series("rf")).cumprod()
    average = level.rolling(MONTHS).mean()
    return (level > average).astype(float).where(average.notna())
```

Weights may be empty at the start, before there is enough history, but not in the middle.

## Each stock on its own

The signal of a stock may be computed from that stock's own history and nothing else. This is checked: the battery (see "The commands") runs the code again with half of the stocks gone and all stock numbers exchanged, and every value must stay the same.

It forbids:

- ranking stocks against each other, or taking an average, a spread or a total across stocks;
- subtracting the market's or an industry's return that was worked out from the stocks in `data`;
- picking a stock by its number, or by its place in the table;
- filling a gap in one stock with a value from another.

The reason is twofold. A mistake across stocks is hard to see. And the real data is licensed: code in which one stock can change what happens to the others could be used to spell out that stock's data. A paper that needs such a step says so in "Engine gaps". The engine cannot do it yet.

Market cases have no stocks, so this rule does not apply to them.

## What `data` offers a stock case

| Call | What it gives |
|---|---|
| `data.months` | the list of all months, as numbers such as 196307 |
| `data.wide(column)` | one column of the monthly data as a table: a row per month, a column per stock |
| `data.accounts(item)` | an accounting item declared in `spec.yaml`, in the same shape, with the value that could be used in each month |
| `data.accounts(item, months_ago=12)` | the value that could be used twelve months before. Empty where the stock belonged to another company then |
| `data.wide_flag(flag)` | made for the engine: turns a true-or-false column of the raw rows into a table. Paper code does not need it |

The columns for `data.wide`:

| Column | What it is |
|---|---|
| `mthret` | the return of the month, dividends included, as a decimal |
| `mthretx` | the same without dividends |
| `mthprc` | the price at the end of the month. A minus sign marks a price that is the middle of bid and ask, so take `.abs()` |
| `shrout` | the number of shares, in thousands |
| `mthvol` | the number of shares traded in the month, in single shares |
| `siccd` | the industry code |
| `primaryexch` | the exchange: `N`, `A` or `Q` |
| `mthdelflg` | `Y` in the month a stock leaves the market, otherwise `N` |
| `sharetype`, `securitytype`, `securitysubtype`, `usincflg`, `issuertype`, `conditionaltype`, `tradingstatusflg` | what kind of share it is. The engine uses them for the universe |
| `permno`, `yyyymm` | the stock number and the month. They label the columns and the rows of every table, so do not ask for them |

Accounting totals are in millions of dollars. Market value in millions is `mthprc` times `shrout` divided by 1000. The made-up accounts of the checks always hold these items, and they fit together as in a real balance sheet: `at`, `lt`, `seq`, `ceq`, `pstk`, `pstkl`, `pstkrv`, `txditc`, `ib` (yearly) and `atq`, `ltq`, `ceqq`, `ibq` (quarterly). Any other item that `spec.yaml` declares, such as `revt`, gets a made-up series of its own. It has missing, zero and negative values, and it is unrelated to every other item, so sales can be smaller than costs there.

Helpers from `pot.api`:

| Helper | What it gives |
|---|---|
| `cumulative_return(data, first_lag, last_lag, min_months)` | the compounded return from month t-first_lag to month t-last_lag. Empty if any month is missing, unless `min_months` allows fewer |
| `last_december(table)` | for each month, the value of an earlier December: from June of year y through May of y+1, that of December of y-1 |

## What `data` offers a market case

| Call | What it gives |
|---|---|
| `data.calendar` | all dates, in order. They are known in advance, the values are not |
| `data.frequency` | `daily` or `monthly` |
| `data.series_names` | the names of the series in `spec.yaml` |
| `data.series(name)` | one series, a value per date, already moved by its `lag` |
| `data.event_names` | the names of the event lists |
| `data.events(name)` | one event list, with the columns `date` and `known_from`, the day it was announced |
| `data.replace(table, events)` | made for the checks: the same data with other contents. Paper code does not need it |

Helpers from `pot.market.api`. With `ahead=1` each answers for the next date, which is the one today's weight is held on. This is allowed, because the calendar is known in advance.

| Helper | What it gives |
|---|---|
| `trading_day_of_month(data, ahead)` | 1 for the first trading day of the month, 2 for the second |
| `trading_day_from_month_end(data, ahead)` | 1 for the last trading day of the month, 2 for the one before |
| `day_of_week(data, ahead)` | 0 for Monday to 6 for Sunday |
| `month_of_year(data, ahead)` | 1 for January to 12 for December |
| `days_to_event(data, name, ahead)` | dates until the next event that has been announced, 0 on the day itself |
| `days_since_event(data, name, ahead)` | dates since the last one |
| `hold_from_month_end(data, values)` | the value on the last trading day of each month, kept until the last trading day of the next |

## What the lint flags

The lint reads `signal.py` without running it and looks for known bad patterns. It can be wrong: it may flag harmless code, and then the code must be written another way.

| Rule | What it flags |
|---|---|
| `syntax` | the file is not valid Python |
| `import` | an import other than the ones named above |
| `module-level` | anything outside a function that is not an import, a plain constant or the opening comment text |
| `global-state` | `global` and `nonlocal`, which keep something between calls |
| `mutable-default` | a default value of a function that is not a plain constant |
| `private-access` | a name after a dot that starts with an underscore |
| `outside-access` | files, the internet, the system, and ways to run code from a text: `open`, `eval`, `os`, `read_csv`, `query` and many more |
| `negative-shift` | `shift` with a minus sign, which brings later values to earlier dates |
| `back-fill` | `bfill`, `backfill` and `interpolate`, which fill a gap with later values |
| `centred-window` | `rolling` with `center`, whose window reaches into the future |
| `last-rows` | `tail`, `last` and `iloc` with a minus sign, which pick the end of the data |
| `time-reversal` | a slice that runs backwards, such as `[::-1]` |
| `other-stocks` | work across the columns of a table, such as `axis=1`, and the use of `.columns`. Stock cases only |
| `stock-number` | picking a stock by its number. Stock cases only |
| `accounts-shift` | `shift`, `diff` or `pct_change` on accounting data. Use `months_ago` instead. In practice stock cases only |

`check-case` has one more check of this kind, called "targets not named". The code may hold no text that names a file kept from the coder (`targets.yaml`, `decisions.md`, `agreement.yaml` or the folder `readings`), nor the name `load_targets`. Comments do not count, and neither do ordinary words such as "the paper targets a volatility".

## Tests in the case's folder

The coder's tests are in `cases/<paper id>/test_signal.py` and the breaker's in `test_breaker.py`. Run them from the main folder:

```
python -m pytest cases/<paper id>
```

`check-case` runs them too. `python -m pytest cases` runs the tests of every case.

A test never writes `import signal`: Python has a module of its own with that name and would load it instead. Two functions of `pot.trial.runner` load the code from the case's folder:

- `case_signal(case_dir, panel)` runs `compute_signal` alone and returns its table.
- `run_case_detail(case_dir, panel)` runs the whole case with the fields of its `spec.yaml`. In the result, `monthly` holds the returns of each month and `holdings` the stocks and weights of each side.

`panel` is the monthly table with all its columns. `small_panel` in `pot.synth.small_panel` builds one from a few rows of stock, month and return:

```python
from pathlib import Path

import pytest

from pot.synth.small_panel import small_panel
from pot.trial.runner import case_signal, run_case_detail

CASE = Path(__file__).parent


def test_R1_the_signal_leaves_out_the_newest_month():
    # Eleven months of 2 percent count. The 50 percent of the twelfth month, December 1970, does not.
    rows = [(10001, 197001 + month, 0.02) for month in range(11)] + [(10001, 197012, 0.50)]
    assert case_signal(CASE, small_panel(rows)).loc[197012, 10001] == pytest.approx(1.02**11 - 1)


def test_R2_the_highest_third_is_bought_in_equal_weights():
    # Six stocks earn 1 to 6 percent a month, so the highest third is stocks 5 and 6. Stock 6 is a hundred times larger.
    months = [*range(197001, 197013), 197101]
    rows = [(stock, month, stock / 100) for stock in range(1, 7) for month in months]
    held = run_case_detail(CASE, small_panel(rows, shrout={6: 100_000.0})).holdings
    bought = held[(held["yyyymm"] == 197101) & (held["side"] == "long")]
    assert dict(zip(bought["permno"], bought["weight"])) == {5: 0.5, 6: 0.5}
```

Every other column has a fixed value: an ordinary share of a US company on the NYSE, a price of `20.0`, `1000.0` thousand shares, `5000.0` shares traded, and no dividend. To change a column, name it: `mthprc=5.0` in all rows, `mthprc={10001: 5.0}` for one stock, `mthprc={(10001, 197001): 5.0}` for one stock in one month.

A test may import `pytest`, `numpy`, `pandas` and any public name of `pot`. The short list of imports in "What `signal.py` must be" is for `signal.py` only. For a market case, `load_weights_function(case_dir)` in `pot.market.runner` gives `compute_weights`, `run_market_case(case_dir, data)` runs the whole case, and `MarketData` in `pot.market.data` makes `data` from a table of series.

## The commands

Run them from the main folder of the repository. The commands in this first table use made-up data.

| Command | What it does |
|---|---|
| `python -m pot check-case cases/<id>` | checks all files of the case, one line per check, and says PASS or FAIL with the reason. Takes up to a minute or so |
| `python -m pot check-case cases/<id> --quick` | the same without the slow parts: the battery and the case's own tests |
| `python -m pot check-case cases/<id> --code-only` | the same for the coder, who must not have the files that hold what the paper found. Can be combined with `--quick` |
| `python -m pot compare-readings cases/<id>` | compares `readings/a` with `readings/b` and writes `agreement.yaml` |
| `python -m pot battery cases/<id>` | the battery alone: the tests that run the code to see whether it uses the future |
| `python -m pot run-synth cases/<id>` | runs the strategy on made-up data and prints its average return |
| `python -m pot judge-synth cases/<id>` | runs it through the full verdict rules on made-up data |
| `python -m pot freeze-case cases/<id>` | runs `check-case` in full and, if all is well, writes `frozen.yaml` |

A market case has more commands. They use the free public files (see `docs/data-notes.md`), and the person who starts the real runs is the only one who uses the second group:

| Command | What it does |
|---|---|
| `python -m pot public-data list` | names every series and every kind of date a market case may ask for. No download |
| `python -m pot public-data check` | downloads the files that are missing and prints facts about them, never a value |
| `python -m pot public-data compare` | says whether the provider has changed a file since. Replaces nothing |

| Command | What it does |
|---|---|
| `python -m pot market-run cases/<id> --run check` | runs the strategy on real data for the paper's own years only, and compares it with the paper. At most three times per paper |
| `python -m pot market-run cases/<id> --run sealed` | the one run on all years. Only after a check run of the same files has passed |
| `python -m pot market-not-tested <id> --why <word> --reason "<sentence>"` | records that a paper is not tested, and why. The paper stays in the count |
| `python -m pot market-judge-all` | gives the outcomes, once every listed paper has a sealed run or is recorded as not tested |

The commands of the second group refuse until the rules of the project and the case are frozen and all changes are committed. Each writes one record under `results/released/market/`, which must be committed before the next run. The record holds averages and sums over at least five years, never the return of a month. The monthly returns stay on the computer, in `data/market-series/`. With `--practice` and a folder of made-up files, `market-run` can be tried out at any time. Its records go to `data/practice/`, and nothing accepts them as real.

`check-case` works from the first day. While there is no `signal.py` it says "rules only" and checks the rest. If anything fails, the command ends with exit code 1, otherwise with 0.

Each line names what was checked:

| Line | What must hold |
|---|---|
| `spec.yaml` | it loads |
| `paper.yaml` | it loads, `targets.yaml` was read from the same version, and the copy, if it is on this computer, is the recorded one |
| `targets.yaml` | it loads and belongs to the spec |
| `decisions.md` | it has the two headings |
| `signal.py` | the lint finds nothing, and the function is there |
| `targets not named` | the code names no file kept from the coder |
| `look-ahead battery` | every part passes |
| `case tests` | every test in the case's folder passes. Without test files: "not run" |
| `frozen files` | no file changed since the freeze |

With `--code-only` there is a line for each file kept from the coder: `targets.yaml`, `decisions.md`, `agreement.yaml` and `readings`. Each says "kept from the coder" and does not count against the case. If one of them is there, the command fails, and the coder stops and says so. `freeze-case` has no such mode.

The battery has five parts. For a stock case: the lint; cutting the data off at a date, after which no earlier value may change; turning later data into garbage, with the same demand; each stock on its own; and made-up markets with nothing to find, where the strategy must not look profitable. For a market case the fourth part is another one: results for the paper's own years may not change when later data is removed.

`frozen.yaml` holds the SHA-256 of `spec.yaml`, `signal.py`, `targets.yaml` and, in a case that has one, `paper.yaml`. That is a long number worked out from the text of a file, and any change to the text changes it. From then on `check-case` fails if one of them was changed, and names it. A frozen case is never frozen again by the command. `decisions.md` and `review.md` may still grow.

## When the check on the paper's own years fails

After the freeze of the case, the code runs on real data of the paper's own years, and the result is compared with the number in `targets.yaml` (`protocol/replication_bands.yaml`). For the 15 market papers of version 1 this happens if it fails (`protocol/fallback_rule.yaml`):

- **Look for the cause** in totals and averages of the paper's own years only, never at a later year.
- **The code** may change only together with a new test on made-up data that failed before the change.
- **The rules** may change only with a correction that names the page of the paper.
- **At most three runs** on the paper's own years, the first one included.
- **After that** the paper is recorded as "not tested", with its reason. It stays in the count of 15, gets no outcome, and no reserve takes its place.
