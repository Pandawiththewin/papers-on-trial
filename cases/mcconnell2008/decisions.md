# Decisions: mcconnell2008

**What had been read at the start.** The brief for market papers, `docs/roles/reader.md`, most of `docs/writing-a-case.md` (the parts on files, market cases and commands), `pot/market/spec.py`, `engine.py` and `api.py`, `protocol/market_rules.yaml`, and the three files and the code of `cases/toy_turn_of_month`. That toy case, which is made up, has the same four days as this paper; the rules here were taken from the paper's pages, not from it. By mistake `git log` was run once, before the brief that forbids it had been read: it showed the titles of five commits, which name two other papers (asness2012 and lucca2015) and none of their rules except that the first builds an unlevered portfolio. Nothing else about this paper was opened.

**Page numbers.** The pages are cited by their printed numbers, 49 to 64. Page n of the file is printed page n + 48. The file is a scan, so every number was taken from the picture of the page.

## Choices, in order

1. **The strategy (R4, R5, A3).** The paper compares average daily returns and never forms a portfolio. The strategy written here is the project's translation (see "Settled by the lead"): in the market on the four days, in Treasury bills on all others. The paper describes that very rule as an earlier study's (Hensel and Ziemba, with the S&P 500, p. 49), and a like one with a stock fund and a money market fund (Kunkel and Compton, pp. 49-50).
2. **The four days (R3, A2).** Day -1 to Day +3, as the paper decides on p. 50, though it remarks there that the effect could be said to begin on Day -2. Day -1 is the last trading day of the old month (p. 51).
3. **The index (R1, A1).** Value-weighted and equal-weighted stand side by side in Table 1 (p. 51). The value-weighted panels come first, and only they can be built.
4. **The years (R7).** The abstract (p. 49) and panel C of Table 1 (p. 51) put the main result in 1926-2005. Panel A, 1987-2005, comes first in the table, but it is a part of that period. The fields are 1926 and 2005. The project's daily series begins in July 1926, so the first half-year is missing. There is no start-up window. In the paper the first month with a position is January 1926. In the project's data it is July 1926: the first date has no weight from a day before, so the first held return is that of the second trading day, and the first whole month in the engine's monthly table is August 1926.
5. **What is judged.** `timing`, by the lead's rule for a strategy that is in or out of one market by the calendar. It is also nearest to the paper's own statistic, which sets the days held against the other days.
6. **The other days (A4).** On p. 51 the text says all other days, and the notes to Table 1 say Days -10 to -2 and +4 to +10. The notes are followed for what the printed numbers hold. The strategy is in bills on every day outside the four.
7. **The primary claim.** The difference in panel C of Table 1. It is `different`, with the word `other_statistic`, because the paper prints no return per month or year for being in the market on these days only. The format has no unit for a daily return. `slope` was used, because a difference of two means is the slope on a dummy for the four days, a model the paper itself writes down on p. 52 (there for a GARCH test).
8. **Which claims were copied.** The value-weighted index for the three periods, with the two sides; the halves of the later years; the years with fund-flow data; the equal-weighted index, differences only; the eight panels of Table 2, differences only; the pooled row of Table 4. That is 24.

## Settled by the lead (2027-01-02)

Decided before any run on real data.

1. **Strategy. Closes A2, A3 and A4.** The market on the last trading day of a month and the first three of the next, bills on every other day, the mid-month days included. This is the project's translation, not the paper's strategy. The rule behind it: when a paper reports no strategy but compares average returns on certain days or months with the others, the case holds the market on those and bills on all others. Reason: it turns the paper's comparison into positions and adds nothing else.
2. **Measure.** `judged: timing` against `mkt`. Reason: the paper compares the four days with the other days of the same market.
3. **Years. Closes A6.** 1926 to 2005, published 2008. The public daily series begins in July 1926. Six months missing out of eighty years still count as whole under the project's coverage rule. The first day held is the first of the four days that exists in the data. In the engine the very first date of the series cannot be held, because its weight would have to be set a day before (choice 4).
4. **Counting days.** Among the trading days present in the data, Saturdays included in the years when the exchange traded on them. Reason: these were trading days. The paper counts trading days and says nothing about Saturdays, so it does not contradict this.
5. **Primary claim.** T1 stays, `different`, with `other_statistic`. Its note now says that the paper's returns have no bill rate taken off while the project's series is a return over the bill rate. The marks and units of the other claims stand.
6. **Value-weighted. Closes A1.** It comes first in the table, and it is the series the project has.

A5, whether the paper's index includes dividends, was left open here. It is closed in the next part, number 8.

## Settled after the breaker's first stage (2027-01-02)

Decided before any run on real data. The numbers are those of the findings in `review.md`.

1. **A primary claim that cannot be compared.** T1 is marked `different` from what the case builds, so it cannot be compared with the project's number. The case does not change. The project's rule for such claims, fixed before any real run, applies. The check run is still made once. It records the project's own number for the paper's own years, with the words "not comparable" and the reason. The sealed run may follow, because the claims file said so in advance. The site says that the number was not checked against the paper's own number, and why.
2. **The rows of R5.** R5 named its days by their returns, while a weight sits on a row and earns the return of the next row. It now also says that the weight is 0 on the rows of Day +3 to Day -3. R4 has the rows of Day -2 to Day +2, so every row falls under exactly one of the two rules.
3. **The calendar.** R6 now says that the calendar is taken as known in advance. There is an exception. When the market is closed at short notice on what would have been the last trading day of a month, the weight on the row before the new last day rests on something nobody knew that day. This is one day's return in a handful of months over eighty years, and the paper's own count of days moves the same way.
4. **The first day held.** The wording of R6 is corrected. The engine cannot hold the first date of the data, so the first return the strategy can earn is that of the second date.
5. **The month of Day -1.** R8 and "Engine gaps" said that the last trading day of a month is counted with the month that follows it. The paper does not say that, and the statement is taken out. The paper's own unit is one change of month with the trading days around it. No weight depends on this.
6. **The note of T1.** It now names all three reasons why the number differs from what the case builds: `other_statistic` first, then `other_years` and `other_series`.
7. **A last month that ends a day or two early.** The project's tolerance for this stays, and the case does not change. Two checks on dates are listed under "Checks on dates before the first run".
8. **Dividends. Closes A5.** The paper cannot settle whether its index includes them. The point does not touch the weights, because no return enters them, and it moves both averages about equally.

## Checks on dates before the first run (dates only, no returns; the lead makes them)

- (a) The daily series has a row for each Saturday session in the years when the exchange traded on Saturdays. The lead's fourth decision under "Settled by the lead (2027-01-02)" rests on it.
- (b) For each run, the daily file holds days after the last day of the run's last month, so that the last trading day of that month is certain.

## Series in the paper

- **US stock market, value-weighted and equal-weighted.** Daily returns of the CRSP market indices, January 1926 to December 2005 (pp. 49-51). Which exchanges they cover and whether dividends are included is not said (A5). No bill rate is taken off.
- **Groups of US stocks.** Value-weighted indices of the largest and the smallest tenth by market value (p. 53); value- and equal-weighted portfolios of stocks above 5 dollars and of the rest, sorted by the price on 31 December of each year (p. 54).
- **34 other countries.** Daily market indices from Thomson Datastream, each from its first available date to 31 January 2006; a country needed a reliable daily index no later than 1 January 1990 (p. 56). The currency and dividends are not stated. Bangladesh, Jordan, Nigeria and India were left out for poor data (p. 63, note 6).
- **Bills and bonds.** Daily returns of a 90-day bill (1954-2005) and a 10-year bond (1962-2005), worked out from Federal Reserve data, and two Lehman Brothers corporate bond indices from Datastream (1989-2005 and 1998-2005) (p. 60). They are tests of an explanation and not part of the strategy.
- **Trading volume and fund flows.** NYSE daily volume from CRSP, and daily flows of equity funds from TrimTabs, February 1998 to December 2005 (p. 61). Also not part of the strategy.
- **Event list.** None. The dates follow from the trading calendar, and no date is left out.

## What daily or monthly data can build

- **Can be built:** the value-weighted rule in all three periods of Table 1 (except January to June 1926), and the splits of the value-weighted index by turn of the year and of the quarter (Table 2, panels E to H).
- **Cannot be built:** everything equal-weighted, the groups by size and price, and the other countries one by one, because the project has no such daily series. `mkt_developed`, daily from July 1990, is not the paper's pool of 34 countries.
- **Built:** the value-weighted rule for 1926-2005, Table 1, panel C.

## Engine gaps

None at the heart of the strategy. Three small differences:

- **The statistic.** The paper's number is a difference of mean daily returns. The engine gives returns per calendar month of a strategy. They can be linked by arithmetic but not compared directly. If a month has N trading days of which a share p = 4/N is held, the timing return per month is about N x p x (1 - p) times the difference of the two means, when the means cover all days of the month. This formula is the reader's and not in the paper.
- **The month a turn belongs to.** The paper's own unit is one change of month with the trading days around it. The engine's monthly table puts Day -1 in the old month and Days +1 to +3 in the new one. This does not change the average, but the single months differ. No weight depends on this.
- **Bill rate.** The paper's returns are not reduced by the bill rate, the engine's are. Over a single day this is very small.

## Data needed

- `mkt`, daily: the value-weighted return of all US stocks less the Treasury bill rate. The paper: CRSP value-weighted market index, daily.
- The dates of the trading days. They come with `mkt`. Until 1952 the New York exchange also traded on many Saturdays (from memory, not from the paper), and the count of days needs them in the series.

The bill rate is not listed as a series, because `mkt` is already less the bill rate and the code does not use it.

## Counts in the paper

- Four days in the turn of the month and 16 other trading days (pp. 51 and 62). The 16 are Days -10 to -2 (nine) and +4 to +10 (seven).
- 228 months in the sample of the outlier test (p. 63, note 1). That is the number of months in January 1987 to December 2005. The text the note belongs to speaks of 1926-2005 (p. 52), which has 960 months. The note deletes 20 observations, called 1 percent in the text. 1 percent of two averages for each of 960 months is about 19, and for 228 months it is about 5. So the deletion fits the long period and the count of 228 does not.
- The shares of months with a positive difference in 1987-2005, 61 and 75 percent, come with z-statistics of 3.18 and 7.55 (p. 52). 138 and 171 months of 228 give exactly these. So each month is one observation there, which suggests that the t-statistics also come from one average per month. The paper does not say so outright.
- No count of trading days or stocks is printed.
- 34 other countries (p. 56); with the US, 35 (p. 49).

## Other numbers

- **Day by day.** Tables 1 to 5 give the mean for each of the four days, with t-statistics (pp. 51, 54-55, 57-60). Figures 1 and 2 show Days -10 to +10 (pp. 50, 53). For the value-weighted index in 1926-2005: 0.18, 0.12, 0.17 and 0.18 percent on Days -1, +1, +2 and +3 (p. 51).
- **Share of positive months, value-weighted, 1926-2005:** 68 percent for the four days, 56 percent for the other days, 62 percent for the difference (p. 51).
- **Without extreme observations, 1926-2005:** value-weighted 0.16 against 0.01 percent a day, equal-weighted 0.22 against 0.05 (p. 52).
- **GARCH(1,1) likelihood ratios:** 1,729.854 value-weighted and 155.4726 equal-weighted (p. 52).
- **Risk.** Average standard deviation of daily returns, value-weighted: 0.98 percent in the four days and 1.02 percent on other days (p. 56).
- **Equal-weighted sides and splits:** Table 1, panels D to F (p. 51), and Table 3 (p. 55).
- **Single countries:** Table 4 (pp. 57-59).
- **Bills and bonds:** Table 5 (p. 60).
- **Earlier studies, not this paper's results.** For the four days, a cumulative 0.473 percent in the Dow Jones average against 0.349 percent for the whole month, 1897-1986 (p. 49). A switching strategy ahead of buy-and-hold by 0.63 percentage points a year with the S&P 500 in 1928-93 (p. 49), and by 2.1 with a stock fund (p. 50). These are the only yearly returns of a switching strategy in the paper. They belong to other authors and other series, so they are not claims.
- **Trading costs:** the paper does not discuss them.

## Where the paper contradicts itself

- The equal-weighted difference for 1926-2005 is 0.18 in Table 1 (p. 51) and 0.16 in the text on p. 61. The table is followed.
- The 228 months of note 1, described above.
- A country had to have a daily index by 1 January 1990 (p. 56), yet Indonesia begins in April 1990 (p. 58).
- On pp. 56 and 60 two more countries are said to have a t-statistic above 1.50. Table 4 shows one between 1.50 and 1.95, Taiwan with 1.59 (p. 59); the next is France with 1.46 (p. 57). This does not touch the strategy.

## Where the instructions failed

- **No unit for a return per day.** `unit` allows a month, a year or a slope. The brief asks for a return per event "as a decimal, with its kind" but does not say which unit to enter. `slope` was used for all claims, those of the single sides included, with the kind in `note`.
- **The primary claim** is defined as a number per month or year for the judged measure. Where the paper has none, the brief gives the mark but not which other number to take. The nearest was taken: the difference between the days held and the other days.
- **`evidence`** has no word for a comparison of averages by calendar day. `event_study` is the nearest.
- **A paper without a strategy.** The role page assumes that the paper forms a portfolio. Here the position on the other days had to be supplied (A3).
- **Reading the file.** As the role page says, a request for a range of pages fails on this computer, and a request for the whole file works, also for this scan.

## Settled after the breaker's second stage (2027-01-02)

The breaker accepted the code, which needs no change. The lead's decisions on its findings, by their numbers:

1. A primary claim that cannot be compared. The breaker read in the engine that such a check run would not let the sealed run follow. The project's rule for these claims (the first decision after the first stage) comes into the engine with the last rules before the freeze, with tests of its own, so nothing changes in this case. The lead confirms it on made-up data before the first real run.
2. Eleven wrong versions had slipped past the tests. The breaker's new tests catch ten and stand. The eleventh gives the last row of the data a weight, which the engine never uses.
3. The average position. What is judged takes off what the strategy's average position alone earns, and that average is fixed from the paper's own years. Those include the years of Saturday trading, when a month had more trading days and four days were a smaller share of it. After publication the strategy's position is therefore slightly above that average. By the breaker's arithmetic on a made-up calendar with an assumed premium this credits the strategy less than 0.1 percent a year. No change: the rule for what is judged is the same for every paper, and the site's note on this paper says it.
4. The two checks on dates listed after the first stage stay on the lead's list and are made before the first run.
