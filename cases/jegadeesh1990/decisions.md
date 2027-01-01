# Decisions: Jegadeesh (1990), strategy S1

Narasimhan Jegadeesh, "Evidence of Predictable Behavior of Security Returns", *The Journal of Finance* 45(3), July 1990, pages 881 to 898. The copy is the published article, described in `paper.yaml`. Page numbers are the journal's.

This file holds results of the paper. It is not for the coder.

## What the readers had read

Two readers, a and b, read the same copy separately. Reader b then wrote these settled files, after the project had compared the two readings and decided the differences. The original readings are in `readings/a/` and `readings/b/`, as they were committed.

- **Both** worked from version 1 of the reader's instructions. Its example of a claim carried this paper's main figures (0.0199, t 12.5, 1934 to 1987) and a page. So the agreement of the two readers on the main number is weaker evidence than it looks. The number was checked against Table II again for this file.
- **Both** searched the web for the paper and saw short summaries of its abstract. Neither opened a replication.
- **Both** read engine code beyond the format files, to learn what the fields do.
- **Reader a** also read lines 78 to 135 of the project's design document.
- **Reader b** also opened the first part of `docs/data-notes.md`. It says that most signals of another replication project are equal-weighted, as in the original papers, and names a signal `STreversal`. It gives no recipe and no result for this paper.
- **For the settlement** reader b read version 2 of the instructions, `docs/writing-a-case.md`, the other reading, and the whole paper once more.

## How the two readings were settled

Both readers wrote down the same strategy. All machine fields were equal except the exchanges, the signal's name and the title. Of the numbers that both recorded, 52 pairs of value and t-statistic were identical and none differed.

| Difference | Reader a | Reader b | Settled |
|---|---|---|---|
| Exchanges | NYSE, AMEX, NASDAQ | NYSE, AMEX | NYSE, AMEX. To be confirmed from the data provider's documentation before the case is frozen (decision 3) |
| Kinds of security | every security in the rule, US common shares in the field | US common shares | US common shares, by a rule of the project (decision 4) |
| Signal name | `formation_month_return` | `return_previous_month` | a's. It cannot be taken as an invitation to shift |
| Title | with author, year and strategy | shorter | a's |
| Rules | 19, counted from the formation month | 9, counted from the holding month | a's R1 to R13, and a measurement rule from a's R14 |
| The paper's other tests and its trading cost | rules R15 to R19 | mostly in the other files | in this file |
| Open points on building the portfolio | A1 to A8, A11 | A1 to A9 | a's, with b's added options and reasons, and b's points on bid-ask prices and on weights within the month |
| Open points on the measurement | A9, A10 | A10 | in this file (decision 13) |
| Scope of `targets.yaml` | 63 claims | 76 claims | 13 claims, by version 2 of the instructions |
| Calendar splits and returns after costs | `close` | `no` | no longer claims |

**Changes to a's rules and open points, beyond the decisions above:**

- All months are now called t for the formation month, as version 2 asks. Reader a wrote m in the rules and used the paper's own count in the open points.
- R2 said that the paper leaves out no exchange and no share type. The paper is silent, which is less. The rule now says that it states no limit.
- R8 cited the table of results for which end is P1. It now cites the definition and the heading of the table.
- R14 begins "Measurement:" and no longer points to the splits.
- A4 and A7 gave results of the paper as reasons. Those are now in decisions 6 and 7 here.
- A5 said that two ways of cutting differ by a stock or two at each cut. Nothing supports that number, and tied returns could make it larger. It is gone.
- A8 now says that what the file's return contains is a fact about the data.
- Long quotations were put in our own words.

## Decisions

1. **Which strategy.** The project named the sort on last month's return. The paper calls it S1 (p. 888).
2. **Counting months.** The paper's month t is the month in which the portfolio is held. The spec counts from the month of formation, so the paper's t-1 is the spec's t (R4).
3. **Exchanges (A1).** Chosen: NYSE and AMEX. The paper names only the CRSP monthly returns file (p. 883) and speaks of transactions "on the stock exchanges" (p. 895). The market where NASDAQ stocks traded was not called an exchange then, which is general knowledge. No restriction to one exchange is announced. What the file held in 1987 is a fact about the data and is still to be confirmed. What in the paper could test it:
   - The 648 monthly regressions of 1929 to 1982 used over half a million observations (p. 887), somewhat more than 770 stocks a month on average. The stock-months that can enter equation (2) can be counted under each option. Such a stock needs returns at lags 1 to 12, 24 and 36, and later returns for its mean.
   - Leaving out stocks without a trade on the last trading day of a month removed 0.65 percent of the securities on average, in a check that begins in 1963 (p. 896, footnote 22). This share can be counted too.
   - The first full calendar year of the CRSP daily file is given as 1963 (p. 896, footnote 23).
   - The only exchange named anywhere is the NYSE, in the title of a study on trading costs (p. 898).

   Both readers thought this the point that matters most, above all for the years after publication, when NASDAQ holds many small stocks.

   **Looked up on 2027-01-01** by the lead, from documentation (`docs/data-notes.md`, "What the CRSP monthly file held in the late 1980s"). Two sources that were read say that AMEX monthly data begin in July 1962 and NASDAQ monthly data in December 1972, and that CRSP had two stock files, one for the New York and American exchanges and one for NASDAQ. CRSP's own guides of 1997, seen only as search excerpts, are reported to say the same and to date the first NASDAQ file to 1987. No manual from the 1980s was found. So NYSE and AMEX stays the choice: it is supported and not proven. A file with NYSE stocks alone is not ruled out, and that reading is declared here, before any result exists, as a check to run beside the main one. The counts listed above can be made on the real data, inside the wall, once the data are there.
4. **Kinds of security (A2).** The paper states no limit. The project's rule: where a paper does not restrict the kind of security, it is tested on ordinary common shares of US companies, because the kinds of security on the file have changed since and a rule about stocks is tested on stocks. Where a paper states its own restriction, the paper's is used. This is an open point and not an engine gap.
5. **Return and signal (R3 to R6, A3, A8 to A10).** The file's own return of the whole formation month, with no day or month skipped. No longer history is asked for, because S1 rests solely on the one-month lagged return (p. 888). Against that: the paper compares S0 and S1 stock by stock (Table IV, p. 893), which would be natural with one common sample. If there was one, stocks with less than three years of returns were left out. No limit on price, size or industry is mentioned. Stocks without a trade on the last day are left out only in the paper's later check (p. 896).
6. **Direction (A4).** P1 holds the lowest returns, because the order is ascending (p. 888). The results agree: the slope on last month's return is negative (Table I, p. 885), and under S1 P1 has a positive and P10 a negative abnormal return (Table II, pp. 890-891). So `sign: -1`.
7. **Months of the sample (A7).** Held from January 1934 to December 1987. The January shares of Table III under S1 (p. 892) are all possible with 54 Januaries and none with 53. For P1 minus P10 the shares are 464 of 648 months, 40 of 54 Januaries and 423 of 594 other months.
8. **Groups (R7, R8, A5).** Ten, cut over all ranked stocks (pp. 887-888). Ties follow the engine.
9. **Weights and holding (R9 to R11, A11).** Equal weights, formed anew every month, held for one month (p. 887).
10. **Missing and delisting returns (A6).** The paper says nothing. A stock is ranked without looking ahead and left out of the average if it has no return. This may matter for P1, where stocks that are about to leave the file gather.
11. **The strategy's return (R12).** P1 minus P10, per dollar on one side (p. 889).
12. **Primary claim.** T1: 0.0199 a month, t 12.55 (Table II, p. 891). It is `close`: the portfolio is the spec's, but the number is an intercept and not a mean. No number in the paper is exact.
13. **What the measurement leaves open.** None of this touches the portfolio, and the engine computes none of it.
    - The paper does not say which stocks the CRSP equal-weighted index covers, whether it includes dividends, or which CRSP series is the bill rate (p. 888). For a comparison by hand: the index with dividends over the spec's exchanges, and the one-month bill.
    - It does not say whether the t-statistic of P1 minus P10 comes from one regression of the difference. The intercept is the same as the difference of the two intercepts, and the bill rate cancels. The table agrees up to rounding (0.0096 plus 0.0102).
    - It does not say how the three size portfolios of equation (4) are weighted, or that they are groups one, three and five of Section I (pp. 886, 893). For a comparison by hand: equal weights.

## After the breaker's first stage (2027-01-01)

The breaker read the rules against the paper before any code was shown to it, and wrote its tests and findings (`review.md`, part "Stage one"). The lead settled its findings about the rules on the same day, before the breaker's second stage and before any result exists.

1. **Exchanges (A1, the breaker's F1).** The breaker points to two figures in the paper that lean to the New York Stock Exchange alone: the observations in the regressions of Section I (p. 887: over a half million, in 648 monthly regressions from January 1929 to December 1982, over the stocks that have all fourteen lagged returns) and the share of stocks without a trade on the last day of the month (p. 896, footnote 22). The lookup of decision 3 supports a file of two exchanges and does not prove it. The first figure can be set against the data without computing any return, so it decides. **Count, for each month t from January 1929 to December 1982, the stocks of the universe that have a return in month t and in each of the months t-1 to t-12, t-24 and t-36, and add the months up. Do this once for the New York Stock Exchange alone and once with the American Stock Exchange. The case runs on the New York Stock Exchange alone if its count reaches 500,000, and on the two exchanges if it does not.** The other universe is run beside the main one as a declared check. The reasoning: a writer with some 800 thousand observations would not say "over a half million", so the smallest universe that fits the sentence is the likelier sample. The count is made by the owner in the locked box, as a count and nothing else, after the project's rules are frozen and before this case is. Until then the fields hold the two exchanges.
2. **Which stocks are ranked (A3, F2).** The breaker reads pp. 888, 889, 893 and 896 as leaning to one shared sample for all of the paper's strategies, which would ask for a return in each of the months t to t-11, t-23 and t-35. Both readers chose "a return in month t is enough". The choice stands: nothing in the paper settles it, and the strategy as the paper defines it needs last month's return and nothing else. The shared sample is run beside the main one as a declared check.
3. **Wording of R8 (F5).** "By number" is gone from R8, and A5 now spells out how the engine cuts the groups.
4. **Kind of return (F3).** The paper prints only market-model abnormal returns, so T1 stays `close`. T1 is the number of this strategy (Table II, p. 891) and not the abstract's, which belongs to the regression strategy.
5. **A stock's last month (F4).** Whether the file's monthly return includes what a holder received when the stock left the exchange is on the project's list of checks on the data.

The two declared checks need a step the engine does not have yet: running a declared other reading beside the main one. The case is not frozen before that step exists.

## The paper's other tests of S1

- **Parts of the calendar.** Equation (3) is also fitted on January alone and on February to December alone (p. 888, Table II).
- **Size-based model.** The portfolio's return is regressed on the returns of a small-firm, a medium-firm and a large-firm quintile portfolio, equation (4) (p. 893, Table V).
- **Betas that change.** The market model is fitted in each of eighteen three-year periods and the abnormal returns are averaged. They are positive in every period (p. 895). Another procedure lets betas move with expected market returns and gives nearly the same results (p. 895, footnote 20).
- **Without the last trading day.** For 1963 to 1987 the signal leaves out the last trading day of the formation month, and stocks that did not trade on it are dropped (p. 896, Table VI).
- **Trading cost.** A purchase and a sale together are assumed to cost 0.5 percent. With about 91 percent of the holdings replaced each month, that is about 0.9 percent a month of the value of one side (p. 889).

## Engine gaps

1. **Abnormal or plain return.** The paper reports market-model intercepts; the engine takes the plain mean of P1 minus P10. They differ by the beta of P1 minus P10 times the mean return of the index above the bill rate. The paper gives neither, so the size is unknown. As an illustration, a beta of 0.2 moves the result by 0.2 percent a month for each 1 percent the index earns above bills. This matters most, because it keeps every claim from being exact.
2. **Signal without the last trading day.** It needs daily returns and a mark for days without a trade. The stock data for signals are monthly. The strategy does not need it, but it is the paper's own check for bias from bid and ask prices, and it lowers S1 from 0.0153 to 0.0108 a month. So it matters for judging the result.
3. **Other measurements.** The engine does not fit the size-based model or the market model in three-year periods. This matters only for comparing with T4 to T7.
4. **Standard errors.** The paper uses White (1980) for a regression intercept; the engine has its own plain and robust t-statistics for a mean. They should not be compared digit by digit.
5. **Cutting the groups.** The paper takes tenths of a ranking; the engine cuts at percentiles and puts ties in the lower group. Probably very small.

Today's data file may also differ from the version of 1987, because returns have been corrected since. That is a limit of the data, not of the engine.

## Data needed

No accounting data.

- For the strategy: the monthly return of each stock from the CRSP monthly returns file, from December 1933 on.
- For the universe: each stock's exchange and kind of share in each month.
- For the paper's measurement only: the CRSP equal-weighted index and the one-month Treasury bill rate from CRSP (p. 888). The value-weighted index gave similar results (footnote 16).
- For the size-based model only: market value of equity at the end of the month before (pp. 886, 893).
- For the check without the last trading day only: the CRSP daily returns file and Daily Master File, from 1963 (p. 896, footnotes 22 and 23).

## Other numbers

Abnormal returns are per month, with the t-statistic in brackets.

**S1 in parts of the calendar**

| | January | February to December | Source |
|---|---|---|---|
| P1-P10, market model, 1934-1987 | 0.0389 (5.23) | 0.0175 (11.60) | Table II, p. 891 |
| P1 | 0.0181 (3.86) | 0.0084 (9.48) | Table II, p. 890 |
| P10 | -0.0208 (-5.98) | -0.0091 (-10.64) | Table II, p. 891 |
| P1-P10, size-based model, 1934-1987 | 0.0181 (2.03) | 0.0175 (11.14) | Table V, p. 894 |
| P1 | 0.0032 (0.81) | 0.0080 (8.91) | Table V, p. 894 |
| P10 | -0.0149 (-3.49) | -0.0095 (-10.48) | Table V, p. 894 |
| P1-P10, market model, 1963-1987 | 0.0181 (1.85) | 0.0138 (6.84) | Table VI, Panel I, p. 897 |
| P1 | 0.0081 (1.37) | 0.0066 (5.69) | Table VI, Panel I, p. 897 |
| P10 | -0.0100 (-2.11) | -0.0072 (-5.98) | Table VI, Panel I, p. 897 |
| P1-P10, without the last trading day, 1963-1987 | 0.0144 (1.43) | 0.0092 (4.72) | Table VI, Panel II, p. 897 |
| P1 | 0.0072 (1.21) | 0.0036 (3.22) | Table VI, Panel II, p. 897 |
| P10 | -0.0072 (-1.35) | -0.0057 (-4.71) | Table VI, Panel II, p. 897 |

**The middle portfolios of S1** (Table II, pp. 890-891, market model, 1934-1987)

| | All months | January | February to December |
|---|---|---|---|
| P2 | 0.0042 (6.66) | 0.0085 (3.47) | 0.0039 (5.90) |
| P3 | 0.0020 (4.34) | 0.0051 (3.16) | 0.0019 (3.78) |
| P4 | 0.0014 (3.09) | 0.0040 (1.73) | 0.0014 (2.96) |
| P5 | 0.0013 (3.15) | 0.0012 (0.73) | 0.0015 (3.51) |
| P6 | 0.0003 (0.76) | -0.0005 (-0.27) | 0.0006 (1.48) |
| P7 | -0.0013 (-2.76) | -0.0029 (-1.28) | -0.0010 (-2.07) |
| P8 | -0.0019 (-3.60) | -0.0090 (-4.35) | -0.0012 (-2.25) |
| P9 | -0.0046 (-7.01) | -0.0132 (-4.35) | -0.0037 (-5.87) |

**Shares, test statistics and costs under S1**

| | All months | January | February to December | Source |
|---|---|---|---|---|
| Share of months with a positive abnormal return, P1-P10 | 0.716 | 0.741 | 0.712 | Table III, p. 892 |
| The same, P1 | 0.651 | 0.611 | 0.665 | Table III, p. 892 |
| The same, P10 | 0.278 | 0.185 | 0.283 | Table III, p. 892 |
| F-statistic that all ten abnormal returns are zero | 17.94 | 4.10 | 16.31 | Table II, p. 891 |

About 91 percent of the holdings of P1-P10 are replaced each month. After the assumed costs S1 earns 13.9 percent a year, relative to the long side (p. 889). This agrees with compounding 0.0199 less 0.009 over twelve months.

**How S0 and S1 relate.** S0 ranks stocks on a return forecast built from fourteen lagged returns, with slopes estimated from the 60 months before (January slopes from the Januaries of those five years), while S1 ranks on the first of those lags alone; the portfolios, weights, years and measurement are the same. The 2.49 percent of the abstract belongs to S0. Of the stocks in P1-P10 under S0, 51.6 percent are also there under S1, and the rank correlation is 0.664 (Table IV, p. 893). S0 earns about 7.6 percent a year more than S1 when compounded (p. 889). S12 ranks on the return twelve months back.

| P1-P10 | S0 | S12 | Source |
|---|---|---|---|
| Market model, 1934-1987 | 0.0249 (16.82) | 0.0093 (6.94) | Table II, p. 891 |
| January | 0.0437 (5.42) | 0.0173 (2.83) | Table II, p. 891 |
| February to December | 0.0220 (15.63) | 0.0073 (5.48) | Table II, p. 891 |
| Size-based model, 1934-1987 | 0.0246 (16.84) | 0.0091 (6.92) | Table V, p. 894 |
| Three-year periods | 0.0241 | 0.0084 | p. 895 |
| Market model, 1963-1987 | 0.0207 (10.30) | not given | Table VI, Panel I, p. 897 |
| Without the last trading day, 1963-1987 | 0.0177 (8.78) | not given | Table VI, Panel II, p. 897 |
| After costs, a year | 20.8 percent | costs exceed the profit | p. 889 |

**Slope on last month's return in the regressions of Section I** (equation 2, with thirteen other lags; Table I, p. 885, 1929-1982)

| Stocks | All months | January | February to December |
|---|---|---|---|
| All | -0.0923 (-18.58) | -0.2261 (-9.42) | -0.0801 (-17.20) |
| Smallest fifth (Q1) | -0.1342 (-19.03) | -0.3117 (-8.79) | -0.1181 (-17.86) |
| Middle fifth (Q3) | -0.0881 (-14.82) | -0.1662 (-7.11) | -0.0810 (-13.38) |
| Largest fifth (Q5) | -0.0803 (-13.81) | -0.1851 (-8.89) | -0.0708 (-11.99) |

For 1963 to 1982 the slope is -0.077 (-10.78), and -0.0612 (-8.74) without the last trading day (p. 896). The text on page 886 twice prints -0.80 where Table I has -0.0801, a misprint.

Tables I, II and V are printed sideways and small. Differences were checked against their two sides. Most t-statistics in those tables have no such check.

## Where the instructions failed

Version 1, on which both readings were made:

- The example of a claim carried this paper's own figures.
- `matches_spec: no` without quotation marks is read as the truth value false.
- The list of files a reader may open was too narrow for what the fields mean, and did not rule out `docs/data-notes.md`.
- There was no unit for shares, turnover or test statistics, no limit on how many numbers to give, and no word about results inside `spec.yaml`.

Version 2, on which this settlement was made:

- It has no instructions for settling two readings: who writes, in what order, and where the originals are kept. The project gave them separately.
- It asks that a fact about the data not be settled from memory, but the reason given for the exchanges (that NASDAQ was not called an exchange then) is itself general knowledge. It is marked as such in A1.
- It lists a check against a trading friction among the variants for `targets.yaml`, and sends what the paper says about trading costs to this file. A return after costs fits both sentences. It was put here.
- The project's rule on kinds of security (decision 4) is not in version 2 or in the guide.
