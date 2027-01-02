# Decisions: kamstra2003

**Read when I began:** the brief for market papers, `docs/roles/reader.md`, `docs/writing-a-case.md`, the code of `pot/market/`, `protocol/market_rules.yaml`, this case's `paper.yaml` and the made-up market cases `toy_stock_bond` and `toy_turn_of_month` (format only). Then the paper, whole, once. Nothing from the web, no other paper's case, no result of the project. The task's message said in advance that the project has only monthly US dollar returns for countries.

**Page numbers** are the printed ones, 324 to 343. Page n of the file is printed page 323 + n.

**Signs.** The text layer of the file drops minus signs. Signs here come from the pictures of the pages.

## Choices, in order

1. **Which part of the paper is the strategy.** Most of the paper is a regression, country by country, of daily returns on the length of the night and control variables (equation 5, p. 334; Tables 3 and 4A to 4C, pp. 335-337). The only trading strategies are in Section IV.B (p. 338). They use Sweden and Australia. I took those.
2. **Which of them.** The section gives a neutral portfolio, an allocation that follows the effect, one against it, and a long-short version of each. I took the allocation that follows the effect: it is the first strategy described, and the neutral portfolio is there to be compared with it. The long-short version is the same bet at twice the size around the neutral mix.
3. **When the market is held.** Footnote 9 (p. 333) fixes the seasons by date. Monthly data cannot move inside a month, so the moves go to the nearest month ends, end of September and end of March (A1). I compared days on the calendar only.
4. **Fall is held too.** The paper expects low returns in fall and high ones in winter (pp. 326, 334), yet its strategy holds a market through both (p. 338). I wrote down the strategy as it is described, not one that leaves out the fall.
5. **Hours of night are not used.** Equations 1 to 3 (pp. 333-334) feed the regression. The strategy uses only the dates, so the formulas are not rules.
6. **Years.** Both indices exist from 1982-09-15 to 2001-12-18 (Table 2, p. 328). The whole years inside are 1983 to 2000 (A3).
7. **First month held.** The rule needs no history. In the paper the first position could start at the equinox of September 1982. In the project it starts in the second month of the data; the first month of the sample, January 1983, is held in Sweden.
8. **How it is judged.** The strategy is always invested, in one of two markets, and is set against a named mix, so I first read the brief's rule as `alpha` against 50/50 (A6). The lead changed this to `timing`, which gives the paper's own measure, the plain difference from the neutral mix, because each market is held in six months of twelve.
9. **Primary claim.** The return above the neutral portfolio, marked `different` with the word `other_series`.

## Series in the paper

- **Sweden:** Veckans Affärer index, Stockholm, from Datastream, daily, 1982-09-15 to 2001-12-18. Value-weighted, without dividends.
- **Australia:** All Ordinaries index, Sydney, from Datastream, daily, 1980-01-03 to 2001-12-18. Value-weighted, without dividends.
- Sources: footnote 7 (p. 326), Table 1 (p. 327), Table 2 (p. 328). Days on which an exchange was closed were removed (footnote 7, pp. 326-327). The currency is not stated.
- **Bill rate or bond:** none. The strategy never holds cash, and returns are raw.
- **Event list:** none. The equinoxes are fixed dates (footnote 9, p. 333).
- **Used only in the regressions:** four US indices (S&P 500 from 1928, NYSE and AMEX from 1962, NASDAQ from 1972, all to the end of 2000), one index each for Britain, Germany, Canada, New Zealand, Japan and South Africa, and cloud cover, precipitation and temperature in the city of each exchange (p. 335, footnote 13).

## What daily or monthly data can build

| Result in the paper | Can the project build it? |
|---|---|
| Sweden and Australia, following the effect (p. 338) | Approximately: monthly, in US dollars, moves at the month ends after the equinoxes. **This is what the case builds** |
| Sweden and Australia: neutral, against the effect, long-short (p. 338) | Approximately, in the same way |
| Other pairs of a northern and a southern market (footnote 16, pp. 338-339) | Approximately, where a country series exists. The article prints no numbers for them |
| Regression for the S&P 500, daily (Tables 3 and 4A) | The part without weather can be approximated with the daily `mkt`, another index. It is a regression, not a strategy |
| Regressions for NYSE, NASDAQ and AMEX (Tables 3 and 4A) | No: no such daily series |
| Regressions for the other countries (Tables 3, 4B and 4C) | No: they need daily country returns |
| Average return by calendar month (Figures 1 to 5) | Roughly, for countries with a monthly series. Not a strategy |

**The rule "Which version is built".** Read strictly, the main strategy cannot be built, since it moves inside a month. The rule then points to the first version in the main table that can be built. Here that table (Table 3) holds no strategy, only parts of average returns computed from coefficients fitted on the whole sample, which the brief says are never built. A US strategy, such as holding the US market in fall and winter, or in winter only, appears nowhere in the article and would be my invention. So I kept the paper's own strategy at monthly steps. This choice was made without any result of the project. The lead has confirmed it (see "Settled by the lead").

## Engine gaps

- **Moves inside a month.** The paper moves at the equinoxes; the fields move at the next month end. From September 21 to 30 the case still holds Australia, and from March 21 to 31 still Sweden: about 21 days of a year in the wrong market. This is a limit of the data, not of the engine. I think it matters moderately: most of each half-year is right, but September is a month to which the paper gives a special role.
- **Currency (open).** The paper does not state its currency; its local indices suggest local currency. The project's series are in US dollars. US dollar returns contain the moves of the krona and the Australian dollar. These add noise to the difference between the two markets. May matter a good deal.
- **Dividends (open).** The paper leaves them out. Whether the project's country series include them is not known to me. If the project's country series include them, the seasonal timing of dividends in the two countries adds a little.
- **Other indices.** The project's country portfolios are not the two named indices. Probably small.
- **Measure.** No gap any more: `timing` takes off half of each market's return, as the paper does.

## Data needed

- `country_Sweden`: monthly return of the Swedish stock market in US dollars, less the US bill rate.
- `country_Austrlia`: monthly return of the Australian stock market in US dollars, less the US bill rate.
- The US bill rate, only to turn both into excess returns. The rule itself does not use it, so `rf` is not in `series`.

## Counts in the paper

- 12 indices in 9 countries (Table 1, p. 327).
- Daily observations: fewer than 3,000 for New Zealand and more than 19,000 for the S&P 500 (p. 327). No count is printed for Sweden or Australia.
- Two moves of the portfolio a year (p. 338).

## Other numbers

- Table 3 (p. 335), percent a year, for the two countries used. Sweden: 13.5 due to the SAD variable, -6.9 due to the fall dummy, 17.1 in all. Australia: 5.7, 0.5 and 8.8. The other rows are not copied; there is no pooled row.
- Tables 4B and 4C (p. 337), coefficients in percent a day, robust t in brackets. Sweden: SAD 0.028 (1.97), fall -0.113 (-2.00). Australia: SAD 0.029 (0.89), fall 0.007 (0.22).
- The long-short strategy against the effect earns -15.9 percent a year (p. 338), the mirror image of T6, so it is not a claim of its own.
- Other pairs (footnote 16, pp. 338-339), in words only: gains over the neutral mix for Australia with every northern index, and for New Zealand with every northern market except the United States; mixed results for South Africa.
- Risk: the paper says volatility differs little between the two halves of the year (pp. 338-339).
- Trading costs: ignored (footnote 15, p. 338).
- Arithmetic: 21.1 - 13.2 = 7.9, 13.2 - 5.2 = 8.0 and 21.1 - 5.2 = 15.9 all hold. The neutral 13.2 is not quite the average of 17.1 and 8.8 from Table 3, which is 12.95. The likely reason is the period: the three strategy numbers share one, while Table 3 takes each index over its own.

## Settled by the lead (2027-01-02)

Decided after my reading and before any run on real data.

1. **Strategy: kept.** The case builds the pair Sweden and Australia at monthly steps, with the moves at the month end nearest to each equinox. Reason: it is the strategy the paper itself reports. The order of a main table decides only where a paper reports several, and a strategy the paper does not report is never built. Closes A1 and A2.
2. **Measure: `timing`, no longer `alpha`.** Reason: what is judged follows the paper's own comparison, and the paper compares with constant weights in the same two markets. The benchmark stays one half in each country; the loader accepts it together with `timing`. With `timing` the engine takes off the average weights of the paper's own years, which are one half each, so the neutral mix has constant weights. Closes A5 and A6.
3. **Names: `country_Sweden` and `country_Austrlia`.** Reason: these are the public file's own names. The second is shortened that way in the file and is not a slip here.
4. **Years: 1983 to 2000.** Reason: a year is whole when the paper's data cover all its months, and December 2001 is not covered to its end. Closes A3.
5. **Primary claim: T1, `different`, `other_series`.** Reason: the other series is the larger difference. The note also names the later moves. The word `finer_data` now covers daily data in a paper where the project has monthly data, but it is not the word used here.
6. **Currency and dividends: still open.** A4 settles only which series is used, not what the paper did. The project's data notes will say which currency the country series are in and whether they hold dividends, and the site will state the difference from the paper.

## Settled after the breaker's first stage (2027-01-02)

Decided by the lead on the findings in `review.md`. No rule and no field changed.

1. **Months: kept.** Where the paper works by calendar month (pp. 327-332) it counts September in the north and March in the south as the first month of autumn, which would allow another reading. The strategy itself is stated with the equinoxes, so the dated reading and the project's rule of the nearest month end decide. The reason of A1 now says so. The breaker noted, from a rough reading by eye of the paper's monthly figures, that the case's months look better in the paper's own years than the other reading does. This played no part in the choice, which follows the project's general rule and was made before.
2. **Currency: A4 reworded.** The paper names no currency. What it says about days when an exchange is closed (footnote 7, pp. 326-327), and the indices it names (Table 1, p. 327), support each index in its own currency, which is an inference. The project's series are in US dollars, and `other_series` stands. The public country file holds tables in local money as well; version 1 uses the dollar series the project's registry offers.
3. **Dividends: A7 added, closed on the paper's side.** The paper says in three places that its indices leave out dividends: the text on p. 327, the note to Table 2 (p. 328) and the notes to Tables 4A to 4C (pp. 336-337). Whether the project's `country_` series include dividends is a matter for the project's data notes, and the site states the difference from the paper.
4. **Period of the printed numbers.** T2, T3 and T4 share one period, since T3 is the mean of T2 and T4 within rounding. The note of T3 now says so, and the sentence under "Other numbers" that called the gap to Table 3 unexplained is corrected.
5. **The word for why T1 is different: no change.**
6. **Fields and rules against the paper: no change,** except that the source of R3 now also names footnotes 9 (p. 333) and 15 (p. 338).

The breaker's three strict choices in its tests are accepted: weights are exactly 0 and 1; a row counts by its month whatever its day; both ends of the sample are fixed by tests.

## Where the instructions failed

These points describe the brief as I first read it. The lead has since reworded the rules on the first four.

- **"Which version is built"** assumes that the main table lists versions of a strategy. Here it lists regression results, and the strategy is an example in the text. See above for what I did.
- **The four words for `why_different`** have none for data that are too coarse at the monthly level: `finer_data` is defined as finer than daily closes. I used `other_series`, which is also true, and named the dates in the note.
- **How it is judged.** The sentence on `alpha` speaks of a strategy always invested in several assets. This one is always invested, but in one of two at a time. I read it as covered, as in `toy_stock_bond`. For this paper `timing` would be closer to the printed number.
- **Whole years.** The data stop on December 18, 2001. The brief does not say whether such a year is whole. I read it strictly and ended in 2000.
- **Claims per country.** The role page asks for slopes where the evidence is a regression, the brief asks for pooled rows at most, and there are none. I put the two countries' figures under "Other numbers".

## Settled after the breaker's second stage (2027-01-02)

The breaker accepted the code. The lead's decisions on its findings, by their labels:

- S1, S2 and S3 (the year of publication, years after the paper's sample, and very short tables were not tested): closed by the breaker's three new tests, which stand.
- S4 (the battery alone stops few wrong versions of this case): noted for the project's battery. The case's own tests catch every wrong version tried.
- S5: the average weights are exactly one half each only if the returns cover every month of the sample. The engine refuses a gap inside the data but not a late start. At the check run the lead checks that the record shows 216 months in the sample and 216 covered.
- S6: the breaker found that the project's `country_` series are offered as returns over the US bill rate. In the measure judged this cancels, because the strategy and the half-and-half portfolio are both fully invested. The levels are another matter: the strategy's and the benchmark's own returns, where the site shows them, would be returns over US bills and must be labelled so. The lead confirms this against the loader before the first run, and the data notes say what the series are.
