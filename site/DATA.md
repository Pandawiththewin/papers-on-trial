# The data the site reads

The site reads only JSON files in one folder:

- `scoreboard.json`: totals, and one entry per paper.
- `papers/<id>.json`: one file for each of the 15 papers of version 1. A paper with an outcome has a card. Any other paper has a short file that says how far it has come and holds no result. The file name is the paper's id.

There are two such folders, and they never mix:

| Folder | Written by | Holds |
|---|---|---|
| `site/data/` | `python -m pot site-data`, from the main folder of the repository | what the project publishes: the sealed releases and the records of the whole-market papers in `results/released/`, the files in `cases/` and the list of papers that `protocol/scope.yaml` names, and nothing else |
| `site/demo-data/` | `npm run demo-data`, in `site/` | made-up papers for building the site. Every file says `"fake": true` |

The build takes `site/data/`, or `site/demo-data/` when `SITE_DATA=demo` is set. It stops if the first holds made-up data or the second holds any other.

`lib/contract.ts` holds the same contract as TypeScript types and a parser. The build runs the parser on every file and stops at the first problem, naming the file and the field, for example `data/papers/demo_004.json: field windows.own.net.mean: does not match the mean of the series`. `pot/site_contract.py` holds the names of the fields for the command, which refuses to write any other. A change of a field is made in all three places.

Version 1 holds whole-market papers only. The contract also describes the card of a stock paper, whose code stays in the repository. Its fields, and the words `stock_level`, `their_signal`, `evaluated_only`, `fallback`, `no_profit_after_costs` and `needs_outside_series`, do not occur in the files of version 1.

## Conventions

- Every field listed is required. A value that does not exist is `null`, never left out. A field that is not listed is refused.
- Returns, costs and shares are decimals, not percent: `0.0052` is 0.52%. Returns are per month, long minus short, signed so the paper's predicted direction is positive.
- `gross` is before costs, `net` is after costs. `own` is the paper's own years, `gap` the years after them up to and including the publication year, `post` the years after that.
- Months are whole numbers written `yyyymm`. NaN and infinity are not allowed (`json.dumps(..., allow_nan=False)`).
- Text is shown to readers as it is: plain sentences, no HTML.
- The real files have sorted keys and the decimals of `protocol/release_rules.yaml`: four for returns and costs, two for t-statistics, shares and ratios. The same inputs give the same bytes. No clock is read.

## The header, in every file

| Field | Type | Meaning |
|---|---|---|
| `schema` | `"pot.site/1"` | |
| `fake` | true or false | Made-up data. One `true` in any file puts the demo notice on every page. |
| `provisional` | true or false | Labels may still change, because some of the 15 papers have neither an outcome nor the state `not_tested`, or because the whole-market papers were not yet judged together. The same in every file. |
| `uses_wrds` | true or false | The file holds results computed from WRDS data. One `true` in any file puts the WRDS credit line in every footer. |
| `protocol_version` | text | Version of the frozen rules, for example `1.1`. |
| `data_through` | yyyymm | Last month of data. |

## Words with a fixed list

| Field | Allowed values |
|---|---|
| outcome | `still_works`, `faded`, `never_worked`, `no_profit_after_costs`, `too_early` |
| tag | `weaker` (only with still_works), `robust` (still_works or faded), `before_costs`, `leaning_still_works` or `leaning_faded` (only with too_early) |
| evidence | `stock_level` (rebuilt from stock-level data), `public_series` (the rule that decides when to trade is rebuilt by this project, the returns it trades are a public source's), `their_signal` (their signal, our portfolios), `evaluated_only` |
| replication | `matched`, `approximately_matched`, `not_matched`, `not_comparable` (how our number compares with the one in the paper), `fallback` (judged on the fallback) |
| state | `listed`, `rules_written`, `coded`, `waiting_for_data`, `frozen`, `needs_outside_series`, `not_tested`, `finished` |
| kind | `stock`, `market` |
| stock band | `20-49`, `50-99`, `100-199`, `200-499`, `500-999`, `1000+` |
| check name | `truncation`, `poison`, `availability`, `null_world`, `lint`, `planted_bugs`, `real_data_truncation`, `real_data_poison`, `real_data_later_years` |
| check result | `pass`, `fail`, `not_applicable` |

The outcome names are those of `pot/stats/verdict.py`, and the stock bands those of `pot/vault/report.py`. The engine's `reason` and `leaning` become tags.

The state of a paper follows from which files exist:

| State | When |
|---|---|
| `listed` | on a list, no `spec.yaml` |
| `rules_written` | there is a `spec.yaml` |
| `coded` | there is a `signal.py` too |
| `waiting_for_data` | `frozen.yaml` matches the files, and no report of this paper has come out of the vault. For a whole-market paper: no check run is on record |
| `frozen` | the same, and some report has, but not the sealed release. For a whole-market paper: a check run is on record, but not the sealed run |
| `needs_outside_series` | there is a sealed release, but the design (section 12) also asks for a public return series before the paper gets an outcome: the rebuild missed 1.96 in the paper's own years, or more than a fifth of the sample months were left out. No input holds such a series yet |
| `not_tested` | a whole-market paper with the record `not_tested.json`. It gets no outcome and stays in the count |
| `finished` | there is a sealed release, or for a whole-market paper a sealed run, and an outcome |

The reason on a card is one of these sentences, kept in `pot/site_data.py` (`REASONS`) and chosen by the outcome and the reason the engine gives:

- In the paper's own years, before costs, the average return is too close to zero to rule out luck, in our rebuild and in the outside check.
- In the paper's own years, before costs, the average return is too close to zero to rule out luck. (A whole-market paper, which has no outside check. Kept in `pot/site_market.py`.)
- Too few months have passed since publication to test the strategy.
- The average return after publication is above zero by more than luck explains.
- The average return after publication is above zero by more than luck explains, but it is also lower than in the paper's own years by more than luck explains.
- Once trading costs are taken off, the average return in the paper's own years is too close to zero to rule out luck.
- The average return after publication is lower than in the paper's own years by more than luck explains.
- The return after publication is too uncertain: it is neither clearly above zero nor clearly lower than in the paper's own years.

## `papers/<id>.json` of a paper without an outcome

The header, and `id`, `title`, `authors`, `year`, `journal`, `kind`, `state`, `links` and `not_tested_reason`, with the meanings below. `not_tested_reason` is a sentence that says why the paper is not tested, and null in every other state. `state` is not `finished`. `title` is null until the rules are written down, because the list does not hold titles. There is no other field, so such a file cannot carry a result.

## `papers/<id>.json` of a paper with an outcome

The header, and:

| Field | Type | Meaning |
|---|---|---|
| `id` | 3 to 40 of `a-z 0-9 _`, starting with a letter | |
| `state` | `finished` | |
| `title`, `journal` | text | The title is the one in `spec.yaml`, the journal is as the list writes it. |
| `category` | text or null | The family of a whole-market paper. The list of stock papers has no categories, so there it is null. |
| `authors` | list of text, at least one | |
| `year` | whole number | Publication year. |
| `kind` | kind | |
| `signal` | text | The short name of the signal in `spec.yaml`. For a whole-market paper the names of the series and dates its rules look at. |
| `rules` | list of `{id, text, source, basis}`, at least one | As in `spec.yaml`. `basis` is `stated` or `translation`. |
| `ambiguities` | list of `{question, choice}` | May be empty. |
| `links` | `{spec, code, review}` | Paths inside the repository such as `cases/abc/spec.yaml`, or null. Not web addresses. |
| `outcome` | outcome | |
| `tags` | list of tags, no repeats | |
| `reason` | text | One of the fixed sentences above. |
| `negative_since_publication` | true or false | The engine's flag of the same name. |
| `evidence`, `replication` | see above | |
| `evidence_note` | text or null | For a whole-market paper always given: whose returns the result is built on, for example Ken French's market factor. |
| `replication_note` | text or null | How the comparison with the paper's number was judged, in the fixed words of `pot/trial/anchor.py`, or why the paper is judged on the fallback. |
| `paper_ratio` | `{mean, t_stat}` or null | Our average return and t-statistic in the paper's own years, before costs, each divided by the paper's. Null where the two cannot be divided. |
| `windows` | `{own, gap, post}` | See below. |
| `retained` | `{share, low, high, level}` or null | Share of the original return kept after publication, with its interval. `low` and `high` are null if the interval has no limits. The whole field is null if the paper failed a gate in its own years, or has fewer than 20 months after publication. |
| `sharpe_post` | number or null | Yearly Sharpe ratio after publication of the judged series. |
| `series` | `{first_month, gross, cost_blocks}` or null | See below. |
| `series_note` | text or null | Given exactly when `series` is null: why it cannot be shown. |
| `blocks` | list of `{first_year, last_year, months, sum}` or null | See below. Given exactly for a whole-market paper. |
| `costs` | see below, or null | |
| `checks` | `{lookahead, thin_months, stocks_long, stocks_short}` | `lookahead` is a list of `{name, result}` and may be empty: only checks whose result is on record are listed. `thin_months` is the number of months left out at the start of the record, or null. The other two are bands or null. |

### A window

`{first_year, last_year, months, gross, net}`. `first_year` and `last_year` are the calendar years of the months in the series, and are null when `months` is 0. `gross` and `net` are each `{mean, t_stat}`:

- `mean`: mean monthly return, rounded to four decimals.
- `t_stat`: in `own` the plain t-statistic, because that is what the 1.96 rule uses (the engine's `t_plain`). In `gap` and `post` the one with the larger standard error (`t_robust`).

Both are null when the window has fewer than 20 months. `net` is null in all three windows exactly when the tag `before_costs` is set.

### The series

Released months form one unbroken run, so the month is not repeated on every row: `first_month` is the first month and `gross[i]` is the return `i` months later. `cost_blocks` is a list of `{months, cost}`, or null when there is no series after costs. The blocks follow each other from the first month on and cover the series. `cost` is the total cost of the block. When in a block the costs arose is not known outside the vault, so each month pays the average, `cost / months`. The return of a month after costs is not in the file, because rounding it would change the averages.

The parser checks that the three window lengths add up to the length of the series, that the years fit, and that each mean, before and after costs, is the mean of its months (to four decimals).

`series` is null where a source does not allow its data to be passed on. That is so for every whole-market paper (design, section 9): in the months in which the strategy holds the market, its return is the source's own figure.

### The blocks

A whole-market paper shows `blocks` in place of the series. Each covers five calendar years or more, and they follow each other up to the last year of data. `sum` is the sum of the monthly returns of the block, before costs and less what the strategy is compared with, to four decimals. The first block starts in the first full year of the record. The list is empty when the record is too short for one block. No single return can be worked out from these sums.

### Costs

For a stock paper with a net series:

```json
{
  "kind": "stock",
  "shares": {"closing_quotes": 0.5, "estimated": 0.4, "similar_stock": 0.05, "rule_of_thumb": 0.05},
  "windows": {
    "own": {"turnover_long": 0.31, "turnover_short": 0.29, "spread_paid": 0.002},
    "gap": null,
    "post": {"turnover_long": 0.33, "turnover_short": 0.3, "spread_paid": 0.001}
  },
  "half": {"outcome": "still_works", "changes": false},
  "double": {"outcome": "faded", "changes": true}
}
```

`shares` are shares of all trading. Each is rounded to two decimals, so they add up to 1 within 0.02. Null when nothing was traded. `windows` repeats the release: the share of each side replaced in an average month and the full spread paid, or null for a window with fewer than 20 months. `half` and `double` give the outcome when all papers are judged together again at that cost, and `changes` must be true exactly when it differs from the paper's outcome.

For a market paper: `{"kind": "market", "position_changes": 120, "break_even_one_way": 0.004}`. Both are for the years after publication; the second is null when nothing was traded or the return was not above zero. For a stock paper without a net series: null.

## `scoreboard.json`

The header, and:

- `as_of`: the day the results stand at, `yyyy-mm-dd`: the one given with `--as-of`, otherwise that of the latest sealed release or final record of a whole-market paper. Null when there is neither.
- `totals.planned`: how many papers the scope covers. `totals.finished`: how many have a card.
- `totals.outcomes`: the number of papers for each of the five outcomes, zeros included.
- `totals.pooled`: `{level, papers, gross, net}`, or null while no paper with a series after costs has a card. `level` is the level of the intervals, for example 0.9. `papers` is `{own, gap, post}`: how many papers have a month in each window. `gross` and `net` are `{own, gap, post}` with `{mean, low, high}` for each window, or null for a window without papers. Both are averages over the same papers, those with a card and a series after costs.
- `totals.pooled_market`: the same for the whole-market papers, as `{level, papers, gross}`, before costs only. Null until all of them were judged together.
- `papers`: one entry per card, in any order, with `id`, `title`, `authors`, `year`, `kind`, `category`, `outcome`, `tags`, `evidence`, `replication`, `sharpe_post` copied from the card, and:
  - `mean`: `{own, gap, post}`, the window means of the judged series: net where it exists, otherwise gross.
  - `retained`: the card's `retained.share`, or null.
- `unfinished`: the papers without a card, as `{id, title, authors, year, journal, kind, state}`. May be empty.

The two lists together must hold as many papers as `totals.planned`. The build refuses a scoreboard that disagrees with a paper's file, or a file without an entry.

## When the command refuses

It writes nothing, says why and ends with exit code 1 when:

- a file under `results/released/` fails `python -m pot verify-released`;
- a sealed release belongs to a paper that is not on the list, or whose case is not frozen, or whose files changed since the freeze;
- a record of a whole-market paper contradicts its case, the other records or the joint judging;
- a sealed release does not run to the last month of the data, or contradicts its own months on whether it reproduces the paper;
- a case does not load, is of another kind than its list, or carries another paper's id; or a frozen case without a release has changed;
- `protocol/scope.yaml` does not name a known list, or the list does not hold as many different papers as it says;
- the output would hold a field that is not in this contract, or lack one.
