# Review: asness2012

The breaker's notes on Asness, Frazzini and Pedersen (2012), "Leverage Aversion and Risk Parity". Page numbers are the printed ones, 47 to 59.

## Stage one

Written before any code for the case existed, after the lead's decisions dated 2027-01-02 in `decisions.md`. The commit that adds this file and `test_breaker.py` is the freeze: stage two starts from it.

### What I read and what I ran

- **Read.** The brief for this stage, `docs/roles/breaker.md`, `docs/writing-a-case.md`, `protocol/market_rules.yaml`, the code under `pot/market/` and parts of `pot/synth/`, `pot/trial/` and `pot/stats/`, the made-up cases `toy_stock_bond`, `toy_scaled_factor`, `toy_trend` and `toy_turn_of_month`, and this case's `paper.yaml`, `spec.yaml`, `targets.yaml` and `decisions.md`. The paper, whole, once.
- **Against the role page.** The role page forbids `targets.yaml` and `decisions.md`. The brief for market papers makes the breaker the second reader and asks for both to be checked, so I read them. Three more things the role page does not list: I opened `tests/test_market_cases.py`, `tests/conftest.py` and the first lines of `tests/test_market_engine.py` to see how the project's tests build made-up data, because the made-up cases have no test files. I listed the names of the folders under `cases/` and opened none but the above. I listed the paper's folder and saw a second folder beside the file, which I did not open.
- **Ran.** The project's tests of the market engine, `check-case --quick` on this case (rules only: pass), my own tests, and my stand-ins in a scratch folder. Nothing on real data, and no file under `data/`.
- **One limit.** After the reading, the session I worked in was cut down to a summary. I did not open the paper a second time, as the role page asks, so the page numbers below are the ones I noted while reading.

### Findings about the rules

In order of weight. All are open until the lead settles them.

#### 1. R3 still tells the code to take the bill rate off `bond` if it "holds full returns"

*How serious: the rules are wrong in one sentence, and the code is written from that sentence.*

R3 ends with a condition: if `bond` holds full returns the code must subtract `rf` before R5, and if it holds excess returns nothing is taken off. The coder sees only `spec.yaml` and no data, so the coder cannot know which half applies and has to guess.

- *The paper* (p. 57): every return is over the one-month bill rate, the volatility is that of such returns, and the portfolio's return is the weights times such returns. R3's first three sentences say this correctly.
- *The project:* the condition can never be true. `docs/writing-a-case.md` says in its table of fields that a traded series holds returns less the bill rate. The brief names `bond` as a long-term bond's return over the bill rate. The lead's correction in `decisions.md` says that `bond` must reach the engine so, because the engine multiplies the weights by the series as it gets them. Point 4 of "Settled by the lead" still says that the question is being checked.
- *What goes wrong if the sentence stays:* a coder who takes the first half subtracts the bill rate a second time. The volatility of bonds is then that of the wrong series, and every weight moves.

**Proposal.** Rewrite the end of R3: "The series mkt and bond both hold excess returns, as decimals. The code uses them as they are: it takes nothing off and adds nothing back, and no weight depends on rf." Then `rf` is a series that the strategy does not use. The guide defines `series` as the series the strategy uses, so `rf` can leave the field. My tests pass with `rf` in the field and without it; I ran both.

**How sure.** Sure of the paper. For the project's data I go by the brief and by the lead's correction: I have seen no data.

**Test.** `test_R3_the_bill_rate_moves_no_weight` fails any code that takes the bill rate off either series, adds it back, or needs it to be there.

#### 2. A1 and R5: is the month just ended left out of the volatility?

*The lead asked which reading the paper supports. How serious: none. I propose no change.*

**The reading of the words.** The appendix (p. 57) gives dates to three things. The weight of an asset carries the date t and is set at the end of month t. The volatility inside that weight carries the same date and is estimated with data up to month t-1. The portfolio's return of month t uses the weights dated t-1. Together: the weights that earn the return of month t were set at the end of month t-1 from returns up to month t-2. That is the settled rule, returns of t-36 to t-1 for the weights dated t, and it is the only reading in which every date of the appendix means what it says. For the other reading the letter t must stand for the month of the return in the remark on the data and for the month of formation in the weight and the volatility of the same passage.

**What speaks for the other reading** (returns of t-35 to t).
- The remark on the data stands three more times without any dated formula: in the notes to Figure 1 (p. 48), in the main text (p. 51) and in the notes to Table 2 (p. 53). There t is not defined, and the plain sense is that nothing from the month of the return or later is used: a remark that the portfolio does not look ahead.
- The paper nowhere says that a month is left out on purpose, and gives no reason for it. Where a gap of one month is part of a strategy, papers usually say so.
- Building such a portfolio from the returns up to the month end at which it is formed is the ordinary way.

**Can a number in the paper settle it?** No. Table 2 (p. 53) gives t-statistics, averages and volatilities. A t-statistic divided by the yearly ratio of average to volatility is the root of the number of years. Six rows of panel A (stocks, bonds, the two benchmarks and the two risk parity portfolios) give 81.0 to 81.6 years, 81.4 on average. With data from January 1926 the first return is that of February 1929 under the settled reading, which makes 977 months or 81.4 years, and January 1929 under the other, 978 months or 81.5 years. The rounding of every one of the six rows leaves room for both. Nothing else in the paper carries a date that fine.

**Can data settle it?** No. Both readings use only what is known when the portfolio is formed, so no check of the project fails either of them. A better fit of one of them to the paper's table would prove nothing, because the project's bond series is not the paper's, and the project never chooses a version by how well it did.

**How much it matters.** Little. On made-up markets from the project's generator (ten seeds, 1924 to 2014, bonds a quarter as volatile as stocks) the weight in stocks differs between the two readings by 0.005 on average and 0.05 at most. The monthly returns of the two portfolios correlate 0.9997. The difference between them has a volatility of 0.1% a year, against 4.6% for the portfolio itself, and the two average returns differ by 0.005% a year, 0.015% in the worst of the ten. When volatility moves in waves the figures are 0.006, 0.12, 0.9991, 0.2% and 0.016% (0.034% in the worst).

**My view.** The words of the paper support the settled reading; of that I am fairly sure, about four to one. Whether the authors' own program left the month out I cannot tell, and I put it near even. These are two questions. The project follows what the paper prints, both readings are free of look-ahead, and the difference is small, so the rule should stay as it is. The notes should say that the other reading moves every weight by one month and is not another strategy.

If the lead does change the rule, every test of R5 in `test_breaker.py` has to be rewritten in a new commit that says so: the table made by hand is built to tell the two readings apart.

#### 3. No note says what number to expect from the strategy that is built

*How serious: the rules are right; a note is missing.*

The primary claim T7, 1.39% a year with a t-statistic of 4.44, is an intercept on the value-weighted portfolio. The project measures the intercept on 60/40, and the paper prints none for the unlevered portfolio. `decisions.md` works the number out for the levered portfolio (about 3.6% a year, t near 3.2), which is not the one built.

For the unlevered portfolio, from Table 2 (p. 53): it earns 2.20% a year at a volatility of 4.25%, and 60/40 earns 4.65% at 11.68%. Its correlation with 60/40 is not printed. The printed volatilities give 0.73 for the levered portfolio and 60/40, and fixed weights of 15% and 85% (p. 51) would give 0.83. Between the two the slope is 0.27 to 0.30, the intercept 0.8% to 1.0% a year, and its t-statistic close to 3.0. As a check on the method, the same arithmetic on the value-weighted portfolio gives a t-statistic of 4.45 for the printed 1.39%, and the table has 4.44.

This is my arithmetic on rounded numbers for the paper's own bonds and years. It is not a claim of the paper and not a target. With the project's long-term bond the number should be lower still, since the paper itself says that longer bonds weaken its result (note 4, pp. 58-59); by how much cannot be said without data.

**Proposal.** Put the number beside the reader's one in `decisions.md`, and let the page of the case say that the paper's 1.39% is measured against another benchmark and is not what the rebuilt strategy should give.

**How sure.** Of the arithmetic, sure. The range of the correlation is a judgment, so the intercept could be off by 0.2 either way.

#### 4. The lead's two parts of `decisions.md`, against the paper

*How serious: nothing wrong beyond findings 1 and 5.*

"Settled by the lead":

| Point | What I checked | Result |
|---|---|---|
| 1, unlevered portfolio | p. 57: the first portfolio scales the raw weights by their sum each month; the second uses one constant for all months, set to match the benchmark's volatility over the whole sample. Table 2 prints both. | Right, with the reason as corrected below. It also follows from the brief's rule that a constant fitted on the whole sample is never built. |
| 2, benchmark 60/40 | Notes to Figure 1 (p. 48) and to Table 2 (p. 53): 60% stocks and 40% bonds, the paper's second benchmark. Fixed weights of public series, as the brief asks for an alpha. | Right. |
| 3, alpha | p. 52 and the notes to Table 2: the paper tests its claim with the intercept on a benchmark. | Right. |
| 4, series | The clause on whether `bond` is a full return. | Overtaken by the correction; see finding 1. |
| 5, window | p. 57. | See finding 2. |
| 6, sample and first position | With series from July 1926 the first 36 returns end in June 1929, the first weights are dated July 1929 and the first position is held in August 1929. With the paper's data it is February 1929. Publication in 2012. | The arithmetic is right, and my tests fix August 1929. On the first year see finding 5. |
| 7, primary claim T7 | Table 2, panel A (p. 53): 1.39% a year, t 4.44. | Right. The reason `other_series` is the right one of the four. On the note see finding 5. |
| 8, claims kept | All eleven numbers against Table 2, panel A (p. 53) and Table 3, panel B (p. 54). | All match. |

"Correction by the lead":

- The levered portfolio is not the unlevered one times a constant. Right (p. 57): one divides by a sum that changes every month, the other multiplies by one number.
- The paper's bonds are of all maturities with an average duration of 5.6 years, and the paper says longer bonds would weaken its result. Right (note 4, pp. 58-59).
- The engine multiplies the weights by the series as it gets them. Right: I read it in `pot/market/engine.py`, and `test_the_engine_alone_turns_the_hand_worked_weights_into_the_hand_worked_returns` runs it.

#### 5. Two places where a field or a note does not follow the letter of the brief

*How serious: wording. No number of the project changes.*

- **`sample.start_year` is 1929.** The brief says that the field holds the first whole year inside the period of the paper's main result, and that months before the strategy can hold a position stay in the sample. The paper gives its period as January 1926 to June 2010 (p. 57), and only the arithmetic of finding 2 shows that Table 2 begins in 1929. By the letter of the rule the field would hold 1926, with 1926 to 1928 as months without a position. On the project's data nothing depends on it: the first position is held in August 1929 either way, and the engine takes the slope and the average from months with a position. *Proposal:* keep 1929 and say in point 6 of the lead's decisions that the start-up years are left out because the paper's own table leaves them out; or set 1926 by the letter of the rule. My tests fix the own years as 1929 to 2009, so a change of the field needs a new commit of one test.
- **The note of T7 names two reasons, and there is a third.** The brief wants the note to name every reason that makes the primary claim different. It names the benchmark and the bond series. The months differ too: the paper's table runs from early 1929 to June 2010, the project's own years from August 1929 to December 2009. *Proposal:* add one sentence to the note.

#### 6. What happens at a missing return is the project's own rule

*How serious: wording.*

R5 says that a missing return in the window means no portfolio. The paper does not say this. Where it speaks of the assets available at the time (p. 57), I take it to mean the indices of its broad sample that begin later (Table 1, p. 52). The rule is a sound choice and I propose no change, only that R5 say it is the project's. Two things follow from it that a careless build would get wrong, and both are tested: while one asset lacks a full window, no portfolio of the other asset alone is held; and a hole empties the weights of the 36 months after it. The engine stops with an error when weights are missing between the first and the last month of a run, so a hole in the real series would be seen and not passed over.

#### 7. Smaller points of wording

- R8's second sentence, that no cost of trading is taken off, is marked as stated, and its source (p. 51, right column, last paragraph) is about the cost of borrowing. The paper says nothing about the cost of trading. It is true that none is taken off; the basis should say that this is what the paper does, not what it says.
- R3's source names the second paragraph of Appendix A. As I counted while reading, the sentence on the bill rate closes the part on the data, after the paragraphs on the three samples.
- R1 and R2 are marked as stated, and each also holds a choice of the project (the public series; whole years).
- In `decisions.md`, "Series in the paper" says that the bill rate is not a series in the spec. It is one today. The part "Where the paper contradicts itself" lists the average weights of p. 51 (15% stocks and 85% bonds), which contradict nothing. They are a free check: Table 2's volatilities give 3.28 / (3.28 + 19.05) = 0.147 for stocks. The engine reports the average weight of the built portfolio, and with a long-term bond it should come out higher. The gap shows how far the project's bond is from the paper's.

### Checked and found right

R1 (the paper's two series: p. 57 and Table 1, p. 52), R2, R4, R6, R7 and R9, each on the page it names. R10 matches pp. 52-53. A2: divisor n and divisor n-1 give the same weights after R7, which I also ran. A3: a full window before the first portfolio fits the count of months in finding 2. A4, A5, A7, A8 and A9 name the real alternatives. The missing A6 is explained in `decisions.md`. `publication_year`, `sign`, `calendar`, `traded` and `benchmark` do what the rules say.

### The tests

`cases/asness2012/test_breaker.py` holds my own computation of R4 to R10 in plain Python: no window function and no table, so that it shares nothing with the code it checks. It is held against a table worked out by hand, which stands at the top of the file: 80 months from July 1926 with a fall of 20% in October 1929. That month is placed so that one month too early or too late, and a window one month too short or too long, each move a weight that the table fixes.

Today: 2 passed, 29 skipped. Once there is a `signal.py`, all 31 must pass and none may be skipped.

| Test | What it fixes |
|---|---|
| `test_my_own_computation_gives_the_weights_worked_out_by_hand` | My computation against the hand arithmetic. Runs without code. |
| `test_the_engine_alone_turns_the_hand_worked_weights_into_the_hand_worked_returns` | The fields: the 60/40 mix, alpha, the sign, the first month. Runs without code. |
| `test_R5_R6_R7_the_hand_worked_weights_month_by_month` | Every weight of the hand-made table. |
| `test_R6_the_calmer_asset_gets_the_larger_weight_one_to_four` | Volatilities of 4 to 1 give weights of 1/5 and 4/5. |
| `test_R5_no_portfolio_in_the_first_36_months_and_the_first_position_in_august_1929` | Empty weights for 36 months, first weights dated July 1929, first position in August 1929. |
| `test_R6_R7_both_weights_are_positive_and_add_up_to_one` | R6 and R7. |
| `test_R5_one_return_moves_the_weights_of_the_36_months_after_it_and_no_others` (14 cases) | The two edges of the window, for each asset, at the start, in the middle and at the end of the table. |
| `test_R5_the_weights_of_a_month_do_not_wait_for_the_return_of_that_month` | With nothing known after month c, the weights dated c+1 still exist and those dated c+2 do not. |
| `test_no_weight_depends_on_a_later_return` | Later values turned to garbage, and later months taken away. |
| `test_R3_the_bill_rate_moves_no_weight` | Seven other bill rates, one of them unknown. |
| `test_R3_R6_stocks_and_bonds_are_treated_alike` | The two series swapped; two assets with the same returns get half each. |
| `test_A2_the_average_of_the_window_is_taken_off` | A constant added to every return changes nothing. |
| `test_R6_one_over_the_volatility_not_over_its_square` | Stocks twice as volatile: the weight w becomes w / (2 - w). |
| `test_R5_a_missing_return_means_no_portfolio_while_it_is_in_the_window` | One missing return empties both weights for 36 months. |
| `test_R5_no_portfolio_until_both_assets_have_36_returns` | Bonds from January 1926, stocks from July 1926: nothing is held before August 1929. |
| `test_R4_to_R7_every_month_of_a_made_up_market_from_1924_to_2014` | 1,056 months of weights against my computation. |
| `test_the_whole_case_gives_the_hand_worked_returns` | Code, fields and engine together on the hand-made table: returns, slope, alpha, average weights. |
| `test_the_whole_case_on_a_made_up_market_with_years_before_and_after_the_sample` | The same on 1924 to 2014: the slope comes from 1929 to 2009 alone. |

### How the tests were checked

In a scratch folder, with copies of `spec.yaml` and the tests. Nothing of it is committed, and there is no `signal.py` in the checkout.

- **Nine right stand-ins** pass all 31 tests. They are written in different ways: a rolling window then a lag, a lag then a rolling window, a plain loop, windows cut by hand, divisors n, n-1 and n-2, volatility per year, the two-asset formula for equal shares of risk, and one common factor on both volatilities. The tests do not depend on how the code is written. One of these I had written as a wrong version. It was not wrong, since a common factor cancels in R7, and the tests were right to pass it.
- **75 wrong versions of the code** each fail at least one test. The ones the lead named:

| Wrong version | Tests failed, of 31 | Among them |
|---|---|---|
| window one month later, t-35 to t | 25 | the hand-made table, all 14 cases of the edges, the two tests on later returns |
| window one month earlier, t-37 to t-2 | 23 | the hand-made table, 12 cases of the edges |
| 35 months, t-35 to t-1 | 17 | the hand-made table, the first 36 months, 8 cases of the edges |
| 37 months, t-37 to t-1 | 18 | the hand-made table, the first 36 months, 8 cases of the edges |
| volatility of full returns (bill rate added back) | 9 | the bill-rate test, the hand-made table |
| bill rate taken off bonds, as R3 now allows | 10 | the bill-rate test, the test that treats the two assets alike |
| weights that do not add up to one: raw, a fixed multiple, in percent | 10 each | the test of the sum, the hand-made table |
| leverage fitted on all months | 27 | the two tests on later returns, the test of the sum |
| the next month in the window; a centred window | 26 each | the two tests on later returns |
| a shorter window at the start (12 or 35 months) | 14 each | the first 36 months |
| zeros, or half and half, before the window is full | 11 each | the first 36 months |

- The other 59, in groups:
  - *the window:* 35 or 37 months that end in month t, a fixed first date in place of a full window, the first weights a month late, a window that grows without end, returns that count less with age, twelve months in place of 36, a window in days, windows of calendar years, only the data from 1929 on, a different window for each asset;
  - *the bill rate:* taken off both series, added to stocks alone, taken off when the series looks like a full return, needed though not used;
  - *the volatility:* no average taken off, the average of all months taken off, log returns, the absolute deviation, the range, the falls only, a floor, a small number added, a different divisor for each asset, one percent more in every January;
  - *the weights:* one over the variance, in proportion to volatility, the columns swapped, negative, the least-variance mix, divided by the sum of the month before or of all months, bonds fixed at 40%, stocks capped, smoothed, rounded, in single precision, 60/40 or 50/50 or the paper's average weights at all times, one column in place of two;
  - *the timing:* set once a year or once a quarter, lagged a second time by the code, the last month empty or copied, cut to the sample's years at either end, a single wrong month in 1987;
  - *missing returns:* dropped, filled forward, counted as zero, skipped when the raw weights are added up, and weights that wait for the month's own return.
- **Eight wrong values of a field** each fail at least one test: the benchmark as 50/50 or as stocks alone, `judged` as excess or timing, the sign, the first and the last year of the sample, the calendar. Two harmless changes pass: `traded` in the other order, and `rf` out of `series`.

### Traps of this paper

| Trap | What catches it |
|---|---|
| A rolling volatility without a lag uses the month just ended. The engine's own lag makes the code look lagged already. | The hand-made table (the weights dated October 1929), the 14 cases of the edges. |
| The code lags its weights because it forgets that the engine holds the weights of t in t+1. | The same. |
| "Three years" as 35 or 37 months, as days, or as calendar years. | The hand-made table, the edges. |
| A portfolio before 36 returns exist: a shorter window, zeros (which the engine counts as a position in bills), equal weights. | The first-36-months test, the first month of the whole case. |
| The bill rate taken off `bond`, or added back to get full returns. | The bill-rate test. |
| The levered version: a constant fitted on the whole sample. | The test of the sum, the tests on later returns, and the project's cut-off check. |
| One over the variance; the weights upside down; the columns swapped. | The 1/5 and 4/5 table, the test with stocks twice as volatile. |
| The data or the weights cut to 1929 to 2009 because the fields say so. The years after 2009 are the test of the paper. | The market of 1924 to 2014, both as weights and as a whole case. |
| A missing value skipped when the raw weights are added up, which gives a portfolio of one asset at a weight of 1. | The two tests on missing returns. |
| Volatility around the average of all months and not of the window. | The tests on later returns, the edges. |

### What I could not test, and why

- **Anything on real data.** Whether `bond` really is a return over the bill rate, begins in July 1926 and has no holes is for the lead, who may look at the data.
- **Finding 2.** No number in the paper and no check on data can tell the two readings apart.
- **A volatility of zero.** The rules do not say what happens when all 36 returns of an asset are equal. Real returns of a stock market or of a long bond do not do that, so no test fixes it.
- **A hole in the middle, as a whole case.** The engine refuses such a run, so only the weights are tested there.
- **The t-statistic, the split at the year of publication and the verdict.** They are the judge's part. No test of mine fixes `publication_year`.
- **The paper's own benchmark and its levered portfolio.** The project builds neither.
- **The tolerance.** Two numbers count as equal within 0.000000001. All nine right stand-ins are far inside it. Code that is right and still further off would have to be shown to me.

### Where the role page and the brief did not fit

1. The role page forbids `targets.yaml` and `decisions.md`, and the brief asks the breaker of a market paper to check both. I followed the brief. A breaker who has read the claims is no longer blind to them. For a strategy of one formula I do not think it changed a test, but the role page should say which rule holds for market papers.
2. The role page's list of where mistakes live is that of stock papers: fiscal years, companies, stocks that come and go. For a market paper the list is another: the two edges of each window, the first month with a position, which series are returns over the bill rate, weights that must add up, one series that begins later than another, and the years outside the sample's fields.
3. The brief asks for made-up data built with the helpers that the made-up cases and the project's tests use. The made-up cases have no test files, and the role page does not allow the folder `tests/`. I opened three files there, named at the top.
4. The role page says that the paper stays in front of the breaker. In a long session it does not (see "One limit" at the top). Notes with page numbers, taken while reading, carried the second half of the work.
5. `check-case` runs no case tests while there is no `signal.py`, so no command of the project runs the breaker's file at the freeze. I ran it by hand.
6. The brief's rule for `sample` does not say what to do when the paper's own table leaves out the start-up years without saying so (finding 5).

## Stage two

Written by another breaker than stage one, with `signal.py` and `test_signal.py` there. The checkout was at commit `41ee85c`.

### What I read and what I ran

- **Read.** The brief for this stage, `docs/roles/breaker.md`, `docs/writing-a-case.md`, this file, `spec.yaml`, `signal.py`, both test files, `protocol/market_rules.yaml`, and the code of `pot/market/` and `pot/synth/market.py`. The paper, whole, once. Its SHA-256 is the one in `paper.yaml`; `check-case` could not compare it, because the copy is not in this checkout.
- **Against the role page.** The role page forbids `decisions.md`. I printed it by mistake and saw its first lines and the first point of "Settled by the lead"; I read no more of it and did not open `targets.yaml`. So I cannot say whether the lead's settling of the stage-one findings is complete, only that `spec.yaml` now holds the changes proposed in findings 1, 6 and 7 (the parts on R3 and R8).
- **Ran.** The case's tests, `check-case`, the battery, `run-synth`, and 82 wrong versions of the code in a scratch folder. Nothing on real data, and no file under `data/`.

### Findings

In order of weight. All are open until the lead settles them.

#### 1. The guard against a volatility of zero does not always work, and no rule covers the case

*How serious: the code does not do what its comment says. No effect on real returns that I can think of. How sure: certain; there is a failing test.*

**What happens.** The code leaves the weights empty when the volatility is not above zero. But the rolling deviation carries a rounding error from the returns it has seen before. When 36 equal returns follow other, varied ones, the result can be about 0.000000001 and not 0. The guard lets that through, and the asset that did not move gets a weight of nearly 1. In 2,000 made-up tables with 40 equal returns in a row in one asset, 149 (7%) had such a weight, whether the equal return was zero or not. The coder's test misses it, because its bonds are flat from the first month on.

**Judgment of the choice itself.** Leaving both weights empty is right.
- *The rules:* R6 wants one over the volatility, which does not exist here, and wants both weights positive. All in the flat asset (the limit of the formula) gives the other a weight of zero, and keeping the last weights or using half and half is a rule of its own. None of them is in R5 to R7.
- *The paper* (p. 57) says nothing about it.
- *The engine:* an empty weight inside the run stops it with an error, so the fault in the data is seen. Without any guard the code would return one empty weight and one of zero, which the engine treats in the same way. At either end of the data the run is only shortened.

**Does it matter?** Only if stocks or long bonds had the same return over the bill rate 36 months in a row. That would be a fault in the data. But it is just the fault the guard is there for, and with a weight near 1 the engine does not stop.

**Proposal.**
- Add to R5, as the project's own rule: "If the 36 returns of an asset are all equal, its volatility is zero and there is no portfolio for month t: both weights are empty."
- Change the guard so that it looks at the returns and not at the rounded deviation: the highest of the 36 returns must be above the lowest. I tried this in the scratch folder: all 54 tests pass.

**Test.** `test_stage_two_R5_R6_a_volatility_of_zero_gives_no_portfolio`, four cases. The case `mkt-0.01` fails on the code as it is. It is marked as an expected failure, because no rule asks for it yet; the mark is strict, so the test will fail as soon as the code is right, and the mark must then be taken off. `check-case` counts it as "1 skipped".

#### 2. Fourteen wrong versions of the code passed every test

*How serious: the tests were weak. The code is right in all these points. Closed by the new tests below.*

Three of the holes could have mattered on real data: nothing tested a year after 2014, a return of exactly zero, or a volatility below 0.5% a month, which a government bond may well have.

#### 3. The stage-one tests on the bill rate can no longer fail for the reason they were written

*How serious: a test is weak. Closed by a new test.*

The stage-one tests load the code's data through `case_view`, which passes on only the series in the field `series`. Since `rf` left that field, the code never sees it, and changing it proves nothing. A version that takes the bill rate off bonds whenever it is there passes all 31 stage-one tests. The coder's test of R3 does catch it, because it gives the table to the code directly. In a real run the code cannot see `rf` either.

#### 4. What the battery does and does not show

*How serious: nothing to change in the case. Worth knowing when "5 checks passed" is read.*

| Check | Result | What it is worth here |
|---|---|---|
| lint | no findings | Right. |
| truncation | 0 of 60 comparisons failed, 0 of 68,132 numbers changed | Passes for the right reason: it compares real numbers, and it fails on versions that use later returns. |
| poison | 0 of 120, 0 of 136,264 | The same. |
| frozen | 0 of 1, 0 of 2,988 | The same. It does not see a window that reaches one month ahead, but the two checks above do. |
| null market | mean t -0.24 and -0.20, bound 0.55 | Passes, but says little about this strategy. |

The made-up stocks and bonds of the battery are equally volatile, so the weight in stocks stays between 0.38 and 0.62 and the strategy is close to half and half. Weights turned upside down, one over the variance, a fixed 50/50 and even a window that holds next month's return pass the null market as well. Of the 82 wrong versions the battery fails ten. In particular it cannot see whether month t is in the window (A1), since both readings are free of look-ahead. That rests on the tests of the case alone, and they fix it.

`run-synth` gives a monthly average of -0.0004 (t -1.38). It plants a trend, which this strategy does not look for, so the number means nothing.

#### 5. Which holes in the data are seen

*How serious: a remark on finding 6 of stage one, which says that a hole in the real series would be seen.*

That holds from the 37th month on: I tried holes in several places, and the engine stops. It does not hold in two places. A hole among the first 36 months only moves the first position to a later month (a hole in November 1926 moved it from February 1929 to January 1930), and a missing last month ends the run a month early. Neither gives an error. The sealed run refuses if the last month is missing. Nothing refuses a late start, but the record shows the first month.

**Proposal.** When the check run is read, see that `first_month` is 192908, the month that series from July 1926 must give.

### The code against the rules, line by line

| Rule | Line | Result |
|---|---|---|
| R1, R2, R3 | the table of `mkt` and `bond` | The two series as they are, all months, no bill rate. |
| R4 | none | Right: the row of month t is not shifted again, and the engine holds it in month t+1 (`held` in `pot/market/engine.py`). |
| R5, A1, A2, A3 | `rolling(36, min_periods=36).std(ddof=1).shift(1)` | Months t-36 to t-1, divisor n-1, empty unless all 36 are there. The own month's return is neither used nor needed. |
| R6 | `1.0 / volatility` | Right, each asset on its own. The `where` is the coder's addition: finding 1. |
| R7, A4 | division by the plain sum | Adds up to 1. The sum is empty if either asset is, so one asset is never held alone. |
| R8 | none | A new row every month, no cost taken off. |
| R9, R10, A5, A9 | fields of `spec.yaml` | The engine builds 60/40, takes the slope from 1929 to 2009 and subtracts it. The average over those years is the intercept of the regression. |

Apart from the guard, no line does something that no rule asks for, and no rule is left out. Against the paper (p. 57): the formulas for the weight, for the scaling of the first portfolio and for the monthly return are what the code and the engine do. I read the dates of the appendix as stage one did, and propose no change to A1.

**Timing.** No later return is used. The weights dated t use returns up to t-1, a month less than an investor would have. With series from July 1926 the first weights are dated July 1929 and the first position is August 1929; the last position is the last month of the data.

**An old large return** leaves a trace in the rolling deviation after it has left the window. For a return of 50% it is smaller than 0.000000000000001 in the weight, so it does not matter.

### The wrong versions

One change each, 82 in all; two right versions (the code as it is, and divisor n) pass. Before the new tests 68 were caught and 14 passed. Now all 82 are caught.

| Passed every test before | The new test that catches it |
|---|---|
| data used only up to 2014; only up to 2020 | `test_stage_two_R4_to_R7_every_month_from_1926_to_2025` |
| a bond return of exactly zero taken as missing | `test_stage_two_R5_a_return_of_exactly_zero_is_a_return` |
| a floor under the volatility: 0.5%, 0.2%, 0.1% and 0.01% a month | `test_stage_two_R6_no_floor_and_no_ceiling_on_a_volatility` |
| a ceiling of 20% on the volatility; returns cut at plus and minus 50% | the same |
| no weight above 95%; none above 99% | `test_stage_two_R7_no_limit_on_a_weight` |
| volatility of zero: the guard on bonds only; the last weights kept; all in stocks when stocks are flat | `test_stage_two_R5_R6_a_volatility_of_zero_gives_no_portfolio` |

Caught before, in groups:
- *the window:* one month later or earlier, reaching into next month, centred, 12, 24, 35, 37 or 60 months, 24 or 35 returns enough, growing without end, older returns counting less, one missing return allowed;
- *the deviation:* variance, no average taken off, the average of all years, mean and median absolute deviation, falls only, log returns, three-month returns, another divisor for each asset;
- *missing returns:* dropped, filled forward or back, counted as zero, the own month's return needed, a stock return of zero taken as missing;
- *the data:* only from 1927 or from 1929, only to 2009 or to 2012, returns cut at 30% or at the outer 1% of all years, the bill rate taken off;
- *the volatility:* a floor of 1%, ceilings of 10% and 15%;
- *the weights:* not scaled, a target volatility, one constant for all years, the sum of the month before, the sum without the missing asset, in proportion to volatility, columns swapped, limits at 85% and 90%, stocks at most 60%, rounded, single precision, 1% leverage, 60/40, 50/50;
- *the timing:* lagged again, one month early, zeros before the start, the last weights kept over holes, set once a year or once a quarter, smoothed, no new weights from 2015, next month's return needed;
- *a volatility of zero:* no guard, the guard on stocks only, a small number in place of zero, all in bonds when bonds are flat.

### The new tests

Twelve cases in six tests, all at the end of `test_breaker.py` and all with `stage_two` in their names. No test of stage one was changed. The five named in the table above, and `test_stage_two_R3_the_code_itself_ignores_a_bill_rate_it_can_see` (finding 3).

Today: 53 passed and 1 expected failure (finding 1), of 54: 11 of the coder's, 31 of stage one, 12 new. The top of `test_breaker.py` still says 31, which was right at the freeze.

**The coder's own tests** test the rules and not the code: 60 of the 82 wrong versions fail at least one of them, without the breaker's tests.

### What I could not test, and why

- **Real data.** Whether the two series are whole, are returns over the bill rate and begin in July 1926.
- **A1.** As stage one says: nothing in the paper's numbers can settle it.
- **The lead's settling in `decisions.md`,** which I did not read.

### Verdict

**accepted**. No finding changes a weight on returns that vary. Finding 1 should be settled before the case is frozen, since a change of `signal.py` after that is no longer free.
