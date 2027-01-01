# Decisions for jegadeesh1990, reader a

Narasimhan Jegadeesh, "Evidence of Predictable Behavior of Security Returns", The Journal of Finance 45(3), July 1990, pages 881 to 898.

The strategy written down is the paper's S1: sort stocks on their own return in the month before, buy the tenth with the lowest return and sell the tenth with the highest. The project named it. It is in the paper (p. 888).

## The copy that was read

- **Version:** the published article, in the scan that JSTOR distributes. The file has 19 pages: a JSTOR cover sheet dated 7 April 2005, then journal pages 881 to 898. Page numbers in the three files are the journal's.
- **Where from:** the author's own website. His faculty profile at Emory University links to it (`sites.google.com/view/njegadeesh`), and its list of publications links this article to a file that he shares from Google Drive. The file came without a sign-in. Name as served `01_jegadeesh_1990_jf.pdf`, 1,970,273 bytes, SHA-256 `093c08d02b0809cfded93f936585268bbb0513f3eba48b004ede3a4e752e6f76`, fetched on 1 January 2027. It is saved as `papers/jegadeesh1990/a/jegadeesh1990_jf.pdf` in the project's main folder and is not committed.
- **What was tried before that:**
  1. The publisher's page (Wiley, through the DOI). It answered an automated request with a check that the visitor is not a robot (HTTP 403, "Just a moment..."). I stopped there.
  2. A web search for a free copy. It showed the publisher, JSTOR and indexing sites only. JSTOR needs an account and was not tried.
  3. The repository of the University of California, where the author worked when the paper appeared. Its public interface lists 238 papers in the finance working-paper series of his school, and this paper is not among them. The repository's search page answered with an empty page and was not pursued.
- **How it was read:** with the file-reading tool only, all 19 pages at once. Tables I, II and V are printed sideways and small, and I could not enlarge them. Every difference P1 minus P10 was checked against its two sides, every all-months slope of Table I against its January and February-December slopes, and every proportion of Table III against a whole number of months. The t-statistics of those tables could not be checked in that way, except the ones that the text repeats. Before finishing I read the whole file a second time and compared every number in `targets.yaml`, every quotation and every page reference with it again. The two readings agree.
- The JSTOR cover sheet says that JSTOR's content is for personal, non-commercial use. The copy is the one the author himself offers on his own page, which the reader's instructions accept as a source. I leave it to the project's owner whether that settles it.

## What I had seen

Before the first decision below I had seen:

- `docs/roles/reader.md` and the message that gave me this paper.
- The engine's files: `pot/trial/spec.py`, `pot/market/spec.py` and the seven `cases/toy_*/spec.yaml`, which the instructions name; and also `pot/data/universe.py`, `pot/portfolio/longshort.py`, `pot/portfolio/sorts.py`, `pot/trial/runner.py`, `pot/trial/judge.py`, `pot/trial/kind.py`, `pot/trial/sensitivity.py`, `pot/stats/windows.py`, `pot/data/view.py`, `pot/data/contract.py`, `pot/api.py`, and lines 78 to 135 of `docs/superpowers/specs/2026-12-30-papers-on-trial-design.md`. I read the second group because the first does not say which universes exist, what the fields make the engine do, or what the engine measures, and "Engine gaps" asks for exactly that.
- While looking for a copy: the search tool's own summaries of its result pages. They quoted the paper's abstract, said in a line or two that later work cites the paper for short-term reversal of returns, and mentioned that a thesis repeated the study on another country's stocks. I opened none of those pages. Nothing in the summaries said how anyone builds a signal, and none of it was used below. I also saw the fetch tool's summaries of three pages that led to the copy: the journal issue's table of contents on the American Finance Association's site, the author's faculty profile, and the list of papers on his own website (titles and links only).
- The paper, all of it, in one reading. (A second complete reading came at the end, to check numbers, quotations and page references.)

I did not read the project's paper lists or their tools, any result of the project, any replication, or another reader's files. Every decision below rests on the paper, and on the engine's code where a field had to be set. Where I knew something from general knowledge that is not in the paper, I say so and say that it was not used.

## Decisions, in the order they were made

### 1. Which strategy

- **Open:** the paper has three strategies (p. 887 to 888). S0 sorts on a forecast from a regression on fourteen lagged returns, S1 on the return of the month before, S12 on the return of the month twelve months before. The abstract's 2.49 percent a month belongs to S0.
- **Chosen:** S1, as the project named it. I did not swap it.
- **Why:** it is the project's choice, and the paper has it: "under the second trading strategy, labeled S1, the securities are ranked in ascending order on the basis of the one-month lagged returns" (p. 888).
- **Seen:** the paper.

### 2. The months

- **Open:** "the starting period for portfolio formation is January 1934, and the ending period is 1987" (p. 887). January 1934 could be the first month in which portfolios are held or the first month whose returns are ranked.
- **Chosen:** portfolios are held from January 1934 to December 1987, 648 months. `sample` is 1934 to 1987. Spec R13 and A7.
- **Why:** S0's forecast for month t needs the regressions of months t-60 to t-1, and the regressions start in January 1929 (footnote 5, p. 883). Table II is headed "The sample period is 1934-1987" (p. 890). The proportions of Table III (p. 892) are whole numbers of months out of 648, 54 and 594, which is January 1934 to December 1987 and not one month less. S1 itself would need no five years of earlier data, but the paper reports it for the same months as S0.
- **Seen:** the paper; the engine's `pot/stats/windows.py`, which counts a month by the year in which its return is earned.

### 3. Which stocks

- **Open:** the paper says only that "the security returns data are obtained from the Center for Research in Security Prices (CRSP) monthly returns file" (p. 883) and that the version used ran from January 1926 to December 1987 (footnote 5). It names no exchange and no kind of share, and it leaves out no industry, price or size.
- **Chosen:** every security on the file. Spec R1, R2, A1, A2. Fields: `base: ff_common`, the only base the engine has, with all three exchanges, and no limit on price, industry or size.
- **Why:** the words name the file and nothing narrower. Where the words do not decide, the instructions ask for the simplest reading, and leaving out nothing is the simplest.
- **What I know from outside the paper and did not use:** I believe that the file of that time held no NASDAQ stocks, which today's file holds from December 1972, and that it may have held New York Stock Exchange stocks only, without the American Stock Exchange stocks that today's file holds from July 1962. That is general knowledge of the data, and I am not sure of the second part. Four things in the paper fit a file without NASDAQ but do not prove it. Dropping the stocks that did not trade on a month's last trading day, in a check that begins in 1963, removed only 0.65 percent of the securities (footnote 22, p. 896). The 648 monthly regressions of 1929 to 1982 used "over a half million observations" (p. 887), an average of somewhat more than 770 stocks in each monthly regression. The paper speaks of transactions "on the stock exchanges" (p. 895). And the one exchange named anywhere in it is in the title of the study that footnote 18 cites for the trading cost, "The total cost of transactions on the NYSE" (reference list, p. 898).
- **How much it matters:** a great deal, I think. The stocks added by the other two exchanges are many, small and low-priced. With equal weights they would fill much of the two extreme tenths, and the return of the month after a large rise or fall is where the bid-ask spread shows most (the paper's own Section III.C gives the mechanism). So this choice probably raises the measured return in the sample years after 1962, and it decides most of what is tested after publication. It was not chosen for that: it is the reading that adds nothing to the paper's words. The paper's count of observations gives a way to check the universe on the paper's own years: count the stock-months that can enter regression (2) in 1929 to 1982 under each option.
- **Seen:** the paper; `pot/data/universe.py`.

### 4. The return and the signal

- **Open:** what the monthly return contains. The paper takes returns from the file and says they "are computed using traded prices" (p. 895). It does not mention dividends.
- **Chosen:** the file's own monthly return as it stands, and the signal at the end of month m is the stock's return in month m alone, with no day and no month between it and the month held. Spec R3, R4, R5, A8, A11. `sign: -1`, because the low values are bought. The signal is named `formation_month_return`: in the engine's table the row of month m holds the return of month m itself, and a name with "lagged" in it would invite a shift of one month too many.
- **Why:** the paper describes no change to the file's returns. S1 is defined on "the one-month lagged returns" (p. 888), which in the paper's notation is R(i, t-1). That the whole month is used, last trading day included, is said on p. 896: "when the return in the entire month t - 1 is used for prediction". The variant without the last trading day is a check of the paper (Table VI, Panel II), not S1 itself.
- **Seen:** the paper.

### 5. Which stocks are ranked in a month

- **Open:** S0 can rank a security only if it has returns in months t-1 to t-12, t-24 and t-36. The paper does not say whether S1 ranks the same securities or every security with a return in month t-1.
- **Chosen:** a return in month t-1 is enough. Spec R6 and A3.
- **Why:** the sentence that defines S1 names only the one-month lagged return. The paper never says that the three strategies share one sample, so the words do not decide, and this is the simplest reading.
- **Against it:** the paper speaks of "the sample for the month t" as one thing (p. 896), and it compares the strategies stock by stock in Table IV (p. 893), which would be natural with one sample for all three. If that is what was done, every stock with less than three years of returns was left out. I think this is the second most important open point.
- **Seen:** the paper.

### 6. The sort

- **Open:** under S1 the securities are "ranked in ascending order" and "the securities in the top decile are assigned to portfolio P1" (p. 887 to 888). Which end is the top; and how the ten groups are cut.
- **Chosen:** P1 is the tenth with the lowest returns of month t-1, P10 the tenth with the highest. Ten groups, cut over all ranked stocks. Spec R7, R8, A4, A5. Fields: `n_quantiles: 10`, `breakpoints: all`.
- **Why:** an ascending order begins with the lowest value. It is also the only reading that fits the results: the slope on the return of month t-1 is negative (Table I, p. 885), the paper says the abnormal returns under S1 "closely match the pattern implied by the signs of the observed serial correlation" (p. 889), and Table II shows a positive abnormal return for P1 and a negative one for P10 (p. 890 to 891). On the cut points the paper says nothing beyond "decile", and it sets no stocks apart, so all ranked stocks set them.
- **Seen:** the paper; `pot/portfolio/sorts.py` for what the engine does at a cut point.

### 7. Weights, holding, and stocks without a return

- **Open:** the weights and the revision are stated. Not stated: what happens to a stock that was ranked but has no return in the month held.
- **Chosen:** equal weights; formed anew at the end of every month and held for one month; a stock without a return in the month held is left out of that month's average. Spec R9, R10, R11, A6. Fields: `weighting: equal`, `formation_months: all`, `holding_months: 1`.
- **Why:** "each security in a portfolio is assigned equal weight. The same procedure is used every month to revise the predictive portfolios" (p. 887). On missing returns the paper is silent, and the average over the returns that exist adds nothing to its words. The paper does not mention delisting at all. I think this is the third most important open point: a stock that leaves the file after a bad month sits in P1, and what its last return holds is a matter of the data.
- **Seen:** the paper; `pot/portfolio/longshort.py`, which does the same.

### 8. The strategy's return

- **Open:** nothing of weight. The paper calls it "the zero net investment portfolio P1-P10" and speaks of "the aggregate value of the long or short position" (p. 889).
- **Chosen:** buy P1, sell P10 for the same amount; the return is that of P1 minus that of P10. Spec R12.
- **Seen:** the paper.

### 9. How the result is measured, and the number to compare with

- **Open:** the paper reports no plain returns. Every number for a portfolio is an abnormal return: the intercept of the market model of equation (3) (p. 888), against the CRSP equal-weighted index and the one-month Treasury bill rate, with t-statistics from White (1980) standard errors. The engine measures the plain return of P1 minus P10.
- **Chosen:** the rule is written as the paper has it (spec R14, R15, A9), and the difference is an engine gap. `primary` in `targets.yaml` is T1: 1.99 percent a month with a t-statistic of 12.55, for P1 minus P10 under S1 in all months of 1934 to 1987 (Table II, p. 891). It is marked `close`, not `exact`.
- **Why T1:** of all the paper's numbers it belongs most nearly to the portfolio of the spec: the same sort, weights, months and holding period, in the paper's main table. No number in the paper is exact, because none is a plain return.
- **Seen:** the paper; `pot/trial/judge.py`, which takes the mean of the plain monthly difference.

### 10. The paper's checks and its trading costs

- **Open:** whether things that the paper does around S1, but that are not the strategy, belong in `rules`. The instructions say that rules "say in plain words everything the paper does".
- **Chosen:** they are rules, each marked in its first words as a measurement, a check or a cost and not part of the strategy: the January and February-December regressions (R15), the size-based model (R16), the market model in eighteen three-year periods (R17), the signal without the last trading day (R18), and the assumed trading cost (R19). A10 records what R16 leaves open.
- **Why:** a later reader of the spec should see all that the paper does, and the coder should not mistake any of it for the signal.
- **Seen:** the paper.

### 11. What goes into targets.yaml

- **Open:** "every number of the paper that bears on the chosen strategy" does not say how far that reaches.
- **Chosen:** the portfolio of the spec (P1 minus P10) and its two sides, in every sample, calendar split and adjustment that the paper reports; the paper's turnover and after-cost numbers; and the slope on the return of month t-1 from Table I and p. 896. Left out: the eight middle portfolios P2 to P9, which the strategy does not hold, and the F-statistics, which are in the notes of T1 to T3. The numbers of S0 and S12 are in the last section of this file, as the project asked.
- **Two things about the format:**
  - Ten numbers are shares of months or of securities (Table III, and the 91 percent turnover). The instructions list the units `monthly_return`, `annual_return` and `slope` only. I wrote `unit: proportion`.
  - `matches_spec: no`, written bare, is read by the YAML library as the truth value false. I wrote `"no"` in quotation marks.
- **How `matches_spec` was used:** `close` for the spec's own portfolio under another adjustment, sample or calendar split; `"no"` for one side alone, for the variant signal of Table VI, Panel II, for a difference between two strategies, and for regression slopes.
- **Seen:** the paper; the format in `docs/roles/reader.md`.

### 12. A reading as the coder would

- **Open:** the instructions ask to read the rules once more as the coder would. I know the paper, so my own reading is not a fair test.
- **Chosen:** a second agent, which saw only `spec.yaml` and the engine's files (not the paper, not `targets.yaml`, not this file), wrote down the signal it would code and every point where it had to guess. It arrived at the signal I meant: the month's own return, not shifted. From its list I changed wording, not content:
  - R3 now names the file's return with dividends and the engine's column, and is marked `translation` for that reason.
  - R5 says that the row of month m holds the return of month m, with no shift. R6 says that the signal code blanks no stock that has a return. R8 says that the signal is the return itself and not a rank. R13 says that its dates are the months the paper reports and not a filter on the signal.
  - R14 and R15 now say that they are not to be coded. R2 and A2 point to where the universe field and the rule part.
  - The signal's name was `lagged_return_1m` and is now `formation_month_return` (see decision 4).
  - A1 and A7 say more exactly which regressions and which counts of months they mean.
- **Left as it is:** the agent pointed out that R2 ("every security") and the field `base: ff_common` do not agree. That is the engine gap 2 below, kept on purpose: the rule is the paper's, the field is the nearest thing the engine has.
- **Seen:** the paper; the agent's report on the spec.

## Engine gaps

1. **Abnormal return or plain return.** The paper measures each portfolio by the intercept of a regression of its return above the bill rate on the return of the CRSP equal-weighted index above the bill rate (spec R14). The engine takes the mean of the plain return of P1 minus P10. The two differ by the beta of P1 minus the beta of P10, times the average return of the index above the bill rate. The paper reports no beta and no plain return, so the size of the difference cannot be read from it. My guess is that it is small beside 1.99 percent a month, since both sides are tenths with extreme returns of a single month: a difference in beta of 0.2 would move the number by 0.2 percent a month for each 1 percent that the index earns a month above bills. The t-statistics are also not alike: the paper's is White's for a regression intercept.
2. **Kinds of security.** The paper uses every security on the file. The engine's only universe, `ff_common`, keeps ordinary common shares of US companies. I think it matters little: it removes a minority of securities and does not select on the signal.
3. **The file as it was in 1987.** The paper's stocks are those of the version of the file that ended in December 1987. The fields take today's file with all three exchanges. Which exchanges the old version held the paper does not say (see decision 3), and returns in the file may have been corrected since. The first part may matter a great deal, the second little.
4. **Cutting the ten groups.** The paper ranks the stocks and takes tenths. The engine cuts at interpolated percentiles of the signal and puts a stock that sits on a cut point into the lower group, so tied returns can make the groups unequal. It matters very little.
5. **Other ways of measuring.** The paper also fits its regression on January and on February to December alone (R15), uses a size-based model (R16) and fits the market model in eighteen three-year periods (R17). The engine does none of these. They matter only for comparing a rebuild with T2, T3, T10 to T12 and T19.
6. **Daily data.** The paper's check without the last trading day (R18; T29 to T37 and T62) needs daily returns and daily closing prices. The engine's data are monthly. It is not needed for the strategy of the spec.
7. **Trading costs.** The paper assumes 0.5 percent for a purchase and a sale together and a turnover of about 91 percent a month (R19; T38, T40). The engine charges its own costs. Not a gap in the strategy, only in comparing T38.

## Data needed

For the strategy:

- The monthly return of every security on the CRSP monthly returns file, from December 1933 on. No other input enters the signal.
- For the universe fields: each security's exchange and kind of share in each month.

For the paper's way of measuring it, which the engine does not do:

- The interest rate on one-month Treasury bills, from CRSP (p. 888).
- The return of the CRSP equal-weighted index; the paper says that the CRSP value-weighted index gave similar results (footnote 16, p. 888).
- Market value of equity at the end of the month before, for the returns of the small-firm, medium-firm and large-firm size-quintile portfolios (p. 886 and p. 893).
- Daily returns from the CRSP daily returns file and daily closing prices from the CRSP Daily Master File, 1963 to 1987, where a price that is the average of bid and ask carries a minus sign (footnotes 22 and 23, p. 896).

No accounting data.

## How S1 relates to the paper's regression strategy S0

This section holds results of the paper. It is not for the coder.

**The three strategies (p. 887 to 888).** All three form ten equal-weighted portfolios from all ranked securities at the end of every month, hold them one month, and are reported for 1934 to 1987. They differ only in what the securities are ranked on.

- **S0** ranks in descending order on a forecast of the return of month t: a0 + a1 R(i, t-1) + ... + a12 R(i, t-12) + a13 R(i, t-24) + a14 R(i, t-36). The coefficients come from monthly regressions across stocks like equation (2), with the plain return of the month as the left-hand side, "over the period t - 60 to t - 1", and are brought up to date every month. For a January they come from the January regressions of the five years before (footnote 15). P1 holds the highest forecasts.
- **S1** ranks in ascending order on R(i, t-1) alone. It is what S0's ranking would be if only its first coefficient, which is negative, were used.
- **S12** ranks in descending order on the twelve-month lagged return alone.

**Why the paper has S1.** "The absolute value of the slope coefficient at lag one is by far the biggest among all the slope coefficients, and hence it is of interest to examine the extent to which the security returns can be predicted based solely on the one-month lagged returns" (p. 887 to 888). In Table I the slope on R(i, t-1) is -0.0923 (t = -18.58); the next largest in size is 0.0339 on R(i, t-12).

**How close the two are.** "To a large extent, the ranking of the securities under the strategy S0 is determined by the one-month lagged returns. However, the improvement in the predictive ability that is achieved due to the use of information in the returns at longer lags is nontrivial" (p. 889). Table IV (p. 893): of the securities in P1 minus P10 under S0, 51.6 percent are also in it under S1; the rank correlation between the two rankings is .664. For S12 and S0 the two numbers are 22.0 percent and .202, for S12 and S1 12.8 percent and -.012.

**The numbers for each.** Abnormal return of P1 minus P10 per month, with the t-statistic in brackets where the paper gives one.

| | S0 | S1 | S12 |
|---|---|---|---|
| Market model, 1934 to 1987, all months (Table II) | 0.0249 (16.82) | 0.0199 (12.55) | 0.0093 (6.94) |
| the same, January | 0.0437 (5.42) | 0.0389 (5.23) | 0.0173 (2.83) |
| the same, February to December | 0.0220 (15.63) | 0.0175 (11.60) | 0.0073 (5.48) |
| P1 alone, all months | 0.0111 (12.25) | 0.0096 (10.21) | 0.0041 (5.20) |
| P10 alone, all months | -0.0138 (-16.90) | -0.0102 (-11.98) | -0.0052 (-6.82) |
| F-statistic, all ten portfolios, all months | 24.89 | 17.94 | 4.99 |
| Size-based model, all months (Table V) | 0.0246 (16.84) | 0.0191 (12.76) | 0.0091 (6.92) |
| the same, January | 0.0237 (2.42) | 0.0181 (2.03) | 0.0079 (0.92) |
| the same, February to December | 0.0213 (14.55) | 0.0175 (11.14) | 0.0068 (5.08) |
| Market model in eighteen three-year periods (p. 895) | 0.0241 | 0.0209 | 0.0084 |
| Market model, 1963 to 1987, all months (Table VI, Panel I) | 0.0207 (10.30) | 0.0153 (7.41) | not given |
| the same, January | 0.0203 (1.71) | 0.0181 (1.85) | not given |
| the same, February to December | 0.0187 (9.94) | 0.0138 (6.84) | not given |
| 1963 to 1987 without the last trading day, all months (Table VI, Panel II) | 0.0177 (8.78) | 0.0108 (5.37) | not given |
| the same, January | 0.0166 (1.47) | 0.0144 (1.43) | not given |
| the same, February to December | 0.0158 (8.28) | 0.0092 (4.72) | not given |
| Share of months with a positive abnormal return, all months (Table III) | .796 | .716 | .657 |
| the same, January | .741 | .741 | .685 |
| the same, February to December | .788 | .712 | .636 |
| Per year after the assumed trading cost (p. 889) | 20.8 percent | 13.9 percent | "swamped by the transaction costs" |

The paper compounds S0's 2.49 percent a month to 34.33 percent a year (p. 888) and says that this is "about 7.6 percent per year higher than that under S1, which is statistically significant" (p. 889). Leaving out the last trading day takes more from S1 than from S0, as the paper notes (p. 896): S1 falls from 1.53 to 1.08 percent a month, S0 from 2.07 to 1.77.

**Where each number is said.** The abstract gives only S0's 2.49 percent. S1's 1.99 percent is in the introduction (p. 882), in the results (p. 889) and in the concluding remarks (p. 897). Its 1.75 percent outside January is in the introduction and in Table II.
