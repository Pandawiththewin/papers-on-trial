# Decisions: lucca2015, reader a

**What I had read when I began.** The instructions (`docs/roles/reader.md`), `docs/writing-a-case.md`, `paper.yaml`, the code under `pot/market/`, parts of `pot/trial/` and `pot/stats/windows.py`, `protocol/market_rules.yaml`, and the made-up cases `toy_turn_of_month`, `toy_stock_bond` and `toy_trend`. I then read the paper once, whole.

**What else I came to see.** In my first command, before I had read the role page, I listed the titles of the last three commits. The page forbids looking at the history. The titles spoke of the librarian's copies and the owner's list, not of any paper's rules. I also saw the names of the folders under `cases/`. I had met this paper before, as any model has; every number here is from this copy.

**Page numbers.** The cited numbers are the printed ones. Printed page n is page n + 2 of the file: the cover and the abstract page have no number. The printed pages run from 1 to 61.

## Choices, in order

These are the choices of the first reading, as I made them. The lead later changed numbers 3, 4, 6, 10 and 13: see "Settled by the lead (2027-01-02)".

1. **Which strategy.** My brief named the paper but no strategy. I took the one of the abstract and of the main table: hold the S&P 500 in the window before scheduled FOMC announcements and cash otherwise (pp. 8-9).
2. **Which window the fields build (A1).** The main window, 2 pm to 2 pm, cannot be built from daily closes. I kept it as rule R6 and built the close-to-close version, which the paper reports itself (p. 9; p. 37, Table 2, column 4).
3. **Which sample (A2).** September 1994 to March 2011, so the fields say 1994 and 2011. It is the sample of Table 2 (p. 37). For 1980 to 2011 and 1960 to 2011 the paper joins closes before 1994 to 2 pm prices afterwards (p. 39), so no daily version of those samples exists for the S&P 500.
4. **Which return is judged (A3).** `excess`. The paper states the yearly excess return and the Sharpe ratio of holding the index in the window and cash otherwise (pp. 8-9). Its regression with a constant asks another question, the difference from other days. `timing` comes near to that, but is not equal to it. With `excess`, a strategy that is in the market on few days still collects the ordinary market return of those days. The paper puts that at 0.009 percent a day against 0.338 on announcement days (p. 36), so the choice matters little in the paper's own years.
5. **Benchmark.** The same index, held all the time. The paper compares event days with all other days of the same index. With `excess` the benchmark does not enter the judged return.
6. **The name `spx`.** The paper uses both the S&P 500 (main text) and the CRSP market (p. 58). They are two indexes with two sets of numbers, so I did not call the S&P 500 `mkt`. If the lead maps the series to a whole-market return, claim T16 is the number to compare with, not T1.
7. **`rf` is not declared.** The strategy does not read it: the position depends on dates only, and the traded series is already in excess of it.
8. **Publication year.** 2015, the year of the journal article in `paper.yaml`. This copy is dated September 2011, revised August 2013, so the finding was public long before. With 2015 the engine treats 2012 to 2015 as the gap.
9. **Two-day meetings (A4).** The last day. Table B.1 (p. 56) gives one date and one time of announcement per meeting. For years before 1994 this is my inference from p. 6.
10. **The meetings of February to August 1994 (A5).** Left out, as the "e" marks in Table B.1 say (p. 56).
11. **Later years (A6, A7, A9).** The paper gives no rule for releases at other times, for cancelled meetings or for closed days. I took the simplest readings.
12. **Log returns (A8).** The engine uses plain returns.
13. **Primary claim.** T1, the yearly return of the close-to-close version on the S&P 500. The reason is under "What daily or monthly data can build".
14. **`evidence: portfolio`.** The paper's method is a regression on a dummy variable, which could also be called an event study. But it prints the yearly return of the strategy, which can be compared in size. The other two words would lead to a comparison of sign and t-statistic only.

## Settled by the lead (2027-01-02)

These decisions were made before any run on real data. Where they differ from a choice in the list above, they replace it.

1. **Series: `mkt`, not `spx`.** The case trades the value-weighted return of all US stocks over the bill rate, daily, from a public file, and is compared with the same series. The project has no free S&P 500 series with dividends, and the paper prints the close-to-close result for the CRSP value-weighted market too (p. 58). `rf` is not declared, because the rule reads only dates. Replaces choice 6.
2. **Measure: `timing`.** All market papers that are in or out of one market get the same measure: what the strategy earns beyond what its average exposure alone would have earned. Here the difference from `excess` is small, because the strategy is in the market on about 8 of 252 days. From the yearly figures on p. 58 (2.90 percent on event days, 2.34 on the others) I put it at about 0.2 percent a year. Replaces choice 4 and closes A3.
3. **Primary claim: T16.** It is the paper's close-to-close return on the index that the case trades. It is marked `close`, because it is a plain average return and not a timing return, because the paper adds up log returns, and because the years differ. T1 and the other S&P 500 claims stay as secondary claims. Replaces choice 13.
4. **Own years: 1995 to 2010, publication year 2015.** The fields hold whole years, so only the years that lie wholly inside the paper's main sample count as its own. The year is that of the journal article on the project's list, although the copy read is the working paper. Replaces the years in choice 3, confirms choice 8 and closes A2.
5. **Events.** `fomc` is a public list of the scheduled meetings with one date each, the day of the statement, which is the last day of a meeting of two days. The dates were known in advance. Unscheduled meetings are in a separate list that the case does not use. A date that the paper drops is dropped by the code, by a rule. Inside 1995 to 2010 that is March 26, 1996 only (R5). The earlier dropped dates are kept under "Series in the paper" for the record. After March 2011 every scheduled statement day that was known at the close before it is used. A meeting called off before its day is not in the list. Closes A4, A5, A6 and A9, and the part of A7 about cancelled meetings. Replaces choice 10: the five early meetings of 1994 are not dropped by the code, but they lie before the years that count.
6. **Closed days.** No position when the statement day is not a trading day (R8). Closes the rest of A7.
7. **Returns.** Plain returns, as the engine computes them. The note on the size of the difference stays under "Engine gaps". Closes A8.

A1, the close-to-close window, is confirmed by decisions 1 and 3. No open point is left.

## Settled after the breaker's first stage (2027-01-02)

The lead's decisions on the breaker's findings, by the numbers of the findings in `review.md`. They were made before any run on real data. All of the breaker's tests stand as written, the boundary test of point 2 and the test with the unscheduled list included.

1. **The list of meetings.** No rule changes. The list is checked on dates before the first run: see "Checks on dates before the first run" below.
2. **A meeting made known on day t itself.** R4 gets one sentence: such a meeting counts as known at the close of day t. This is the engine's convention, and one test fixes it.
3. **The primary claim.** It stays as it is. What a perfect rebuild would come to is under "What to expect, written before any run" below.
4. **A statement on a day when the market is closed.** The rule stays "no position". The breaker's view is that the caption of the paper's main table (p. 37) would support moving the position to the next trading day. If check (b) below finds such a day, the lead looks at this again before the case is frozen.
5. **The engine's helper.** R8 gets a warning. The helper that counts days to an event moves on to the next trading day when the statement day is closed, so used as it is it breaks R8 and R5. The code must handle a closed statement day itself.
6. **Dropped dates before the years that count.** No change.
7. **Claims on another index.** T1, T9 and T10 are on the S&P 500, not on the index that the case trades. They are now marked `different` instead of `close`, and each note begins with `why_different: other_series` and the name of the index.

### Checks on dates before the first run (dates only, no returns; the lead makes them)

- (a) From 1 September 1994 to 31 March 2011 the public list equals the dates of the paper's own table of meetings (p. 56) plus 26 March 1996.
- (b) Every listed date from 1995 on is a trading day of the market series.
- (c) Every meeting was known earlier than the trading day before its date.
- (d) None of the unscheduled days the paper names (p. 6, footnote 8) is in the list. The count of dates in each year is listed: eight scheduled meetings a year are expected from 1981 on, and each year with another count is explained (a scheduled meeting that was called off, for one).
- (e) No date is listed twice.

### What to expect, written before any run

A perfect rebuild on the paper's years would come to about 94 percent of the primary claim, about 2.73 against 2.90 percent a year, because the measure judged takes off what the strategy's average exposure alone earns. This is the breaker's own arithmetic and not a claim of the paper. No check uses it.

## Series in the paper

- **`mkt`, the series the case trades.** In the paper: the value-weighted market portfolio of CRSP, daily, close to close, in logs, less the riskless rate (pp. 14-15; p. 58, Table B.3). The caption can be read as naming CRSP as the source of the market portfolios and Ken French's website as that of the size portfolios. The paper does not say outright that dividends are included.

- **The S&P 500, the paper's main index, no longer a series of the case.** Daily, daily, close to close, with dividends, in logs, less the riskless rate (p. 8; p. 37, Table 2, caption). Prices within the day come from Thomson Reuters TickHistory and Tickdata.com, dividends from Bloomberg (p. 7). The paper does not name a source for the daily closes of the S&P 500.
- **The riskless rate inside both.** The daily rate on a one-month Treasury bill, fixed at the beginning of each month, from Ken French's website (p. 7).
- **`fomc`.** The scheduled meetings of the Federal Open Market Committee, one date each, the day of the announcement.
  - Source: the calendar on the Federal Reserve Board's website (p. 4, footnote 4). Meetings held by telephone are always unscheduled. The few other unscheduled ones were told apart by whether the staff had prepared its "Greenbook" beforehand.
  - The dates and times from 1994 to March 2011 are printed in Table B.1 (p. 56). The dates before 1994 are not printed.
  - Left out by the paper from 1994 on (the code drops only the first): March 26, 1996, and the five meetings of 1994 before September (February 4, March 22, May 17, July 6, August 16).
  - Left out by the paper before 1994 (for the record, not in the code): December 17, 1968; September 18, 1979; October 6, 1979; December 18, 1990 (p. 5, footnote 5).
  - Not left out: July 1, 1998. It is missing only in the 2 pm version, for lack of prices within the day (p. 7, footnote 10). The close-to-close version has it.
  - Not left out: three meeting days after 1980 on which investors may have guessed the decision. The paper does not name them (p. 5).
  - Unscheduled meetings since 1994, never events: April 18, 1994; October 15, 1998; January 3, 2001; September 17, 2001; January 21, 2008; October 7, 2008. The same footnote names statements about liquidity on August 10 and 16, 2008 and May 9, 2010 (p. 6, footnote 8).
- **Not used in the spec, but in the claims.** The equal-weighted market portfolio of CRSP, daily, in excess of the riskless rate (pp. 14-15; pp. 58-59).

## What daily or monthly data can build

Monthly data can build nothing of this paper. Daily closes can build these reported versions:

| Version | Sample | Claims |
|---|---|---|
| S&P 500, close to close on the announcement day | September 1994 to March 2011 | T1 (return), T5 (difference) |
| S&P 500, close to close on the meeting day | 1960 to 1979 | T9, T13 |
| S&P 500, close to close on the meeting day | 1980 to 1993 | T10, T14 |
| CRSP value-weighted market, close to close | September 1994 to March 2011 | T16, T18 |
| CRSP value-weighted market, close to close | 1980 to March 2011 | T17, T19 |
| CRSP equal-weighted market, close to close | both | T20, T21 |

The ten size portfolios, the 49 industries (pp. 58-61) and the foreign indexes (p. 41) are also close to close.

They cannot build T2, T3, T4, T6 and T7, which need a price at 2 pm, nor T8, T11, T12 and T15, which join the two kinds of window.

**Primary: T16**, by the lead's decision: the paper's daily version of its strategy, in its main sample, on the index that the case trades. My first choice was T1, the same on the S&P 500, for which the project has no free series.

What the daily version loses: the afternoon before the announcement day is not held, and the two hours after the release are. The paper finds the return of those two hours to be about zero on average (Table 2, column 3, p. 37). So the post-publication test will be a test of announcement-day returns, and not strictly of the drift before the news.

## Engine gaps

1. **Prices within the day.** The paper holds from 2 pm to 2 pm. The engine knows only whole days. The fields build close to close. This matters a great deal: it is a different window, with a yearly return of 2.70 instead of 3.89 percent in the paper's own sample (p. 37).
2. **The sample begins and ends inside a year.** The fields hold whole years, 1995 to 2010. The paper's sample also has September to December 1994 and January to March 2011, with 3 and 2 meetings. Of its 132 meetings 127 are in the years of the fields. Small.
3. **Log returns.** The paper adds up log returns and the engine plain ones. From the standard deviation of 1.144 percent of the S&P 500 (p. 36), the plain mean should be higher by about 0.007 percent per meeting, or 0.05 percent a year. Small.
4. **No unit for a return per event.** The paper's first number is an average per window. The format knows a return per month, per year, and a slope. I entered the yearly figures as returns and the averages per window as slopes.
5. **The t-statistic is of another kind.** The paper's is over meetings or days, the engine's over months, including months without a meeting. They need not be equal.
6. **An event list cannot say that a meeting was cancelled.** It has a date and the day it became known, and no day on which it was called off. A meeting called off after it was announced can only be kept, or removed with hindsight. It also has no time of day. The public list solves this by leaving such meetings out.
7. **A date on a closed day.** The helpers in `pot.market.api` move such an event to the next trading day. R8 says no position. The code must check that the date is in the calendar. It matters only if the list holds such a date.

## Data needed

- `mkt`: the daily return of all US stocks weighted by value, with dividends, less the one-month Treasury bill rate.
- `fomc`: the dates of all scheduled FOMC meetings, the day of the statement of each, with the day on which each became known. March 26, 1996 stays in the list, and the code drops it (R5).

## Counts in the paper

Scheduled meetings (event days):

- September 1994 to March 2011: 131 with 2 pm prices, 132 with closes (p. 37, Table 2; p. 36, Table 1). Table B.1 (p. 56) without its "e" marks gives 132: 3 in 1994, 7 in 1996, 2 in 2011, and 8 in each of the 15 other years.
- 1960 to March 2011: 524. 1960 to 1979: 280. 1980 to 1993: 113. 1980 to March 2011: 244 (p. 39, Table 4). 280 + 113 + 131 = 524, so the five early meetings of 1994 are not in the longer samples either.
- Size of the yearly schedule: up to 18 in the 1960s, up to 14 in the 1970s, and 8 in every year from 1981 (p. 6). Figure B.1 (p. 52) seems to show 11 in 1980. That would give 11 + 13 x 8 - 1 = 114 for 1980 to 1993, one more than the 113 in the table. I cannot explain the difference.

Days in the regressions:

- September 1994 to March 2011: 4,141 with 2 pm prices and 4,175 with closes (p. 37). Other days: 4,010 and 4,043 (p. 36).
- 1960 to 2011: 12,854. 1960 to 1979: 5,012. 1980 to 1993: 3,539. 1980 to 2011: 7,842 (p. 39). The last is 162 more than 3,539 + 4,141, so most days of January to August 1994 seem to be in the sample, without the five meetings.

Other: 98 of the 131 returns from 2 pm to 2 pm are positive and 33 negative (p. 9).

## Other numbers

- **Sharpe ratios per year** are in the notes of the claims. The paper works them out as the square root of 8 times the ratio per meeting (p. 9, footnote 12). For the whole sample from 1960 it has more than 8 meetings a year, and does not say whether it changes the factor.
- **Mean and spread per event, S&P 500** (p. 36, Table 1, percent): close to close from September 1994, mean 0.338, standard deviation 1.144, highest 5.006, lowest -2.571. 2 pm to 2 pm: 0.488, 1.215, 9.531, -2.927. Joined series from 1980: 0.366, 1.124, 9.531, -2.927.
- **Other days of the year, yearly excess return** (percent): 0.88 with 2 pm prices, 2.08 with closes (p. 37). In Table 4 (p. 39): 2.27, 1.45, 4.98 and 2.80 for the four samples in the order of the table.
- **After the release**, 2 pm to the close of the announcement day: 0.002 percent, standard error 0.09 (p. 37).
- **Without the highest and lowest 1 percent** (p. 38; p. 57): 0.445 percent per window from 1994 and 0.34 from 1980.
- **Days around the meeting** (p. 40, Table 5): the sums over the five days before and the five days after are not different from zero.
- **Foreign indexes**, close to close, without dividends, in local currency and not in excess of a riskless rate; differences per event day in percent (p. 41, Table 6). From September 1994: DAX 0.43, FTSE 100 0.34, CAC 40 0.52, IBEX 0.48, SMI 0.29, TSX 0.21, NIKKEI 0.03. Longer samples with different first years: 0.16, 0.21, 0.38, 0.38, 0.20, 0.14, 0.03.
- **Size and industry portfolios** (pp. 58-61, Tables B.3 to B.6): ten size groups and 49 industries, in both samples. Not copied, because they are parts of the market and not the market strategy.
- **Rolling estimates** (p. 47, Table 12), and regressions on market conditions, volume and the VIX (pp. 44-46). Not copied: they test what goes with the return, not the strategy itself.
- **Bootstrap tests** (pp. 48-51): the paper reports that chance or a search among announcements is very unlikely to explain the average.
- **Trading costs**: the paper gives no estimate of them.

## Where the paper disagrees with itself

- Footnote 14 (p. 10) speaks of four excluded days and then of five. Footnote 5 (p. 5) lists four, which I took.
- October 6, 1979, one of the four, was a Saturday, so it has no return of its own in any case.
- The introduction (p. 1) calls 20 basis points the average return for 1980 to 1993. In Table 4 (p. 39) and on p. 11 this is the difference from other days; the average itself is about 22.
- On p. 11 the average from 1980 is given as 36 basis points with a t-statistic of 4.86. On p. 49 this t-statistic belongs to the coefficient 0.355 of Table 4; the average is 0.366 (p. 36).
- The sample ends on March 30 in some captions (p. 37) and on March 31 in others (p. 38).
- The caption of Table 4 (p. 39) says closes are used "before 1994" and 2 pm prices from September 1994. It does not say which are used from January to August 1994.

## Where the instructions failed

- **"The project tells you which of the paper's strategies to write down."** My brief named none. I took the one in the abstract.
- **Where the files go.** The role page says `cases/<paper id>/`; the guide speaks of `readings/a/` in the pilot. I followed the role page.
- **Units.** A market paper about events reports returns per event. The page allows only per month and per year, and sends the rest to "Other numbers", which would have hidden the paper's headline figure. I used `slope`, because these figures are regression coefficients.
- **Slopes: decimal or as printed?** The page says both that a value is never a percent and that a slope is given as printed. The dependent variable is in percent. I wrote decimals and put the printed figure in the note.
- **"The return of the long-short portfolio and of each of its two sides."** There are no sides. I copied the strategy's return and, separately, the difference from other days, which is the nearest thing to a second side.
- **`matches_spec: exact`.** The page asks for the plain average return. A paper with log returns can then never be exact, although the portfolio is the same. I wrote `close`.
- **Months.** The page counts from the month in which a portfolio is formed. I counted trading days in the same way (R1).
- **Which `judged`?** Neither the page nor the guide says how to choose between `excess`, `timing` and `alpha`. The guide says only what each measures. The choice decides what the verdict means, so the project may want one written rule for all market papers. The lead has since announced one.
- **Publication year of a working paper.** The page does not say whether the year of the working paper or of the article counts when the copy read is the working paper.
- **Kinds of security.** The rule about ordinary common shares does not apply.
- **Meetings as data.** The page has no place for a rule about which events are dropped. The lead has settled it: a dropped date is a rule that the code applies (R5).

## Settled after the breaker's second stage (2027-01-02)

The breaker accepted the code, which needs no change. The lead's decisions on its findings, by their numbers:

1. When a meeting was known. The project's public list takes every scheduled meeting as known from 1 January of its year. That is an assumption of the project's data and not a record of the day each date was announced, so the code's check of what was known, though right, never decides anything on the real list. The paper treats the dates of scheduled meetings as known in advance. Check (c) above is therefore passed by construction, and is kept only as a guard against a change of the list.
2. The comparison of the real list with the paper's own table is check (a) above. It is made before the check run.
3. Six wrong versions had slipped past the tests; the breaker's five new tests catch them and stand. That includes the test on a date listed twice, and check (e) was added to the list above for it.
4. The battery lets most wrong versions of this case through, because no cut of the data can change a weight that is compared. Noted for the project's battery. The case's own tests catch every wrong version tried.
