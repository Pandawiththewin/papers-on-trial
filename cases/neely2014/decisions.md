# Decisions: neely2014

What I had read when I began: the brief for whole-market papers, `docs/roles/reader.md`, `docs/writing-a-case.md`, the market code under `pot/market/`, `pot/trial/targets.py`, `protocol/market_rules.yaml` and three made-up cases (`toy_trend`, `toy_stock_bond`, `toy_turn_of_month`). Before I had opened the brief I also ran `git log` once for the last five commits, which the brief forbids. I saw five subject lines about two other papers and nothing about this one.

Page numbers: the printed page n is page n+3 of the file. The file begins with the bank's cover, the title page and the abstract, without numbers. The text and the references are on printed pages 1 to 32. The tables and figures after them carry no number; I go on counting, so Table 1 is p. 33 (file 36), Table 2 p. 34 (file 37), Table 3 p. 35 (file 38), Table 4 pp. 36-37 (file 39-40) and Table 5 p. 38 (file 41).

No return was computed and no data was opened.

## Choices, in order

1. **The version: MA(1,9).** See "What daily or monthly data can build".
2. **The strategy is the paper's portfolio, not a switch between stocks and bills.** The paper never holds stocks fully on a buy signal and bills on a sell signal. It turns the signal into a forecast by a regression (p. 8, equation (10); p. 19, equation (24)) and the forecast into a weight between 0 and 1.5 (pp. 23-24). The rules follow that.
3. **`judged: timing`.** The strategy raises and lowers its exposure to one market by a signal. This is the brief's rule.
4. **The sample is 1966 to 2011.** The portfolio results cover January 1966 to December 2011 (p. 25 and Table 5). The regressions start in January 1951 with the signal of December 1950 (p. 8). Those fifteen years only feed the first forecast, and no position is held in them, so they are not in `sample`. The first month with a position is January 1966.
5. **The index for the signal (A1).** With dividends, from `mkt` and `rf`, because the project says it has no other. See "Engine gaps".
6. **Simple returns in the forecast (A2).** p. 23 says so for the portfolio; p. 5 defines the log premium for the regressions; p. 24 refers back to the forecasts of section 3.
7. **The variance (A3).** 60 months through t, divisor 59.
8. **The constants are not fitted.** Risk aversion 5, the limits 0 and 1.5, the five years and the lengths 1 and 9 are set beforehand. None is estimated on the whole sample. The regression uses only the past.
9. **After 2011 (A4)** the window keeps growing. **No slope (A5):** the plain mean.
10. **The primary claim** is the yearly gain in certainty equivalent return, marked `different`, because the paper prints no average return for any of its portfolios.

Two slips in the paper that change no rule: p. 15 writes PC-TECH where the sentence describes PC-ALL; p. 10 lists "EY" among the valuation ratios, where the paper's own list (p. 5) has DY.

## Series in the paper

- **Stock returns.** S&P 500, monthly, with dividends, from the updated data of Goyal and Welch on Goyal's web page (p. 5). Log returns in the regressions (p. 5), simple returns in the portfolio (p. 23). The project uses `mkt`, all US stocks by value.
- **Bill rate.** The riskless bill return in the same data (p. 5). The paper does not describe it further. The project uses `rf`.
- **The index in the signals.** "S&P 500 index", monthly (p. 8). The paper names Google Finance for the volume (p. 8, footnote 6); whether the index in the signals is from there too, the sentence on p. 8 leaves open. The paper calls it a price index (p. 7), so I read it as without dividends.
- **Trading volume.** Monthly, Google Finance (p. 8). Only for the six volume rules.
- **14 economic predictors**, monthly, from Goyal and Welch (pp. 5-6). Not used by the version built.
- **Recession dates** of the NBER, only to split results. No event list is used and no date is dropped.

## What daily or monthly data can build

Table 5 (p. 38) is the table with the portfolios. Besides the investor with the historical average, who is the comparison, it has 31 versions:

| Version | Needs | Can the project build it? |
|---|---|---|
| 14 economic predictors, one at a time (DP, DY, EP, ...) | the Goyal and Welch file, past returns | yes, if the file holds the input |
| MA(1,9), MA(1,12), MA(2,9), MA(2,12), MA(3,9), MA(3,12) | a price index | yes, with an index that includes dividends |
| MOM(9), MOM(12) | a price index | yes, in the same way |
| VOL, six rules | trading volume | no |
| PC-ECON | all 14 economic predictors | yes, if the file holds every input |
| PC-TECH | all 14 technical indicators | no, six need volume |
| PC-ALL | all 28 | no, for the same reason |

**Which is first.** The table stands in two halves, side by side. Read strictly from the left, the first row that can be built is DP, the dividend-price ratio. The first technical indicator, in the same row of the right half, is MA(1,9). I built MA(1,9). The paper's title, abstract and contribution are about technical indicators, and the economic predictors are what it compares them with. A test of DP would be a test of older papers' strategy. This is a reading of the lead's rule, and the lead should confirm it. It was not chosen by result: several other rows of the table have larger numbers.

**PC-TECH without volume** (the first principal component of the eight rules on prices) could be built, but the paper does not report it, so it is no version of the paper.

## Engine gaps

1. **Dividends in the index of the signal (R3, A1).** The paper's index has none; the case's has them. It therefore rises faster, by the dividend yield. Against a nine-month average, whose levels are four months old on average, that is a push towards "buy" of about four months of dividends, near one percent at a yearly yield of three percent. Months with the index close to its average can differ. I think it matters a little, and most when the dividend yield is high.
   **A possible way out, for the lead.** By the definitions on pp. 5-6, the log dividend yield less the log dividend-price ratio of the same month is log P(t) - log P(t-1): the change of the S&P 500 without dividends, exactly. If the public Goyal and Welch file offers both, or the index itself, the paper's own signal can be built and A1 should change before any run. I have not seen the project's file. A file that is updated late would end the test earlier.
2. **The market.** All US stocks (`mkt`) in place of the S&P 500, in the returns, the regression and the variance. I expect little effect.
3. **What is judged.** The paper compares two investors who use the same variance, so that only the forecast differs (p. 24, footnote 32). The engine compares with a constant average weight. So `timing` also holds what comes from raising the weight when the past five years were calm, which the paper's comparison removes. This matters: a good or bad `timing` result is not wholly due to the moving average. The investor with the historical average cannot be a `benchmark`, because its weights change.
4. **Risk.** The paper's measure takes off 2.5 times the variance; the engine's does not.

The fields can express everything else. The weights are the coder's own table and need no new field.

## Data needed

- `mkt`, monthly: the market's return with dividends less the bill rate. From April 1950 at the latest, for nine levels by December 1950; from 1926 is better and changes nothing.
- `rf`, monthly: the bill rate, for the index of the signal.
- If the lead takes the way out in gap 1: `gw_dy` and `gw_dp`, the log dividend yield and the log dividend-price ratio of the S&P 500, or the index itself.

## Counts in the paper

- 552 months of forecasts and portfolios, January 1966 to December 2011 (p. 18).
- 732 months in the regressions, January 1951 to December 2011 (p. 8).
- Buy signals in 66% to 72% of months, over the 14 technical indicators, from December 1950 (p. 8). The share for MA(1,9) alone is not printed. This count needs no strategy return, so it can test A1 before any run: a share clearly above 72% would point to the dividends.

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

- **"The first version in the main table that can be built"** does not decide when the table has two halves side by side and one of them holds the comparison. See above.
- **The name of the strategy.** The role page says the project names the strategy; the prompt named the paper only. I took the technical indicators from the title and the abstract.
- **Unit of a claim.** The brief wants a Sharpe ratio as a secondary claim, and the format has only two kinds of return and `slope`. T2 uses `slope` and says so in its note.
- **Slopes.** The role page wants a slope as printed, the brief as a decimal. I followed the brief.
- **The primary claim.** A gain in certainty equivalent return is no average return. It has the unit of one, and the loader takes it as `annual_return`. Nothing should compare its size with the project's number.
- **One word after `why_different`.** Two fit here, `other_statistic` and `other_series`. I used the first, because it would hold even with the paper's own data.
- **"One rule, one page number".** R7, R10 and R12 join two places of the paper, since the formula and its numbers stand on different pages.
- **Tables without page numbers.** The loader wants a page, so I went on counting and gave the page of the file as well.
