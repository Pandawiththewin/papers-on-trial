# Decisions: asness2012, reader a

**What I had read when I began.** The brief, `docs/roles/reader.md`, `docs/writing-a-case.md`, `paper.yaml`, the code of `pot/market/` and parts of `pot/trial/`, `protocol/market_rules.yaml`, and the made-up cases `toy_stock_bond` and `toy_scaled_factor`. Two slips. In the same step in which I opened the role page, I ran `git log` for the last five commits, which the page forbids. The five subject lines were about the list of papers, the README and website data, and said nothing about a rule of any paper. I also listed the names of the folders under `cases/`, and opened none but the above.

**Page numbers.** The printed pages 47 to 59 are pages 1 to 13 of the file (file page = printed page minus 46). Page 14 of the file holds the permission to reprint and has no number.

**Which strategy.** Neither the brief nor `paper.yaml` names one strategy. The abstract (p. 47) has only one: the risk parity portfolio. I wrote that one.

## Settled by the lead (2027-01-02)

Decided before any run on real data. The sections below this one are the reading as it was first written, except where a line says otherwise. Where they differ from this section, this section counts.

1. **The unlevered portfolio is built.** Weights are one over volatility, scaled each month to add up to 1. The levered version needs a constant fitted on the whole sample, and the project never builds that. The lead adds that a constant changes no t-statistic of an alpha and no share kept after publication. Closes A4 (and the old A5, which volatility to match).
   - *Reader's remark:* the two versions are not the same portfolio at two sizes. The levered one multiplies the raw weights by one constant. The unlevered one divides them by their sum, which changes every month. So the test is close but not the same: the paper prints t-statistics of 4.44 and 4.30 for the two alphas.
   - *What the paper also reports:* the levered portfolio, which it calls simply "RP". Raw weights times one constant k, the same in all months, set so that the volatility over the sample equals that of the value-weighted portfolio (p. 57). Borrowing is at the Treasury bill rate. Its numbers are T1 to T5.
2. **Benchmark: 60% stocks and 40% bonds.** The value-weighted portfolio needs the size of the Treasury market in every month, which is not free public data. 60/40 is the paper's second benchmark. `vwport` is no longer a series. The point A5 in `spec.yaml` now records this choice. The old A6 (how the size of the bond market is measured) no longer matters and is gone from `spec.yaml`.
3. **Measure: alpha stays.** The strategy is always invested and claims to beat a mix for its risk. Closes A9.
4. **Series: `mkt`, `bond`, `rf`.** `bond` is a long-term US government bond from a public file. Volatilities and returns are of returns over the bill rate. The project's `bond` series is offered as a return over the bill rate, and the case relies on that. Closes A7.
   - *Reader's remark on the engine:* taking `rf` off in the code corrects the volatilities only. The engine multiplies the weights by the series itself, for the strategy and for the benchmark, and expects a return over the bill rate there. So a full return must also be turned into one over the bill rate before it reaches the engine.
   - *Reader's remark on the paper:* its bonds are the average of all Treasury bonds, with an average duration of 5.6 years. Note 4 (pp. 58-59) says its results would be weaker with longer-term bonds.
5. **Window: returns of months t-36 to t-1.** The appendix's formulas, as the paper dates them. Closes A1.
   - *Breaker's view:* the paper's words support this reading, about four to one. Whether the authors' own program left the month out cannot be told from the paper. On made-up markets the returns of the two readings correlate 0.9997.
6. **Sample fields: 1929 to 2009.** Whole calendar years inside the period that the main table covers. Publication year 2012. Months without a position stay in the sample.
   - *First position:* with series that begin in July 1926, the first 36 returns are July 1926 to June 1929. July 1929 is skipped, the first weights are set at the end of July 1929, and **August 1929** is the first month in which a position is held. With the paper's own data, from January 1926, it would be February 1929.
   - The paper's months January to June 2010 fall outside the fields.
7. **Primary claim: T7**, the unlevered portfolio's alpha on the value-weighted portfolio, marked `different` because the project's benchmark is another one. T6 is secondary.
8. **Claims kept:** T1 to T7 and the two pooled rows of Table 3, global and global without the United States (T25 to T28, two numbers for each row). The rows by country (T13 to T24) are gone. So are T8 to T12, the broad sample from 1973, which the list of claims to keep does not name; they now stand under "Other numbers". The ids were not changed.

A8 (the long sample) stands as chosen. A2 and A3 were not touched: they stand as the reader chose them.

## Choices, in order

1. **Sample: the long one** (A8, pp. 48, 51, 57). US stocks and government bonds, January 1926 to June 2010. It comes first and the figures show it. It is also the only one of the three that needs just two markets.
2. **Levered, not unlevered** (R7, A4, p. 57). The paper calls the levered portfolio simply "RP". The abstract's point is that the gain needs leverage.
3. **Benchmark and judged** (A9, pp. 52-53). The value-weighted portfolio of the same two assets, and the intercept on it. The paper names this test first. I did not put 60/40 in the field: the paper's alphas are all on the value-weighted portfolio.
4. **One month skipped** (A1, p. 57). The formulas of Appendix A, taken by their dates, leave out the month that has just ended. The notes to Figure 1 and Table 2 can be read without the skip. With a window of 36 months it can matter little. I could not find a number in the paper that decides it: the length of the sample implied by the t-statistics (below) is not precise enough to tell one month.
5. **Full window of 36 months before the first portfolio** (A3). The paper does not say so. Its figures support it: see "Counts in the paper".
6. **Constant k** (A4, R7). See "Engine gaps".
7. **Matched to the value-weighted portfolio** (A5). Table 2 prints the same volatility, 15.08% a year, for both. In Table 3 the match is to 60/40.
8. **Size of the bond market** (A6) and **which Treasury issues** (A7). Both turn on the data. Table 1 (p. 52) prints the average weights of the value-weighted portfolio, 0.68 stocks and 0.32 bonds, and the most recent ones (September 2010), 0.67 and 0.32, which do not sum to 1 because of rounding. Any rebuilt series should be held against these. Note 4 (p. 58) gives the average duration of the bond index, 5.6 years.
9. **Sharpe ratios, volatilities and the numbers of Figure 2 are not claims.** They are under "Other numbers".
10. **Alphas are claims here.** The role page sends an alpha to "Other numbers" when the plain return is printed too. The brief for market papers says that the number of a claim follows `judged`. I copied both and made the alpha primary.
11. **Country by country.** Table 3 is the same strategy in other universes, so the difference from 60/40 is copied for each country. The risk parity return itself is copied for the United States and the two pooled portfolios only; for the ten others it is under "Other numbers". This keeps the list below thirty.

## Where the paper contradicts itself

- **Stocks of the broad sample.** The text (p. 51), the heading of Table 2 (p. 53) and Appendix A (p. 57) say global stocks. Table 1 (p. 52) names the CRSP value-weighted index, which is the US index of the long sample.
- **Significance in the broad sample.** Page 52 says the long-short portfolios have significant excess returns in both samples. Table 2 gives the broad one a t-statistic of 1.43, without the star.
- **End of the data.** June 2010 in Appendix A (p. 57), September 2010 for the most recent weights in the notes to Table 1 (p. 52), June 2010 for the latest risk parity weights (p. 51).
- **Figure 2 and Table 2.** The text on p. 49 gives stocks 10.8% a year and bills 3.6%, a difference of 7.2. Table 2 gives an excess return of 6.71%. The figure may use 1926 to 2010 and the table only the months in which risk parity has a return.
- **Figure 5 and Table 2.** By eye, the figure (p. 56) puts stocks near 4.9% and commodities near 4.5%. Table 2 has 5.96% and 3.10% for the same sample.

None of these touches the rules of the long sample.

## Series in the paper

All monthly, all in US dollars, all returns in excess of the one-month Treasury bill rate.

- `mkt`: the CRSP Value-Weighted Index, return including dividends (p. 57; Table 1, p. 52). January 1926 to June 2010. The paper does not say which exchanges the index covers.
- `bond`: the average of the unadjusted holding-period returns of all bonds in the CRSP Monthly US Treasury Database, weighted by face value outstanding (p. 57). January 1926 to June 2010. The paper does not say whether coupons are in the holding-period return, nor whether bills are among the bonds. The average duration is 5.6 years (note 4, p. 58). It is a mix of all maturities, neither a ten-year nor a long bond.
- `vwport`: the portfolio of the two above, weighted by total market capitalization and rebalanced monthly (notes to Table 2, p. 53). The capitalizations come from CRSP (p. 57). This is the paper's own construction, not a published index.
- The Treasury bill rate: one month (p. 57). The paper names no source for it. It was a series in the spec from the lead's first decisions until the breaker's first stage. It is not one now, because `mkt` and `bond` already have it taken off and no weight depends on it.

## Engine gaps

After the decisions of 2027-01-02, gaps 1, 2, 3, 5 and 6 no longer touch the built strategy, and gap 4 touches only T3 and T4. What is left: the engine needs `bond` as a return over the bill rate (point 4 of "Settled by the lead").

1. **A constant set after the fact (R7).** The paper multiplies all weights by one number, chosen so that the portfolio is as volatile as the benchmark over the whole sample. The code cannot compute it: a weight would then depend on later data, and the cut-off check fails that by design. Nor can the coder write the number down, because the paper does not print it and the coder sees no real data.
   - *What the fields do instead:* they take the weights as the code returns them, at whatever size.
   - *How much it matters:* a constant changes the average return, the alpha and the volatility by the same factor, and no t-statistic and no Sharpe ratio. The paper says the same (p. 57). The level does matter for comparing with the primary claim and for the difference from the benchmark.
   - *What would close it:* a field that makes the engine scale the weights by a constant taken from the own years, for instance "same volatility as the benchmark". The engine already treats the average weight and the slope on the benchmark in this way. The code would return one divided by volatility and nothing else.
   - *Rough size, for checking only, my arithmetic and not the paper's:* from the printed volatilities the correlation of stocks and bonds comes out near 0.14, and each asset is then held at a volatility of about 10% a year.
2. **The benchmark's weights change every month.** The field takes one series or fixed weights. A ready series `vwport` fills it, if the project can get or build one: it needs the total size of the Treasury market each month since 1926.
   - *If it cannot:* the nearest benchmark the fields can hold is `{mkt: 0.6, bond: 0.4}`, which is also a portfolio of the paper. The paper prints no alpha on it. From the volatilities and returns of Table 2, I work out about 3.6% a year with a t-statistic near 3.2. That is my arithmetic on rounded numbers, not a claim of the paper. T5 is not this number.
3. **The made-up markets will not treat `vwport` as a mix of stocks and bonds.** I read this in the code and did not run it. In `check_null_market` every series is unrelated to the others, and a traded series outside the benchmark earns the full premium. A portfolio that always holds `mkt` and `bond` then earns an alpha against `vwport` without any skill, and the last part of the battery should fail for correct code. With a 60/40 benchmark made of the traded series the problem does not arise. The check needs to know that `vwport` is made of the other two.
4. **Return minus benchmark.** The paper also tests the plain difference. `judged` has excess, timing and alpha, not the difference. Small: T3 carries the number.
5. **Whole years.** The sample ends in June 2010 and the field says 2010, so six more months count as the paper's own. Small, but the constants of the own years include them.
6. **Borrowing above the bill rate.** The portfolio is levered. The engine lends and borrows at the bill rate, as the paper's main table does. Appendix B shows the result with dearer rates (below). Matters for a verdict on whether it could have been earned, not for the rebuild.

## Data needed

For the built strategy since 2027-01-02: `mkt`, `bond` (a long-term government bond) and `rf`, all monthly. The list below is for the paper's own portfolios.

- Monthly return of the US stock market with dividends, from January 1926.
- Monthly return of a portfolio of all US Treasury bonds, weighted by amount outstanding, from January 1926.
- One-month Treasury bill rate, monthly.
- Total market capitalization of the stock market and total Treasury bonds outstanding, monthly, for `vwport` only.

For the broad sample: the indices of Table 1 (p. 52), the S&P GSCI, and yearly dollar values of commodity production. For the global sample: MSCI country indices and J.P. Morgan government bond indices of 11 countries.

## What daily or monthly data can build

Nothing here needs data finer than monthly.

- **Long sample (T1 to T7): yes**, from four monthly series. T2, T6 and the difference from 60/40 (T4) need only stocks, bonds and bills. T1, T3, T5 and T7 need `vwport` as well. The level of all levered numbers needs k, which also needs the volatility of `vwport`.
- **The portfolio with no gap in the constant is the unlevered one** (T6, T7): its weights sum to 1 every month and can be coded from data known at the time. It is a different strategy from the levered one in its total size from month to month.
- **Broad sample (T8 to T12): only with the named bond and commodity indices.** The paper lists them well enough, but they are commercial. The capitalization of each and the commodity production figures are needed too.
- **Global sample (T13 to T28): only with the MSCI and J.P. Morgan country indices.** No market capitalization of bonds is needed, since the benchmark is 60/40.

**Primary in the first reading: T1** (now T7, see "Settled by the lead"), the alpha of the levered long-sample portfolio. It is buildable from monthly data, it is the number that `judged: alpha` and `benchmark: vwport` define, and the paper tests its claim with it first. Its t-statistic can be compared without knowing k, its level cannot. If `vwport` cannot be had, T2 is the nearest printed number.

## Counts in the paper

The paper prints no count of months. What it does give:

- Long sample January 1926 to June 2010, which is 1,014 months; broad January 1973 to June 2010; global January 1986 to June 2010 (p. 57).
- **Months behind Table 2, worked out.** The t-statistic of an average return, divided by the yearly Sharpe ratio, is the root of the number of years. Every row of panel A gives about 81 to 81.6 years, and 1926 to June 2010 is 84.5. So the table seems to start about three years in, near January 1929, for stocks, bonds and the benchmarks too. Panel B gives about 34.3 years out of 37.5, and Table 3 about 21.5 out of 24.5. In Figure 1 all three lines also begin some three years after the left edge. The claims carry the paper's stated sample; a comparison should begin with the first month the strategy has a return, as the engine does.
- This is the plain t-statistic of an average: the numbers fit without any correction.
- 11 countries in the global sample (p. 57).

## Other numbers

- Broad sample, 1973 to June 2010, Table 2, panel B (p. 53), per year with t-statistic: levered 6.15%, 3.57, alpha 3.03%, 2.52; levered minus value-weighted 1.84%, 1.43; unlevered 3.39%, 3.65, alpha 1.68%, 2.65. These were claims T8 to T12.
- Levered risk parity minus 60/40 by country, Table 3, panel A (p. 54), per year with t-statistic: Austria 0.77%, 1.00; Belgium 1.27%, 1.26; Canada 1.65%, 1.71; France 0.51%, 0.43; Germany 0.89%, 0.62; Italy 0.53%, 0.34; Japan 2.85%, 2.27; Netherlands 0.88%, 0.83; Spain 1.00%, 0.74; United Kingdom 0.52%, 0.58; United States 2.64%, 2.13. These were claims T13 to T23. T24 was the levered return in the United States, 7.43%.
- Table 2, panel A (p. 53), excess return, t-statistic, volatility, Sharpe ratio: stocks 6.71%, 3.18, 19.05%, 0.35; bonds 1.56%, 4.28, 3.28%, 0.47; value-weighted 3.84%, 2.30, 15.08%, 0.25; 60/40 4.65%, 3.59, 11.68%, 0.40.
- Volatility and Sharpe ratio of the strategies, panel A: unlevered 4.25%, 0.52; levered 15.08%, 0.53; minus value-weighted 12.69%, 0.33; minus 60/40 10.31%, 0.32. Panel B: unlevered 5.44%, 0.62; levered 10.10%, 0.61; minus value-weighted 7.52%, 0.24. Skewness and excess kurtosis are in the same table.
- Panel B, the parts, excess return and t-statistic: stocks 5.96%, 2.22; bonds 2.72%, 2.97; credit 3.03%, 2.68; S&P GSCI 3.10%, 0.94; value-weighted 4.31%, 2.50.
- **The regressor behind T5.** The notes name the value-weighted portfolio for all alphas. Arithmetic agrees: with the printed volatilities, a regression on it gives a t-statistic of 3.34 for a 3.76% alpha, and the table has 3.33. A regression on 60/40 would give about 3.6% and 3.2.
- Table 3 (p. 54), average excess return of levered risk parity, no t-statistic: Austria 4.40%, Belgium 2.80%, Canada 6.03%, France 3.93%, Germany 4.35%, Italy 2.82%, Japan -0.09%, Netherlands 4.38%, Spain 5.28%, United Kingdom 3.14%. The 60/40 returns and Sharpe ratios are in the same table.
- Table B1 (p. 58), levered minus value-weighted with a dearer borrowing rate. Long sample, excess return and t-statistic: repo 3.38%, 2.40; OIS 3.21%, 2.28; fed funds 2.64%, 1.88; LIBOR 1.81%, 1.29. Alpha and t-statistic: 4.66%, 3.65; 4.48%, 3.51; 3.86%, 3.02; 2.95%, 2.31. Broad sample alphas: 2.77%, 2.72%, 2.57%, 2.27%. These are the same portfolio with a cost taken off, so not claims.
- Figure 3 (p. 54) shows Sharpe ratios for stocks and bonds in 1973 to 2010 as well, as bars without figures. It is the only later part of the sample for the two-asset portfolio.
- Page 56: the Sharpe ratio is 0.27 above that of the market portfolio (the rounded figures of Table 2 give 0.28), worth 2.7% a year at a volatility of 10%.
- Robustness that the paper reports in words only (p. 57): other volatility estimates, and a k that changes to match the benchmark's volatility expected when the portfolio is formed, give similar results. That last version could be coded without looking ahead, but the paper says neither how the volatility is estimated nor what it earned.
- **A free check: the average weights.** Page 51 gives 15% stocks and 85% bonds on average for the unlevered portfolio, and 14% and 86% in June 2010. The volatilities of Table 2 agree: 3.28 / (3.28 + 19.05) = 0.147 for stocks. The engine reports the average weight of the built portfolio. With a long-term bond the weight in stocks should come out higher, and the gap shows how far the project's bond is from the paper's.
- Trading costs: none are taken off, and the paper gives no turnover.
- Yearly figures: the paper does not say how it turns monthly averages into yearly ones. The ratio of t-statistic to Sharpe ratio fits twelve times the monthly average.

## Where the instructions failed

1. **Where the files go.** The role page says `cases/<paper id>/`. `docs/writing-a-case.md` and the command `compare-readings` want `cases/<paper id>/readings/a/`. The brief points to the role page, so the files are in `cases/asness2012/`.
2. **Alpha as a claim.** The role page sends alphas to "Other numbers" and asks for the plain return as primary. That is wrong for a market case with `judged: alpha`, where the alpha is the verdict's own number. I followed the brief.
3. **`matches_spec: exact`** asks for a plain average return, which an alpha never is. I marked T1 `close`, and would have even without the gap in the constant.
4. **Long and short sides.** "Each of its two sides" has no meaning here: nothing is sold short. The return of each asset alone is under "Other numbers".
5. **"Which stocks, breakpoints, groups, equal or value weights"** do not apply. A market paper needs another list: the assets, the riskless rate, the weight rule, the scale of the weights, the benchmark, the first month with a position, and borrowing.
6. **A constant fitted on the whole sample** is mentioned nowhere. It is common in papers on scaled portfolios, and the page should say who works it out and when.
7. **Scale.** The page does not say what to do with a claim whose level depends on a number the paper does not print, while its t-statistic does not.
8. **"The project tells you which of the paper's strategies to write down."** For this paper nothing did.
9. **Variants in other universes.** Eleven countries and two pools are variants by the page's words and nearly fill the limit of thirty. The page could say that a table by country is left at its pooled lines.
10. **The sample of a claim.** The page wants the paper's stated months. Where a start-up window shortens the sample without the paper saying so, there is no field for the months really used.
11. **Reading a file in one request** worked here.
12. **"Engine gaps" for the checks.** A gap can also lie in the battery's made-up markets (gap 3). The page speaks only of the engine.

## Correction by the lead (2027-01-02)

The reason given for decision 1 was wrong in one point. The levered portfolio is not the unlevered one times a constant. The unlevered weights are scaled anew each month so that they add up to one, while the levered weights use one constant for all months. The two are different portfolios, and the paper reports both. The decision stands for another reason: the unlevered portfolio is the version the paper reports that needs no constant fitted on the whole sample. Its test is close to the levered one's, not the same.

Two more facts belong to decision 4. The paper's bonds are Treasury bonds of all maturities, with an average duration of about 5.6 years, and the paper's own note says that longer bonds would weaken its results. The project's `bond` series is a long-term bond return, the only free one. So the built strategy differs from the paper's in the direction that, by the paper's own note, weakens its result, and the site must say so. And the engine multiplies the weights by the series as it gets them, so `bond` must reach the engine as a return over the bill rate. Taking the bill rate off inside the code would correct only the volatilities.

## Settled after the breaker's first stage (2027-01-02)

The lead's decisions, by the numbers of the breaker's findings in `review.md`. Decided before any code or any run on real data. Where an earlier part of this file differs, this part counts.

1. **R3 is rewritten.** The series `mkt` and `bond` both hold returns over the bill rate, as decimals. The code uses them as they are: it takes nothing off and adds nothing back, and no weight depends on `rf`. So `rf` leaves `series`. The stale clause in point 4 of "Settled by the lead" is replaced.
2. **A1 stays as settled.** The window is the 36 months that end one month before the month whose weight it sets, as the appendix dates its formulas (p. 57). The breaker's view stands next to point 5 of "Settled by the lead".
3. **What to expect is now written down,** in the part of that name at the end of this file.
4. **No change.** The breaker confirmed the lead's two parts of this file against the paper.
5. **`sample.start_year` stays 1929.** The paper's own table begins in early 1929, after its first 36 months, and the project's first position is in August 1929. The months of 1929 before that are start-up months without a position.
6. **The note of the primary claim T7 names all three differences:** the benchmark, the bond series, and the months (August 1929 to December 2009 here, early 1929 to June 2010 in the paper).
7. **Wording.** R5 says that its rule for a missing return is the project's own. R8 is now marked as a translation, since its source on p. 51 is about the cost of borrowing and the paper says nothing on the cost of trading. R3's source is now the last sentence of the third paragraph of Appendix A (p. 57), checked in the paper. The sentence above on the bill rate as a series is corrected. The average weights of p. 51 moved from the contradictions to a free check under "Other numbers".

Two choices of the breaker's tests are accepted as they are: weights must not change when `rf` is unknown, and two numbers count as equal within 1e-9.

## What to expect, written before any run

From the rounded numbers of the paper's Table 2 (p. 53), with an assumed correlation of 0.73 to 0.83 between the two portfolios, the unlevered portfolio's yearly alpha against 60/40 comes out near 0.8 to 1.0 percent, with a t-statistic near 3.0. That is for the paper's own bonds and years. The project's longer bonds should lower it, by the paper's own note (note 4, pp. 58-59). This is the breaker's arithmetic and not a claim of the paper, and no check uses it.

## Settled after the breaker's second stage (2027-01-02)

The breaker accepted the code. The lead's decisions on its findings, by their numbers:

1. A volatility of zero. Accepted as proposed. R5 gains a sentence: if the 36 returns of an asset are all equal, there is no portfolio for that month and both weights are empty. The code must look at the returns themselves (the highest of the 36 above the lowest) and not at a deviation that rounding can leave a hair above zero. The breaker's test for this was marked as an expected failure; the mark comes off with the correction of the code. Neither real series is expected to have 36 equal monthly returns, so this should change no real month; the count of months in the check run shows it (point 4).
2. The tests of the first stage on the bill rate had become empty when the bill rate left the list of series. The breaker's new test stands in their place.
3. The battery's market in which nothing works says little for this case: weights upside down and half and half pass it too. Noted for the project's battery. For this case the breaker's own tests carry the check, and they caught every wrong version tried.
4. A gap in the first 36 months of a series would only delay the first portfolio, without an error. At the check run the lead checks that the first month with a position is August 1929 and that the months counted match the sample.

The open point A1 (whether month t itself is left out of the 36) stays as settled after the first stage. The second breaker, too, found that the paper cannot settle it.
