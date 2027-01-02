# Decisions: neely2014

What I had read when I began: the brief for whole-market papers, `docs/roles/reader.md`, `docs/writing-a-case.md`, the market code under `pot/market/`, `pot/trial/targets.py`, `protocol/market_rules.yaml` and three made-up cases (`toy_trend`, `toy_stock_bond`, `toy_turn_of_month`). Before I had opened the brief I also ran `git log` once for the last five commits, which the brief forbids. I saw five subject lines about two other papers and nothing about this one.

Page numbers: the printed page n is page n+3 of the file. The file begins with the bank's cover, the title page and the abstract, without numbers. The text and the references are on printed pages 1 to 32. The tables and figures after them carry no number; I go on counting, so Table 1 is p. 33 (file 36), Table 2 p. 34 (file 37), Table 3 p. 35 (file 38), Table 4 pp. 36-37 (file 39-40) and Table 5 p. 38 (file 41).

No return was computed and no data was opened.

## Settled by the lead (2027-01-02)

Decided before any run on real data. Where a line further down tells of the first reading, this section overrides it.

1. **Version: MA(1,9).** The case builds the strategy the paper itself proposes. What the paper only compares it with, such as the economic predictors of earlier authors, does not count. Among several versions of the proposal, the first in the main table of results that the data can build decides. This closes the question about the two halves of Table 5.
2. **Index for the signal: the S&P 500 without dividends**, series `gw_index`, monthly, known at the month end. The public predictor file holds the level itself, so no substitute is needed. **Closes A1.** `rf` is no longer used and has left `series`.
3. **Judged: `excess`, on the difference of two investors.** The weights are those of the investor with the regression forecast less those of the investor with the historical average. Both use the same variance, and each is limited to 0 to 1.5 before the difference is taken. Reason: this is the paper's own comparison, and `timing` would also have counted gains from reacting to past variance, which is another published effect. The control's rules are R11 to R13.
   `benchmark` is `mkt`. The loader needs a series there, and `mkt` is what it takes if nothing is said. With `excess` it does not enter the judged return.
4. **The premium: `mkt`**, all US stocks over the bill rate, in place of the S&P 500 premium, in the regression, in the historical average, in the variance and in the portfolio. Reason: the project trades one US market return, `mkt`, in every US case. The predictor file's S&P 500 return is registered as a predictor and not as a return that can be held. The paper's own investor held the S&P 500; the difference is declared in the claims and on the site (see also "Engine gaps").
5. **Primary claim: T1 stays**, `different`, `other_statistic`. The project's number is the return part of the paper's gain, and the series differs too.
6. **Years 1966 to 2011 and 2014 stand. A2, A3, A4 and A5 are closed as chosen.** R7 keeps its instruction for short made-up data, and R11 has the same.

Still the reader's own choice: **A6**, the first month of the historical average. The paper gives no date next to the formula. Equation (26) starts at the paper's month 1 and the regression of equation (24) takes premiums from month 2 (p. 19); the first estimation period begins in December 1950 (p. 18). So the average begins in December 1950 and the regression's premiums in January 1951.

## Settled after the breaker's first stage (2027-01-02)

The lead's decisions on the findings in `review.md`, made before any run on real data.

1. **What to expect, written before any run.** What is judged is only part of the paper's gain: that gain is the difference in average return plus a part for lower variance, and the project judges the average return alone. No rule changes. By the breaker's own arithmetic from the paper's printed table (Table 5, p. 38), under an assumed average bill rate of 0.40 to 0.50 percent a month, the return part of the paper's gain of 1.69 percent a year is roughly 0.6 to 1.3 percent a year, about 1 percent in the middle; the rest is lower variance. With a guessed spread of the monthly difference, the t-statistic of the project's measure in the paper's own years may be near 1. This is the breaker's arithmetic and partly a guess, not a claim of the paper, and no check uses it. The project's number for the paper's own years should be read against about 1 percent a year and not against 1.69.
2. **The market return stays `mkt` throughout** (the breaker's option a): in the regression, the historical average, the variance and the portfolio. The reason given in the lead's fourth decision above was incomplete and has been replaced there by the true one.
3. **A missing rule, now in R13.** If S(t), v(t) or h(t) is empty, the weight is empty. This holds at the end of the data too, when the index ends before the returns. If the 60 premiums of the variance are all equal, the variance is zero and the weight is empty; this is decided from the premiums themselves, because rounding can leave a computed variance a hair above zero. Both are the project's own rules, not the paper's.
4. **Data that begin late (R7 and R11).** Both rules now carry the breaker's rewording. It changes no test.
5. **Trading costs.** The engine's turnover and break-even cost are not the paper's own numbers. The sentence is under "Engine gaps".
6. **Checks on dates and counts before the first run (no returns; the lead makes them).** In December 1965 there are 180 pairs in the regression and 181 months in the average. There are 552 held months from 1966 to 2011, without a hole. The last month of the index is compared with the last month of the market return, and the run ends with the shorter one. After the rules are frozen, the share of buy months of the signal from December 1950 is compared loosely with the range the paper prints for all its indicators together (see "Counts in the paper").

A6 stays as it is: the control's average begins in December 1950. All of the breaker's tests stand as written.

## Choices, in order

These are the choices of the first reading; numbers 3 and 5 were replaced by the section above.

1. **The version: MA(1,9).** See "What daily or monthly data can build".
2. **The strategy is the paper's portfolio, not a switch between stocks and bills.** The paper never holds stocks fully on a buy signal and bills on a sell signal. It turns the signal into a forecast by a regression (p. 8, equation (10); p. 19, equation (24)) and the forecast into a weight between 0 and 1.5 (pp. 23-24). The rules follow that.
3. **`judged: timing`** (replaced: now `excess`). The strategy raises and lowers its exposure to one market by a signal. This is the brief's rule.
4. **The sample is 1966 to 2011.** The portfolio results cover January 1966 to December 2011 (p. 25 and Table 5). The regressions start in January 1951 with the signal of December 1950 (p. 8). Those fifteen years only feed the first forecast, and no position is held in them, so they are not in `sample`. The first month with a position is January 1966.
5. **The index for the signal (A1)** (replaced: now `gw_index`). With dividends, from `mkt` and `rf`, because the prompt said the project had no other.
6. **Simple returns in the forecast (A2).** p. 23 says so for the portfolio; p. 5 defines the log premium for the regressions; p. 24 refers back to the forecasts of section 3.
7. **The variance (A3).** 60 months through t, divisor 59.
8. **The constants are not fitted.** Risk aversion 5, the limits 0 and 1.5, the five years and the lengths 1 and 9 are set beforehand. None is estimated on the whole sample. The regression uses only the past.
9. **After 2011 (A4)** the window keeps growing. **No slope (A5):** the plain mean.
10. **The primary claim** is the yearly gain in certainty equivalent return, marked `different`, because the paper prints no average return for any of its portfolios.

Two slips in the paper that change no rule: p. 15 writes PC-TECH where the sentence describes PC-ALL; p. 10 lists "EY" among the valuation ratios, where the paper's own list (p. 5) has DY.

## Series in the paper

- **Stock returns.** S&P 500, monthly, with dividends, from the updated data of Goyal and Welch on Goyal's web page (p. 5). Log returns in the regressions (p. 5), simple returns in the portfolio (p. 23). The project uses `mkt`, all US stocks by value.
- **Bill rate.** The riskless bill return in the same data (p. 5). The paper does not describe it further. In the project it is already taken off in `mkt`.
- **The index in the signals.** "S&P 500 index", monthly (p. 8). The paper names Google Finance for the volume (p. 8, footnote 6); whether the index in the signals is from there too, the sentence on p. 8 leaves open. The paper calls it a price index (p. 7), so I read it as without dividends. The project uses `gw_index`.
- **Trading volume.** Monthly, Google Finance (p. 8). Only for the six volume rules.
- **14 economic predictors**, monthly, from Goyal and Welch (pp. 5-6). Not used by the version built.
- **Recession dates** of the NBER, only to split results. No event list is used and no date is dropped.

## What daily or monthly data can build

Table 5 (p. 38) is the table with the portfolios. Besides the investor with the historical average, who is the comparison, it has 31 versions:

| Version | Needs | Can the project build it? |
|---|---|---|
| 14 economic predictors, one at a time (DP, DY, EP, ...) | the Goyal and Welch file, past returns | yes, if the file holds the input |
| MA(1,9), MA(1,12), MA(2,9), MA(2,12), MA(3,9), MA(3,12) | a price index | yes, with `gw_index` |
| MOM(9), MOM(12) | a price index | yes, in the same way |
| VOL, six rules | trading volume | no |
| PC-ECON | all 14 economic predictors | yes, if the file holds every input |
| PC-TECH | all 14 technical indicators | no, six need volume |
| PC-ALL | all 28 | no, for the same reason |

**Which is first.** The table stands in two halves, side by side. Read strictly from the left, the first row that can be built is DP, the dividend-price ratio. The first technical indicator, in the same row of the right half, is MA(1,9). I built MA(1,9), and the lead confirmed it: the economic predictors are what the paper compares its indicators with, not its proposal. It was not chosen by result: several other rows of the table have larger numbers.

**PC-TECH without volume** (the first principal component of the eight rules on prices) could be built, but the paper does not report it, so it is no version of the paper.

## Engine gaps

1. **The market.** All US stocks (`mkt`) in place of the S&P 500, in the regression, the historical average, the variance and the portfolio. The signal still comes from the S&P 500. I expect little effect.
2. **Risk.** The paper's gain takes off 2.5 times the variance of each portfolio; the engine judges the average return of the difference alone. If the rule mainly lowers risk, the paper's measure rewards it and the project's does not.
3. **Trading costs.** The engine's turnover and break-even cost are those of the difference of the two investors, a lower bound, not the paper's own numbers, which charge each investor for its own trading.

Closed by the lead's decisions: the dividends in the index of the signal, and the comparison with a constant average weight.

The fields can express everything else. The weights are the coder's own table and need no new field.

## Data needed

- `mkt`, monthly: the market's simple return with dividends less the bill rate, from December 1950.
- `gw_index`, monthly: the level of the S&P 500 at the month end, without dividends, from April 1950, for nine levels by December 1950. A month missing later leaves the signal empty, and the engine refuses a hole in the weights.

## Counts in the paper

- 552 months of forecasts and portfolios, January 1966 to December 2011 (p. 18).
- 732 months in the regressions, January 1951 to December 2011 (p. 8).
- Buy signals in 66% to 72% of months, over the 14 technical indicators, from December 1950 (p. 8). The share for MA(1,9) alone is not printed. This count needs no strategy return, so it can test the series `gw_index` before any run.

## Other numbers

For MA(1,9), January 1966 to December 2011:

- Gain in certainty equivalent return in expansions -0.51% and in recessions 12.69% a year (Table 5, p. 38). These are not stretches of years, so they are not claims.
- After the paper's trading cost of 50 basis points per transaction, the gain is 1.22% a year (Table 5).
- Turnover 4.40 times that of the investor with the historical average, whose turnover is 2.09% a month (Table 5); so about 9.2% a month.
- The investor with the historical average: certainty equivalent return 3.54% a year, 3.40% after costs, Sharpe ratio 0.05 a month (Table 5).
- Out-of-sample R-squared 0.24%, in expansions -0.81%, in recessions 2.39%; the test statistic against the historical average is 0.98, without a mark of significance (Table 4, p. 36).
- R-squared of the regression 0.54%, in expansions -0.39%, in recessions 2.66% (Table 2, p. 34).

The other versions, as gain per year / monthly Sharpe ratio / gain after costs (Table 5):

| Version | Gain | Sharpe | After costs |
|---|---|---|---|
| DP | -0.26% | 0.03 | -0.38% |
| MA(1,12) | 2.91% | 0.11 | 2.51% |
| MA(2,9) | 2.08% | 0.09 | 1.63% |
| MA(2,12) | 3.17% | 0.12 | 2.82% |
| MA(3,9) | 2.54% | 0.11 | 2.08% |
| MA(3,12) | 1.40% | 0.08 | 1.18% |
| MOM(9) | 1.38% | 0.07 | 1.16% |
| MOM(12) | 1.32% | 0.07 | 1.16% |
| PC-ECON | 2.24% | 0.10 | 1.51% |
| PC-TECH | 2.49% | 0.10 | 2.15% |
| PC-ALL | 4.94% | 0.16 | 4.12% |

The paper's headline result is PC-ALL. This case does not test it, and a verdict on this case is no verdict on PC-ALL.

The market itself: the log equity risk premium averages 0.47% a month with a standard deviation of 4.26%, December 1950 to December 2011 (Table 1, p. 33).

## Where the instructions failed

- **"The first version in the main table that can be built"** did not decide when the table has two halves side by side and one of them holds the comparison. The lead has since made the rule clearer.
- **The name of the strategy.** The role page says the project names the strategy; the prompt named the paper only. I took the technical indicators from the title and the abstract.
- **Unit of a claim.** The brief wants a Sharpe ratio as a secondary claim, and the format has only two kinds of return and `slope`. T2 uses `slope` and says so in its note.
- **Slopes.** The role page wants a slope as printed, the brief as a decimal. I followed the brief.
- **The primary claim.** A gain in certainty equivalent return is no average return. It has the unit of one, and the loader takes it as `annual_return`. Nothing should compare its size with the project's number.
- **One word after `why_different`.** Two fit here, `other_statistic` and `other_series`. I used the first, because it would hold even with the paper's own data.
- **"One rule, one page number".** Several rules, such as R7, R10 and R14, join two places of the paper, since the formula and its numbers stand on different pages.
- **Tables without page numbers.** The loader wants a page, so I went on counting and gave the page of the file as well.
