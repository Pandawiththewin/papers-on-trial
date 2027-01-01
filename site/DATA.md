# The data the site reads

The site reads only JSON files in `site/data/`:

- `scoreboard.json`: totals, and one entry per paper.
- `papers/<id>.json`: everything on one paper's card. The file name is the paper's id.

`lib/contract.ts` holds the same contract as TypeScript types and a parser. The build runs the parser on every file and stops at the first problem, naming the file and the field, for example `data/papers/demo_004.json: field windows.own.net.mean: does not match the mean of the series`.

## Conventions

- Every field listed is required. A value that does not exist is `null`, never left out. A field that is not listed is refused.
- Returns, costs and shares are decimals, not percent: `0.0052` is 0.52%. Returns are per month, long minus short, signed so the paper's predicted direction is positive.
- `gross` is before costs, `net` is after costs. `own` is the paper's own years, `gap` the years after them up to and including the publication year, `post` the years after that.
- Months are whole numbers written `yyyymm`. NaN and infinity are not allowed (`json.dumps(..., allow_nan=False)`).
- Text is shown to readers as it is: plain sentences, no HTML.

## The header, in every file

| Field | Type | Meaning |
|---|---|---|
| `schema` | `"pot.site/1"` | |
| `fake` | true or false | Made-up data. One `true` in any file puts the demo notice on every page. |
| `provisional` | true or false | Labels may still change because not all papers are in. |
| `uses_wrds` | true or false | One `true` in any file puts the WRDS credit line in every footer. |
| `protocol_version` | text | Version of the frozen rules, for example `1.1`. |
| `data_through` | yyyymm | Last month of data. |

## Words with a fixed list

| Field | Allowed values |
|---|---|
| outcome | `still_works`, `faded`, `never_worked`, `no_profit_after_costs`, `too_early` |
| tag | `weaker` (only with still_works), `robust` (still_works or faded), `before_costs`, `leaning_still_works` or `leaning_faded` (only with too_early) |
| evidence | `stock_level` (rebuilt from stock-level data), `public_series` (rebuilt from public series), `their_signal` (their signal, our portfolios), `evaluated_only` |
| replication | `matched`, `approximately_matched`, `fallback` (judged on the fallback) |
| kind | `stock`, `market` |
| stock band | `20-49`, `50-99`, `100-199`, `200-499`, `500-999`, `1000+` |
| thin-month band | `0`, `1-12`, `13-24`, `25-60`, `61+` |
| check name | `truncation`, `poison`, `availability`, `null_world`, `lint`, `planted_bugs`, `real_data_truncation` |
| check result | `pass`, `fail`, `not_applicable` |

The outcome names are those of `pot/stats/verdict.py`, and the stock bands those of `pot/vault/report.py`. The engine's `reason` and `leaning` become tags.

## `papers/<id>.json`

The header, and:

| Field | Type | Meaning |
|---|---|---|
| `id` | 3 to 40 of `a-z 0-9 _`, starting with a letter | |
| `title`, `journal`, `category` | text | |
| `authors` | list of text, at least one | |
| `year` | whole number | Publication year. |
| `kind` | kind | |
| `signal` | text | The signal in a few plain words. |
| `rules` | list of `{id, text, source, basis}`, at least one | As in `spec.yaml`. `basis` is `stated` or `translation`. |
| `ambiguities` | list of `{question, choice}` | May be empty. |
| `links` | `{spec, code, review}` | Paths inside the repository such as `cases/abc/spec.yaml`, or null. Not web addresses. |
| `outcome` | outcome | |
| `tags` | list of tags, no repeats | |
| `reason` | text | One sentence. |
| `negative_since_publication` | true or false | The engine's flag of the same name. |
| `evidence`, `replication` | see above | |
| `evidence_note`, `replication_note` | text or null | For example that a public series is itself a portfolio someone computed, or why the paper is judged on the fallback. |
| `windows` | `{own, gap, post}` | See below. |
| `retained` | `{share, low, high, level}` or null | Share of the original return kept after publication, with its interval. `low` and `high` are null if the interval has no limits. The whole field is null if the paper failed a gate in its own years. |
| `sharpe_post` | number or null | Yearly Sharpe ratio after publication of the judged series. |
| `series` | `{first_month, gross, net}` or null | See below. |
| `series_note` | text or null | Given exactly when `series` is null: why it cannot be shown. |
| `costs` | see below, or null | |
| `checks` | `{lookahead, thin_months, stocks_long, stocks_short}` | `lookahead` is a list of `{name, result}` and may be empty; the other three are bands or null. |

### A window

`{first_year, last_year, months, gross, net}`. `first_year` and `last_year` are the calendar years of the months in the series, and are null when `months` is 0. `gross` and `net` are each `{mean, t_stat}`:

- `mean`: mean monthly return, rounded to four decimals.
- `t_stat`: in `own` the plain t-statistic, because that is what the 1.96 rule uses (the engine's `t_plain`). In `gap` and `post` the one with the larger standard error (`t_robust`).

Both are null when the window has fewer than 20 months. `net` is null in all three windows exactly when the tag `before_costs` is set.

### The series

Released months form one unbroken run, so the month is not repeated on every row: `first_month` is the first month and `gross[i]` is the return `i` months later. `net` is a list of the same length, or null when there is no series after costs.

The parser checks that the three window lengths add up to the length of the series, that the years fit, and that each mean is the mean of its months (to four decimals).

Set `series` to null where a source forbids republishing it (results built on Ken French's files, design section 9).

### Costs

For a stock paper with a net series:

```json
{
  "kind": "stock",
  "shares": {"closing_quotes": 0.5, "estimated": 0.4, "similar_stock": 0.05, "rule_of_thumb": 0.05},
  "turnover_per_side": 0.3,
  "monthly_cost": 0.0012,
  "spread_paid": 0.002,
  "half": {"outcome": "still_works", "changes": false},
  "double": {"outcome": "faded", "changes": true}
}
```

`shares` are shares of all trading and add up to 1. `turnover_per_side` is the average of the long and the short side. `spread_paid` is the full spread. `changes` must be true exactly when that outcome differs from the paper's outcome.

For a market paper: `{"kind": "market", "position_changes": 120, "break_even_one_way": 0.004}`. Both are for the years after publication; the second is null when nothing was traded. For a stock paper without a net series: null.

## `scoreboard.json`

The header, and:

- `totals.planned`: how many papers the project set out to test. `totals.finished`: how many have a card.
- `totals.outcomes`: the number of papers for each of the five outcomes, zeros included.
- `totals.pooled`: `{level, gross, net}`. `level` is the level of the intervals, for example 0.9. `gross` and `net` are `{papers, own, gap, post}` with `{mean, low, high}` for each window; `papers` is how many papers went in. `net` may be null.
- `papers`: one entry per card, in any order, with `id`, `title`, `authors`, `year`, `kind`, `category`, `outcome`, `tags`, `evidence`, `replication`, `sharpe_post` copied from the card, and:
  - `mean`: `{own, gap, post}`, the window means of the judged series: net where it exists, otherwise gross.
  - `retained`: the card's `retained.share`, or null.
- `not_tested`: papers without a card, as `{id, title, authors, year, kind, reason}`. May be empty.

The build refuses a scoreboard that disagrees with a card, or a card without an entry.
