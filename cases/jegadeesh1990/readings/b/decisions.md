# Decisions: Jegadeesh (1990), strategy S1

**Version read:** the published article, *The Journal of Finance* 45(3), July 1990, pages 881 to 898, complete, as a JSTOR scan. It comes from the author's own page (sites.google.com/view/njegadeesh), which links the file on Google Drive. All page numbers are the journal's.

## What had been seen

The instructions expect this to be only the paper. It was not quite:

- **Before the paper was open:** its abstract and bibliographic records; the format files `pot/trial/spec.py` and the toy specs; and `docs/roles/reader.md`, whose example of a claim has the value 0.0199, t 12.5, sample 193401-198712 and "p. 889". Those are this paper's own numbers for S1.
- **After the paper was read and before anything was written:** `pot/data/universe.py`, `pot/portfolio/`, `pot/data/contract.py`, `pot/trial/judge.py` and part of `pot/api.py`, to learn what the fields mean; and the first part of `docs/data-notes.md`. That file says, among general facts about the Open Source Asset Pricing data, that 184 of its 212 signals are equal-weighted as in the original papers, and that a signal named `STreversal` is missing from its free file. It gives no recipe and no result. The reader should not have opened it.
- No other replication, result, paper list or second reading was opened. Web searches for the paper returned short summaries of its abstract.

No choice below rests on any of this. Equal weights and every number in `targets.yaml` are in the paper's own words and tables. Two facts about CRSP in decision 3 are general knowledge and marked as such.

## Decisions, in order

1. **Which strategy.** The task names the sort on the previous month's return. The paper calls it S1 (p. 888).
2. **Direction.** The paper ranks in ascending order, so P1 holds last month's lowest returns, and the zero-investment portfolio is P1-P10 (pp. 888-889, 891). Losers are bought and winners sold: `sign: -1`.
3. **Exchanges (A1).** Open: the paper names only the CRSP monthly returns file (p. 883). Chosen: NYSE and AMEX. The paper speaks of "the stock exchanges" (p. 895), and says 1963 is the first full calendar year of the daily file (p. 896, footnote 23). From general knowledge: that start date belongs to CRSP's NYSE and AMEX file, and NASDAQ was then not an exchange and had its own CRSP file. This is an inference, not a statement of the paper.
4. **Share types (A2).** Open: no filter is mentioned. Every security would be closest to the words; the engine offers only ordinary US common shares.
5. **Price, size, industry and trading filters.** None is mentioned for the main test, so none is set. Stocks that did not trade on the last day are left out only in the later check (A8, p. 896).
6. **Signal (R2).** The raw return of the whole month t-1. The mean-adjusted return in equation (2) (p. 883) is the dependent variable of a regression, not the sorting variable. The paper's month t is the holding month; the spec says so twice, because counting from the formation month would shift the signal by a month.
7. **Return history (A3).** Open: whether S1 uses only the stocks that S0 can use (36 months of history). Chosen: no, because S1 is based "solely" on the one-month lagged return (p. 888).
8. **Groups (R4, A5).** Ten, each with a tenth of all stocks; no NYSE cut points are mentioned: `breakpoints: all`. Ties follow the engine.
9. **Weights (R5, A9).** Equal (pp. 887, 890).
10. **Formation and holding (R7).** Every month, held one month (p. 887), with no gap. The paper's version without the last trading day is a check, not the strategy (A7, pp. 896-897).
11. **Sample (R8, A6).** January 1934 to December 1987 as months of returns (pp. 887, 890). All January fractions in the S1 column of Table III (p. 892) are possible with 54 Januaries, and none with 53.
12. **Missing and delisting returns (A4).** Nothing is said. Simplest reading: sort without looking ahead, then average the stocks that have a return.
13. **Measurement (R9, A10).** The paper reports only risk-adjusted returns. The rule is written as the paper has it; the engine measures raw returns.
14. **Primary claim.** T1, 0.0199 a month (t 12.55), Table II, p. 891. It is the same portfolio over the same years, but an intercept and not a mean, so `close` and not `exact`. No claim is exact.
15. **Single deciles, parts of the calendar, returns after costs and regression slopes** are marked `"no"`. Size-adjusted (T34), 1963-1987 (T43) and three-year-beta (T61) versions of P1-P10 in all months are `close`.
16. **Numbers left out of the spec.** The coder reads `spec.yaml`, so its reasons refer to tables without giving results.

## How S1 relates to the regression strategy S0

S0 ranks stocks on a return forecast. The forecast uses returns at lags 1 to 12, 24 and 36, with slopes from monthly cross-sectional regressions over the previous 60 months (January slopes come from January regressions only; p. 887, footnote 15). S1 ranks on lag 1 alone. Portfolios, weights, years and measurement are otherwise the same. A third strategy, S12, ranks in descending order on the return twelve months back.

| P1-P10, abnormal return a month (t) | S0 | S1 | S12 | Source |
|---|---|---|---|---|
| Market model, 1934-1987 | 0.0249 (16.82) | 0.0199 (12.55) | 0.0093 (6.94) | Table II, p. 891 |
| January | 0.0437 (5.42) | 0.0389 (5.23) | 0.0173 (2.83) | Table II, p. 891 |
| February to December | 0.0220 (15.63) | 0.0175 (11.60) | 0.0073 (5.48) | Table II, p. 891 |
| Size-based model, 1934-1987 | 0.0246 (16.84) | 0.0191 (12.76) | 0.0091 (6.92) | Table V, p. 894 |
| Market model in three-year periods | 0.0241 | 0.0209 | 0.0084 | p. 895 |
| Market model, 1963-1987 | 0.0207 (10.30) | 0.0153 (7.41) | not given | Table VI, p. 897 |
| The same, without the last trading day in the signal | 0.0177 (8.78) | 0.0108 (5.37) | not given | Table VI, p. 897 |
| After costs, a year | 20.8 percent | 13.9 percent | "swamped" by costs | p. 889 |

The abstract's 2.49 percent is S0, not the strategy written down here. The paper says the one-month return largely determines the ranking under S0: 51.6 percent of the stocks in P1-P10 under S0 are there under S1 too, and the rank correlation is 0.664 (Table IV, p. 893). S0 earns about 7.6 percent a year more than S1 when compounded, a significant difference (p. 889).

## Numbers that do not fit `targets.yaml`

The format has no unit for these:

- P1-P10 under S1 has a positive abnormal return in 71.6 percent of all months, 74.1 percent of Januaries and 71.2 percent of other months (Table III, p. 892).
- The F-statistic that all ten abnormal returns are zero is 17.94 for all months, 4.10 for January and 16.31 for the other months (Table II, p. 891).
- About 91 percent of the stocks in P1-P10 change each month, about the same under all strategies (p. 889).

**A misprint in the paper:** page 886 twice gives the February to December slope at lag one as -0.80. Table I has -0.0801.

## Engine gaps

1. **Risk adjustment.** The paper reports market-model intercepts against the CRSP equal-weighted index. The engine reports the raw mean of P1-P10. The two differ by the beta of P1-P10 times the mean excess market return. The paper gives neither figure, so the size and direction are unknown. This matters most, because no number in the paper can be compared exactly. It needs an equal-weighted market index and a Treasury bill rate.
2. **All securities in the file.** The paper mentions no share-type filter. The fields use `ff_common`, US ordinary common shares that trade normally. Foreign shares, trusts, closed-end funds and the like are left out. Probably a small effect, not measured.
3. **Signal without the last trading day.** Table VI, panel II, needs daily returns and a flag for stocks that did not trade. The monthly stock format has neither. It does not affect the strategy written down, but it is the paper's own check for bias from bid and ask prices, which lowers S1 by about a third (0.0153 to 0.0108), so it matters for judging the result.
4. **White standard errors.** The paper uses White (1980); the engine reports its own plain and robust t-statistics. Small for the verdict, but t-statistics should not be compared digit by digit.

## Data needed

No accounting data. The paper names files and not fields; the column names in brackets are the engine's.

- Monthly return of each stock, CRSP monthly returns file, from December 1933 on (`mthret`): signal and result.
- Exchange, share type and trading status in the formation month (`primaryexch` and the type columns): universe.
- Only for the paper's own measurement: the CRSP equal-weighted index and the one-month Treasury bill rate from CRSP (p. 888).
- Only for the size-based check: market value of equity at the end of the previous month, to form size quintiles (pp. 886, 893).
- Only for the check without the last trading day: CRSP daily returns file and Daily Master File, from 1963 (p. 896, footnotes 22 and 23).
