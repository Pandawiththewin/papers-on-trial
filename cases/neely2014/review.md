# Review: neely2014

## Stage one

Breaker: Claude Fable 5.2. Written before any code for the case existed. Every finding below is open until the lead settles it.

This file holds no result number of the paper, because a coder may read it. Where a finding rests on such numbers, it says so, and the numbers are in my report to the lead and in `decisions.md`.

### What I read and what I ran

- The paper, whole, once: `papers/neely2014/paper.pdf`, the working paper of August 2013 that `paper.yaml` names. The stage was done in two sittings; the paper was read in the first and not opened again. Page numbers are the printed ones, as in `decisions.md`: printed page n is page n+3 of the file, and the tables after the text are counted on (Table 1 is p. 33, Table 2 p. 34, Table 4 pp. 36-37, Table 5 p. 38).
- `spec.yaml`, `paper.yaml`, `targets.yaml` and `decisions.md` of this case (the brief for whole-market papers gives the last two to the breaker), `docs/writing-a-case.md`, `docs/roles/breaker.md`, the code under `pot/`, `protocol/market_rules.yaml`, and the made-up cases `cases/toy_*` for their format.
- No real data and no file under `data/`. No web. No history of the repository. No other paper's case.
- I ran only the tests of this folder, and runs in my scratch folder on made-up data.

### In short

1. The rules R1 to R15 say what the paper says, on the pages they name. The three copied claims agree with the printed tables. The lead's decisions 1, 2, 3, 5 and 6 hold against the paper and against the brief's rules. Decision 4 (the premium is `mkt`) is a choice the paper does not make; see finding 2.
2. A6: December 1950, as the spec has it. That is what the paper's equations say.
3. The version: MA(1,9) is the first row of the paper's own proposal in its one table of strategy results that the project's data can build.
4. The weights as a difference, judged by `excess`, are the paper's own comparison, and both investors are built as the paper builds them.
5. Six findings, none of which says that a rule misreads the paper. One rule is missing (finding 3), one is worded so that it contradicts itself in a corner that real data never reach (finding 4).
6. `test_breaker.py` holds 86 tests. A stand-in that follows the rules passes all of them. Each of 58 wrong versions fails at least one.

### The rules against the paper

| Rule | What the paper says, and where | Result |
|---|---|---|
| R1 | Each month the investor divides the portfolio between stocks and bills; the portfolio earns the bill return plus the weight times the premium (pp. 23-24, equations 29 and 30). | Agrees. That stocks earn `mkt` is the project's series: finding 2. |
| R2 | The forecast for month t+1 is made with what is known at the end of month t (p. 18, equation 23). | Agrees. |
| R3 | The rules are applied to a price index, the S&P 500, monthly (pp. 7 and 8). | Agrees. |
| R4 | A moving average of length j is the plain mean of the levels of months t, t-1, ..., t-j+1 (p. 7, equation 5). MA(1,9) has the lengths 1 and 9. | Agrees. The month t itself is inside the nine. |
| R5 | Buy when the short average is at least as large as the long one, sell otherwise (p. 7, equation 4). | Agrees. A tie is a buy. |
| R6 | The forecast that enters the weight is of the simple premium (p. 23). | Agrees (A2). |
| R7 | The premiums of months 2 to t are regressed on a constant and the signals of months 1 to t-1 (p. 19, equation 24). Month 1 is December 1950, the first forecast is made at the end of December 1965, and the estimates are made anew every month with all months so far (p. 18 and footnote 23). | Agrees: 180 pairs in the first regression. |
| R8 | The forecast is the constant plus the slope times the signal of month t (equation 24). | Agrees. The translation into two means is exact; `test_mine_R8_...` runs the regression itself and compares. |
| R9 | The variance comes from a moving window of the last five years of months (p. 24). | Agrees as far as the paper goes. The divisor and the mean are the spec's choice (A3), and it says so. |
| R10 | Weight = forecast / (risk aversion x variance), with a risk aversion of 5 (p. 23, equation 29; p. 24). | Agrees. |
| R11 | The control's forecast is the mean of the premiums of months 1 to t (p. 19, equation 26). | Agrees: 181 months in the first average. See A6 below. |
| R12 | Every investor uses the same variance (p. 24 and its footnotes). | Agrees. |
| R13 | Every investor's weight is kept between 0 and 1.5 (p. 24 and its footnotes). | Agrees. The paper limits each investor and never a difference, so "each on its own, then the difference" is the only order that gives the paper's two investors. |
| R14 | Forecasts and portfolios cover January 1966 to December 2011 (p. 18; p. 25; Table 5). | Agrees: 552 months in which a position is held. |
| R15 | Each investor is measured by the mean return less half the risk aversion times the variance; the gain is the difference between two investors, as a yearly percentage (p. 24, equation 31). | Agrees. The project measures the mean return of the difference: finding 1. |

Nothing in the paper's method for this strategy is missing from the rules, apart from finding 3. Nothing in the rules is absent from the paper, apart from what the spec marks as its own: the fallback for short made-up data (R7, R11), A3, A4 and A5.

The fields. `calendar: monthly`, `traded: mkt`, `judged: excess`, `sign: 1` and the two lags of 0 do what the rules say: a month-end index level is known at the month end, and the registry of public series advises no lag for `gw_index`. `sample` 1966 to 2011 are the first and the last whole year of the period of the paper's main result; the fifteen years before feed the first forecast and hold no position, so they are no start-up window inside that period. `publication_year` 2014 is the year of the article. `benchmark: mkt` is not used by `excess`.

The copied claims. T1, T2 and T3 agree with the printed tables in value, table, page, months and t-statistic (Table 5, p. 38; Table 2, p. 34). T1 is rightly `different` with `other_statistic`, and its note names the second reason, the other series. T2 and T3 are secondary and rightly `different`: the case never builds the signal investor's portfolio alone, nor a regression on log premiums over the whole sample.

### What the lead asked

**A6: in which month does the control's average begin?** December 1950. I am sure of what the equations say (about nine in ten that I read the pages rightly and that they mean it), and less sure of what the authors' program did, which the paper cannot show.

- For. The formula of the historical average (p. 19, equation 26) adds the premiums of months 1 to t and divides by t, and the notes to Table 4 (pp. 36-37) give the same formula a second time. The formula of the regression forecast on the same page (equation 24) is explicit that its premiums begin with month 2 and its signals with month 1. Two formulas a few lines apart differ in exactly this place. Month 1 is December 1950: p. 18 names the first estimation period as beginning then. The premium of December 1950 is in the paper's data: Table 1 (p. 33) describes the premium from that month on. So nothing makes the average wait a month.
- Against. The regressions over the whole sample use premiums from January 1951 (p. 8; Table 2). A program that computes the historical average as the regression with its slope set to zero, on the same rows, would begin in January 1951, and the paper's test of the forecasts compares these two models. The text does not say that the program does so.
- Could a count on the data settle it? No. The two readings differ by one month among 181 or more. Nothing the paper prints would tell them apart at the printed precision; that is my judgement, not a computation.
- What it is worth. Leaving December 1950 out moves the control's weight before limits by (h(t) - r(December 1950)) / ((t - 1) x 5 v(t)), where t counts the months of the average: one part in t - 1 of one month's surprise. With 181 months or more that is a few hundredths of a weight at most at the start, for a surprise of several percent, and less as the window grows. It cannot carry a verdict.
- The tests fix December 1950. The other reading is wrong version 41 below and fails 25 tests. If the lead turns A6 round, the tests of R11 must be rewritten in a new commit.

**Which versions can the project's data build, and is MA(1,9) the first?** Table 5 (p. 38) is the paper's only table of strategy results. Each row is an investor who forecasts with one predictor, measured against the investor with the historical average. The rows are of three kinds.

- Fourteen economic predictors of earlier authors, and their first principal component. The paper measures its proposal against them, so by the brief's rule they do not count. Most could be built from the public predictor file.
- Fourteen technical indicators, the paper's proposal: the moving-average rules MA(1,9), MA(1,12), MA(2,9), MA(2,12), MA(3,9), MA(3,12), the momentum rules MOM(9) and MOM(12), and six rules on trading volume.
- The first principal component of the fourteen technical indicators, and that of all 28 predictors.

The project's data can build the six moving-average rules and the two momentum rules: each needs only the month-end level of the index (`gw_index`) and the premium. They cannot build the six volume rules, nor either principal component that contains them: the project has no trading volume (the paper takes it from a web source, p. 8). MA(1,9) is the first technical indicator in the table. So the version built is the first row of the paper's own proposal that the data can build, and decision 1 is right. It was not chosen by its result; `decisions.md` has the rows side by side. The paper's headline is the combination of all 28 predictors, which cannot be built: a verdict here is a verdict on one of the paper's fourteen indicators, as `decisions.md` says.

**Is the difference the paper's own comparison, and are both investors the paper's?** Yes to both.

- The comparison. The paper defines the gain of a predictor as the measure of the investor who uses its forecast less the measure of the investor who uses the historical average (p. 24), and Table 5 prints that gain row by row. It makes no comparison with buying and holding, and estimates no alpha. Rule (d) of the brief describes exactly this: a control of the paper's own, built the same way without the signal.
- The two investors. The same formula for the weight, with the same risk aversion of 5 (equation 29). The same variance, from the last five years (p. 24 and footnotes). The same limits, 0 and 1.5, each on its own weight (p. 24 and footnotes). Each holds the weight for one month. They differ in the forecast alone: equation 24 against equation 26. R10 to R13 say the same.
- The difference as a portfolio. Both investors earn the bill return on the whole portfolio (equation 30). So the signal investor's return less the control's is exactly (weight of the one - weight of the other) x next month's premium, which is what the engine computes for `excess` from the difference of the weights. `test_R13_R15_the_whole_case_earns_the_hand_worked_returns` fixes six such months by hand.
- Three differences from the paper remain, and the spec declares all three: the premium is `mkt` (finding 2), the divisor of the variance is the spec's (A3), and the measure leaves out the part for risk (finding 1).

### Findings about the rules, in order of weight

**1. What the project judges is one part of the paper's gain, and the paper prints nothing on that part alone.** (p. 24, equation 31; Table 5, p. 38)

- What I tried. I wrote the paper's gain as two parts: the difference of the two investors' mean returns, which is what the project judges, and 2.5 times the difference of their variances, which the project leaves out. Then I asked what the paper's printed numbers say about the size of each part. Table 5 prints, for the control and for the rule, enough to separate them roughly, once an average bill rate is assumed. That arithmetic uses the paper's result numbers, so it is in my report to the lead and not here.
- How serious. The rules are not wrong: R15 and decision 5 say that the project's number is the return part only, and rule (d) of the brief fixes `excess`. It matters for what a verdict will mean: the number of the paper's own years must be read against the return part, not against T1. The paper's own test of this one indicator's forecasts against the historical average is in Table 4 (pp. 36-37); `decisions.md` has its numbers.
- For and against. For judging the return part: it is the only part a plain average return can test, and the part for risk rewards reacting to past variance, which is another published effect (the lead's reason in decision 3). Against: a rule that mainly lowers risk would look like nothing here, and `decisions.md` names this gap already.
- How sure. Sure of the identity. The split itself is rough: it rests on numbers printed with two digits and on a bill rate that I assumed.
- Could a count settle it? No. The run on the paper's own years will show the return part directly.
- I propose no change to the rules. The lead may want the rough split recorded beside T1 in `decisions.md`, so that the number of the own years is read against it and not against T1.
- Status: open.

**2. The premium is `mkt` although the paper's own premium is in the public files.** (p. 5 for the paper's series; decision 4)

- What I tried. I looked in the registry of public series (`pot/public/series.py`) for the paper's own return, the S&P 500 with dividends. It is there as `gw_spvw`, from the same predictor file as `gw_index`, and `rf` is there too. The registry marks `gw_spvw` as a series that cannot be held, so the engine refuses it as `traded`; it could still feed the forecast, the average and the variance. A return that can be held is made from the same file for `bond`, by taking the bill rate off a total return.
- How serious. A choice the paper does not support, declared as such in R1, R6 and `decisions.md`. The reason written for decision 4, that `mkt` is the project's return series, is not the whole story: the paper's series could be used.
- The choices. (a) `mkt` everywhere, as now: coherent, one investor who forecasts, measures and holds the same market. (b) Forecast, average and variance from `gw_spvw` less `rf`, and hold `mkt`: nearer to the paper's numbers, but an investor who sizes a position in one market by the forecast and the variance of another. (c) Register the S&P 500 over the bill rate as a return that can be held, and use it throughout: the paper's own investor. It needs a change to the registry, which is the lead's.
- For (a): the brief names `mkt` as the project's US stock return and asks for the nearest name; the two markets move almost as one, so I expect weights that differ little. Against (a): "little" is my expectation, not a measurement, and every month of the regression, of the average and of the variance uses the other series.
- How sure. Fairly sure that (a) does not change a verdict. I cannot measure it without real data.
- Could a count settle it? Not a count. Once real data may be used, the weights under (a) and (b) can be compared without computing any return of the strategy.
- I propose: keep (a), and write the true reason into `decisions.md`: the paper's return is in the predictor file but is not registered as a return that can be held. If the lead wants the paper's own investor, then (c), and not (b).
- Status: open.

**3. A rule is missing: without a signal there is no weight, also at the end of the data.** (R5, R8, R13)

- What I tried. R5 leaves S(t) empty when one of the nine levels is missing, and R9 leaves v(t) empty. No rule says what the weight then is. At the start it cannot matter, because R14 empties those months. At the end it can: the engine builds the calendar from the traded returns (`pot/public/build.py`), and a series from another file is empty wherever that file has no value. If the predictor file ends before the returns do, `gw_index` is empty in the last months. A comparison with an empty mean then reads as "not greater", that is as a sell signal, and a careless build goes on trading on it; another carries the last level on.
- How serious. A small gap in the rules, with a wrong-looking result on real data if the files end in different months.
- For. The forecast of R8 needs S(t); no S(t), no forecast, no weight. That is the only reading I find in the rules.
- How sure. Sure.
- Could a count settle it? Yes: the number of months at the end of the calendar in which `gw_index` is empty. If it is zero, the gap never opens on today's files.
- I propose a sentence in R13: "If S(t), v(t) or h(t) is empty, the weight is empty. No level is carried on, and a missing signal is not a sell." `test_R5_when_the_index_ends_before_the_returns_the_weights_end_with_it` fixes this reading; wrong versions 16 and 17 below fail it. The lead should also know that the run then ends with the predictor file, not with the returns.
- A hole in the middle of either series is covered by no rule. The engine refuses a hole in the weights, and `decisions.md` says so. I did not test it.
- Status: open.

**4. The instructions of R7 and R11 for data that begin late do not fit together in one corner.** (wording only)

- R11 says that the average begins one month before the first premium of R7. With the fixed dates it does. For late data R7 starts with the first month s that has r(s) and S(s-1), and R11 with the first month that has r and S. If the premium begins later than the signal, both are the same month, and the average no longer begins a month earlier. A second corner: data that reach back far enough for S of December 1950 but lack the premium of that month. R11 then names a first month without a premium.
- How serious. Only the wording. The real returns reach back to 1926 (the brief says so), and the predictor file must hold the index from April 1950 at the latest for the case to run at all; the project's made-up markets hold every series from their first month. So neither corner is reached. My tests stay out of both.
- I propose for both rules: "If the series begin too late for S and r of December 1950, month 1 is the first month that has both r and S. The average begins with month 1, and the regression's first pair is S of month 1 with r of the month after." On every table in my tests this gives what the present wording gives.
- How sure. Sure that the corner exists; it has no effect on real data.
- Status: open.

**5. The engine's trading cost for this case is that of the difference, not the paper's.** (section 4 and Table 5, p. 38, for the paper's costs)

- What I tried. I read how the engine counts trading (`pot/market/activity.py`): the turnover is the absolute change of the weight the case returns, here the difference of the two investors' weights, and the break-even cost is the judged return per unit of that turnover. The paper charges each investor for its own trading and compares the two results.
- The change of a difference is never smaller than the difference of the two investors' changes. So the engine's turnover is at least the extra trading of the signal investor over the control, and its break-even cost is a lower bound of the cost at which the signal investor's advantage is gone. The two are not the same number.
- How serious. No rule is wrong. It is a note for whoever reads the cost of this case beside the paper's results after costs.
- How sure. Sure of the inequality.
- I propose one sentence in `decisions.md` under "Engine gaps".
- Status: open.

**6. Checks for the first real run that need no return.** (p. 8; p. 18)

- In December 1965 the regression must hold 180 pairs and the control's average 181 months. From January 1966 to December 2011 there must be 552 months with a position and none without.
- The paper prints, for its fourteen indicators together, the range of the share of months with a buy signal from December 1950 on (p. 8). The share of MA(1,9) alone is not printed, so the check is loose. A share far outside the range would still show a wrong index series, for example monthly averages in place of month-end levels, or a wrong rule. `decisions.md` has the range.
- The last month of `gw_index` against the last month of `mkt` (finding 3).
- Status: a proposal, open.

### The tests

`test_breaker.py` holds 86 tests in five parts. A test whose name begins with `test_mine_` does not run the case's code (19 tests); the other 67 fail until `signal.py` exists.

1. **My own computation** of the weights, `own_computation`: one month at a time, in plain loops, with every step kept (signal, forecast, variance, average, both weights before limits, the difference).
2. **Five tables built by hand.** Every weight in them is worked out in the comments, without `own_computation`, and `test_mine_own_computation_gives_the_hand_worked_weights` then checks that the two agree. The variance needs sixty months and the rules name months of 1950, 1951 and 1965, so no table can be shorter than five years. The tables have 66 to 210 months, with patterns simple enough for the arithmetic to be done by hand.
   - saw: the index alternates, so does the premium. The signal is always right, the signal investor sits at a limit, the control inside.
   - no-slope: every earlier signal was a buy when the first sell comes (A5), then the months in which the second group fills.
   - fixed-start: data from 1949, so December 1950, January 1951 and December 1965 are all inside. The months around the start earn premiums that stand out, and the years before earn 10% a month, so a window that begins in the wrong month gives a visibly different weight.
   - variance: two months that stand out, one just outside the sixty months seen from December 1965 and one the oldest inside.
   - edges: one exact tie, one month that is a sell by nine months and a buy by eight or by ten, one the other way round.
3. **Six made-up markets** from the project's generator. There the code must give the weights of `own_computation` in every month. `from_1940` keeps both investors inside their limits in every month, so that a small mistake shows; it is dated on trading days, so its December 1950 is not the 31st. `trend_from_1961` reaches all nine pairings of below, inside and above the limits and runs to 2024. `null_from_1961` is one of the markets of the project's own check with nothing to find. `from_1968`, `index_from_mid_1963` and `from_june_1950` begin too late, each in another way.
4. **Attacks.** Everything after a month removed; later values of one series turned to garbage; a table that ends earlier; one premium changed; one index level changed; the index ending before the returns.
5. **Through the engine.** The engine alone on the hand-worked weights of the saw table gives the hand-worked returns, before any code exists. The whole case must give the same returns, and on `from_1940` it must hold my weights one month later, from January 1966.

The tolerance is 1e-9 against my own numbers, and the project's own 1e-12 where a weight must not change at all.

**The stand-in.** In my scratch folder I wrote a stand-in in another style than `own_computation` (whole columns at a time, with the moving and growing windows of pandas). It passes all 86 tests. It also passes the project's own look-ahead checks on made-up markets: nothing changes when later data are removed or spoilt, the own years do not change when later years are removed, and in the project's thirty markets with nothing to find its average t-statistic is about -0.1 without a premium and about -0.2 with one, inside the bound of about 0.5 either way. Three more versions that follow the rules by other routes pass all 86 as well: the nine-month mean as a sum of ninths, the regression itself run by least squares every month, and the regression by the textbook formulas for one variable. So the tests do not ask for one way of computing. No stand-in is committed.

**The wrong versions.** Each is the stand-in with one thing changed. "Fails" counts the tests that fail, out of 86. The names in the last column:

| Short name | Test |
|---|---|
| saw | `test_R5_R7_R8_R10_to_R13_the_saw_table_month_by_month` |
| no-slope | `test_R8_A5_without_a_slope_the_forecast_is_the_mean_of_all_premiums` |
| fixed-start | `test_R7_R11_R14_the_windows_begin_in_1950_and_1951_and_the_weights_in_december_1965` |
| variance | `test_R9_the_variance_is_of_the_sixty_months_that_end_with_t` |
| edges | `test_R4_R5_nine_months_and_a_tie_is_a_buy` |
| limits | `test_R13_each_investor_is_limited_on_its_own_before_the_difference` |
| markets | `test_R3_to_R14_the_weights_are_those_of_own_computation_in_every_month` (6 markets) |
| first-weight | `test_R14_no_weight_before_the_first_month_the_rules_allow` (6 markets) |
| removed | `test_R2_a_weight_does_not_change_when_everything_after_its_month_is_removed` (11 cuts) |
| garbage | `test_R2_a_weight_does_not_change_when_later_values_turn_to_garbage` (11 cuts, 2 series) |
| shorter | `test_R2_a_table_that_ends_earlier_gives_the_same_weights` (11 cuts) |
| premium | `test_R7_R9_R11_one_changed_premium_moves_its_own_month_and_no_earlier_one` |
| level | `test_R4_R5_one_changed_level_moves_its_own_month_and_no_earlier_one` |
| index-ends | `test_R5_when_the_index_ends_before_the_returns_the_weights_end_with_it` |
| whole-saw | `test_R13_R15_the_whole_case_earns_the_hand_worked_returns` |
| whole-market | `test_R13_R14_the_whole_case_holds_my_weights_one_month_later_from_january_1966` |

The versions the lead named are marked with a star.

| No. | Wrong version | Fails | Caught by |
|---|---|---|---|
| | **Too early, too late** | | |
| 1* | The regression behind the forecast for month t+1 already holds the premium of t+1 | 32 | no-slope, fixed-start, markets 6, removed 5, garbage 6, shorter 9, premium, level, index-ends, whole-market |
| 2 | The regression pairs S(s) with r(s), the same month | 26 | saw, no-slope, fixed-start, variance, edges, limits, markets 6, shorter 9, and five more |
| 3* | The signal uses the index level of month t+1 | 49 | all six hand tests, markets 6, first-weight 6, removed 11, garbage 4, shorter 11, and five more |
| 4* | The variance runs over t-58 to t+1, with the month forecast inside | 54 | all six hand tests, markets 6, first-weight 6, removed 11, garbage 10, shorter 11, and four more |
| 5 | The code moves the weights one month earlier | 59 | all six hand tests, markets 6, first-weight 6, removed 11, garbage 14, shorter 11, and five more |
| 6 | The code moves the weights one month later (the engine does that already) | 45 | all six hand tests, markets 6, first-weight 6, removed 11, shorter 11, and five more |
| 7 | The forecast uses S(t-1) in place of S(t) | 23 | saw, no-slope, variance, edges, limits, markets 6, shorter 7, and five more |
| 8 | The estimates stop at month t-1 | 21 | no-slope, fixed-start, markets 6, shorter 9, premium, level, index-ends, whole-market |
| 9 | The control's average stops at month t-1 | 25 | saw, no-slope, fixed-start, variance, edges, markets 6, shorter 9, and five more |
| 10 | The variance runs over t-60 to t-1 | 32 | saw, no-slope, variance, edges, limits, markets 6, first-weight 4, removed 1, shorter 11, and five more |
| | **The signal** | | |
| 11* | A moving average of 8 months | 24 | saw, no-slope, variance, edges, markets 6, shorter 9, and five more |
| 12* | A moving average of 10 months | 24 | the same |
| 13 | The nine months before t, without t | 24 | the same |
| 14 | "Greater than" in place of "greater than or equal" | 1 | edges |
| 15 | A moving average from fewer than nine levels | 15 | saw, no-slope, variance, edges, markets 5, shorter 4, index-ends, whole-saw |
| 16 | A missing signal counts as a sell | 15 | saw, no-slope, variance, edges, markets 5, shorter 4, index-ends, whole-saw |
| 17 | The last level is carried on when the index ends | 1 | index-ends |
| 18 | The signal from an index built out of `mkt` | 26 | all six hand tests, markets 6, shorter 9, and five more |
| 19 | The level divided by its mean and compared with 1 | 14 | markets 5, shorter 5, premium, level, index-ends, whole-market |
| 20 | The signal from the logarithm of the level | 29 | markets 6, first-weight 5, removed 5, shorter 9, premium, level, index-ends, whole-market |
| | **The regression and the forecast** | | |
| 21* | A regression window of the last 180 months | 18 | fixed-start, markets 6, shorter 7, premium, level, index-ends, whole-market |
| 22* | A regression window of the last 240 months | 15 | markets 6, shorter 5, premium, level, index-ends, whole-market |
| 23* | The estimates stay as they were in December 1965 | 21 | no-slope, fixed-start, markets 6, first-weight 1, shorter 8, and four more |
| 24 | The estimates stay as they were in December 2011 (A4 the other way) | 3 | markets 2, shorter 1 |
| 25 | The regression starts one month late | 19 | no-slope, fixed-start, markets 6, shorter 7, premium, level, index-ends, whole-market |
| 26 | The regression starts one month early | 37 | all six hand tests, markets 6, first-weight 5, removed 6, shorter 9, and five more |
| 27 | No weight when the regression has no slope (A5 the other way) | 1 | no-slope |
| 28 | The solution of least length when the regression has no slope | 1 | no-slope |
| 29 | Log premiums (A2 the other way) | 25 | saw, no-slope, fixed-start, variance, edges, markets 6, shorter 9, and five more |
| 30 | Premiums in percent | 28 | all six hand tests, markets 6, shorter 11, and five more |
| 31 | No forecast until the regression holds 180 months | 24 | saw, no-slope, variance, edges, limits, markets 5, first-weight 5, removed 2, shorter 6, whole-saw |
| | **The variance** | | |
| 32* | A window of 59 months | 21 | variance, markets 6, first-weight 1, shorter 9, premium, level, index-ends, whole-market |
| 33* | A window of 61 months | 33 | all six hand tests, markets 6, first-weight 4, removed 1, shorter 11, and five more |
| 34 | Divided by 60 (A3 the other way) | 25 | saw, no-slope, fixed-start, variance, edges, markets 6, shorter 9, and five more |
| 35 | Around zero (A3 the other way) | 25 | the same |
| 36 | The variance of all months so far | 25 | the same |
| 37 | A variance from fewer than sixty months | 2 | markets 1, first-weight 1 (`from_1968`) |
| 38 | The control with a variance of its own | 25 | saw, no-slope, fixed-start, variance, edges, markets 6, shorter 9, and five more |
| | **The control and the difference** | | |
| 39* | The control's average starts one month late | 25 | saw, no-slope, fixed-start, variance, edges, markets 6, shorter 9, and five more |
| 40* | The control's average starts one month early | 25 | the same |
| 41 | The control's average over the regression's months (A6 the other way) | 25 | the same |
| 42 | Late data: the average from the first premium of the data | 14 | saw, no-slope, variance, edges, markets 5, shorter 4, whole-saw |
| 43 | No control: the signal investor's weight alone | 28 | all six hand tests, markets 6, shorter 11, and five more |
| 44 | The control less the signal investor | 26 | all six hand tests, markets 6, shorter 9, and five more |
| 45* | The limits 0 and 1.5 put on the difference | 25 | saw, no-slope, variance, edges, limits, markets 6, shorter 9, and five more |
| 46 | The difference kept between -1.5 and 1.5 | 16 | saw, no-slope, variance, edges, limits, markets 4, shorter 6, whole-saw |
| 47 | No limits | 16 | the same |
| 48 | The control is not limited | 11 | limits, markets 4, shorter 6 |
| 49 | The signal investor is not limited | 16 | saw, no-slope, variance, edges, limits, markets 4, shorter 6, whole-saw |
| 50 | Limits 0 and 1 | 14 | all six hand tests, markets 3, shorter 4, whole-saw |
| 51 | A risk aversion of 3 | 25 | saw, no-slope, fixed-start, variance, edges, markets 6, shorter 9, and five more |
| | **The months** | | |
| 52* | Weights as soon as they can be computed, also before December 1965 | 15 | fixed-start, variance, markets 2, first-weight 2, shorter 5, and four more |
| 53* | The first weight dated November 1965 | 15 | the same |
| 54 | The first weight dated January 1966 | 34 | all six hand tests, markets 5, first-weight 5, removed 2, shorter 11, and five more |
| 55 | The windows begin with the data, not in 1950 and 1951 | 11 | fixed-start, markets 1, shorter 5, premium, level, index-ends, whole-market |
| 56 | The fixed start whenever December 1950 is in the data, though its signal is not | 2 | markets 1, first-weight 1 (`from_june_1950`) |
| 57 | The fixed months found by the date 31 December | 10 | markets 1, shorter 5, premium, level, index-ends, whole-market (`from_1940`) |
| 58 | No weights after 2011 | 6 | markets 2, first-weight 2, shorter 2 |

How to read the counts. The comparison with my own computation on the six markets, and again on the eleven shortened tables, fails for almost any mistake, so a large count says little. The hand tests say which rule is broken. Looking ahead is shown by "removed" and "garbage". The project's own checks agree: I ran its truncation and poison checks on versions 1, 3 and 4 in my scratch folder, and both flag all three.

Where the tests are thin, and I know it:

- Versions 14, 17, 27 and 28 are each caught by one test only, and 37 and 56 by one market. If that test were wrong, nothing else would catch them.
- On the market with trends both investors sit at a limit in many months, which hides small mistakes there: version 1 passes every cut of that market in "removed". `from_1940` was built for this and catches it at every cut.
- On the made-up markets the code is compared with `own_computation`, not with numbers worked by hand. If my computation and the code misread a rule in the same way, they agree. The five hand tables guard the main rules against that, and the least-squares test guards R8.
- The hand tables are regular. A mistake that shows only on irregular data is left to the made-up markets.

### Traps of this paper

| Trap | What catches it |
|---|---|
| The regression for the forecast of month t+1 is fitted on rows that already hold the premium of t+1, or pairs the signal with the premium of its own month. Easy to do with one shifted column too few. | removed, garbage, premium; no-slope and fixed-start; the project's truncation and poison checks |
| The signal looks at the level of a later month, or the moving average is centred. | removed, garbage, level; all hand tables; the project's checks |
| The variance window is moved one month forward, and then holds the month that is forecast. | variance, removed, garbage |
| The code shifts the weights itself. The engine holds the weight dated t in month t+1, so a shift in the code makes the strategy one month late. | every hand table; whole-saw and whole-market |
| The nine months: eight or ten, or the nine before t without t itself. | edges |
| A tie between the level and its mean is a buy. Integer levels make the tie exact in the test. | edges |
| The pair in the regression is the signal of the month before with the premium; the forecast then uses the signal of month t, not of t-1. | saw, limits, markets |
| The windows begin at fixed months (December 1950 for the average, January 1951 for the regression's premiums), not with the first month of the file. Real files begin decades earlier. | fixed-start |
| The control's average begins one month before the regression's premiums (A6). | fixed-start |
| No weight before December 1965, although everything can be computed years earlier. | fixed-start, variance, first-weight |
| On data that begin late there is no waiting time of fifteen years: the first weight comes as soon as the rules can be applied, but never before December 1965. The project's markets with nothing to find begin in 1961. | saw and the other hand tables that begin in 1961; first-weight |
| The months are found by year and month, not by a date. Real months are dated on their last calendar day, the made-up markets on their last trading day. | markets and the attacks on `from_1940` |
| The limits apply to each investor, then the difference is taken. Limits on the difference give a different portfolio. | limits, saw |
| Both investors use one variance; sixty months, ending with t; around their mean; divided by 59. | variance, markets |
| Without a slope the forecast is the mean of all premiums. A least-squares routine returns something else there, or fails. | no-slope |
| The windows keep growing, also after 2011, and the weights go on. | markets that run to 2024; fixed-start for a window of fixed length |
| Simple premiums in decimals, not logs and not percent. | every hand table |
| The index level is used as it is. A made-up index can be zero or negative, so a ratio or a logarithm of the level goes wrong there. | markets |
| The index can end before the returns. Then the weights end too. | index-ends |
| The difference can be negative and is returned as it is. The sign of the case is 1. | saw (odd months), whole-saw |

### What I could not test, and why

- Anything on real data, which this stage forbids. So I do not know whether `gw_index` in the public file is the month-end level that the paper used, whether it ends before `mkt`, or how much the weights change between `mkt` and the paper's own premium (findings 2, 3 and 6).
- Any number of the paper. The paper prints nothing for what the project judges (finding 1), so even in the paper's own years no printed number can be reproduced by this case.
- What the authors' program did in December 1950 (A6). Only the paper's equations can be read.
- A hole in the middle of a series, and a variance of zero. No rule covers them, and no made-up market of mine has them.
- The two corners of finding 4, where the rules for late data do not fit together.
- A tie in data that are not whole numbers. There a tie depends on rounding; on real index levels it has no practical weight.
- Whether Table 5 of the article is the same as Table 5 of the working paper that was read. The article is not in the project's folder and I have no web access.
- The project's gate for a case runs a case's tests only once `signal.py` exists. Until then 67 of the 86 tests fail for want of the code, which is what stage one expects.
- Everything that needs the code: reading it against the rules, the coder's own tests, and `check-case`. That is stage two.

### For stage two

- Run: `python -m pytest -p no:cacheprovider cases/neely2014`. Without code, 19 pass and 67 fail.
- If the lead changes A6, the tests of R11 change: the control's numbers in every hand table, and the first month of the average in `own_computation` and in `BEGINNINGS`.
- If the lead takes choice (b) or (c) of finding 2, the hand tables keep their arithmetic, but the names of the series in `hand_table`, `market` and `own_steps` change.
- If the lead rewords R7 and R11 as in finding 4, no test changes.
