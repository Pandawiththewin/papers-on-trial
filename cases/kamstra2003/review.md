# Review: kamstra2003

## Stage one

Written before any code existed. A market paper has one reader, so the breaker is also its second reader here.

**Read:** the brief for the first stage of a market paper, `docs/roles/breaker.md`, `docs/writing-a-case.md`, the engine under `pot/`, the made-up market cases `cases/toy_*` (format only), this case's `spec.yaml`, `paper.yaml`, `targets.yaml` and `decisions.md`, and the paper, whole, once. The role page keeps `targets.yaml` and `decisions.md` from the breaker; the brief for market papers asks the breaker to check them, and I followed the brief. Nothing from the web, no other paper's case, no history of the repository, no real data, no result of the project.

**Page numbers** are the printed ones, 324 to 343.

**The paper's printed results are not repeated here,** because the coder may read this file. Claims are named by their ids in `targets.yaml`.

**The freeze** is the commit that adds this file and `test_breaker.py`. Stage two starts from it and will name it here.

**In short:** I found no rule that is wrong and no field that does something other than its rule. The month ends chosen for the two moves are the ones the project's rule for coarser data gives, though the paper's own way of counting months would give the other pair. On the two points the reader left open, the paper supports returns in each market's own currency and is explicit that they leave out dividends. F1 to F4 each propose a change of wording, and F3 a new open point as well.

### Findings about the rules

Every finding is open until the lead settles it.

#### F1. The months in which each market is held (R4, A1, the lead's decision 1)

*What I checked.* The project's rule for data coarser than the paper's: the position changes at the month end nearest to the paper's day. The paper moves everything at the two equinoxes (p. 338) and fixes the seasons by date: the northern fall and winter begin on September 21 and the southern on March 21 (p. 333, footnote 9).

*What I found.* From the close of September 20 it is 10 days to the end of September and 20 days back to the end of August. From the close of March 20 it is 11 days to the end of March and 20 days back to the end of February, in a leap year too. Any day of change from the 17th of the month on has the end of its own month nearest, so the result does not hang on whether the move is counted on the 20th or the 21st, or on the true day of an equinox. R4 and the choice in A1 are what the rule asks for, and the comment at the top of `spec.yaml` that the rule requires is there. About 21 days of a year the case is in the other market than the paper's strategy: September 21 to 30 and March 21 to 31.

*Does the paper allow another reading of the months?* Yes, one. Where the paper itself works with calendar months, it counts the month that holds the equinox as the first month of autumn: the text that introduces the figures of average monthly returns (pp. 327-328) and the order of the months in Figures 2 to 5 (pp. 329-332) begin the year with September for the northern markets and with March for the southern ones. The note on how the strategy's returns were computed (p. 338, footnote 15) speaks only of the half-year returns of each index. A reader who carried the paper's monthly habit over to the strategy would hold Sweden from September to February and Australia from March to August. That is A1's second option, one month earlier than the case.

*What speaks for the case's reading.* The strategy itself is stated with the equinoxes (p. 338), the seasons are defined by day (p. 333, footnote 9; p. 334, footnote 10), and the paper's data are daily. So the paper's strategy moves on a day, and the project's rule then fixes the month end.

*How sure.* Sure that the case follows the project's rule. Fairly sure that the dated move is the paper's strategy. Sure that the paper's monthly habit exists, because it is in the text and on the axes of four figures.

*One more thing the lead should know.* The two monthly readings differ in two months of twelve, September and March. By the paper's own figures of average monthly returns they would not have earned the same in the paper's sample, and neither would the paper's own dated move. I read those figures by eye only. The direction and my rough sizes are in my report to the lead and not here, for the reason given at the top. They are no ground for choosing: the rule decides, and a version is never chosen by how well it did.

*How serious.* Nothing is wrong in the rules. Only the wording of A1.

*What I propose.* Keep R4 and A1's choice. Add one sentence to A1's reason: the paper's own monthly figures count September and March as the first months of autumn, which would give the second option, and the project's rule for coarser data, not a judgment of fit, decided between them. The site should say that the case moves 10 to 11 days after the paper does.

#### F2. The currency of the paper's returns (A4, the lead's decision 6)

*What I checked.* Every page for a currency, an exchange rate, a conversion, or the home country of the investor.

*What I found.* There is none, also not in the strategy section (p. 338) or in the closing section. The paper does not state a currency. But what it does say fits only returns in each market's own currency:

- Footnote 7 (pp. 326-327) describes what the data show on a day without trading: the index value of the day before is repeated, so that day has a return of zero. The authors removed such days, and they add that dropping every day with a zero return instead gives the same results. An index turned into another currency day by day would not behave so: on a closed day it would show the move of the exchange rate, not a zero.
- Table 1 (p. 327) names, for every country, the index of its own exchange.
- The strategy section puts the returns of the two indices side by side with no word on what a change between the two currencies would add (p. 338).

*How sure.* Fairly sure, not certain. It is an inference from footnote 7; no sentence says it.

*What it means for the case.* Under `timing` the judged return of a month is one half of the Swedish return less the Australian one, with a plus sign in the months in Sweden and a minus sign in the others. In US dollars this holds one half of the move of the krona against the Australian dollar, which the paper's numbers do not hold. The US bill rate, taken off both series, drops out, because the weights less the average weights add up to zero.

*How serious.* The rules are not wrong: A4 already says that the dollars follow from the data and are not a reading of the paper. Only its reason is weaker than the paper allows.

*What I propose.* Reword A4's reason: the paper names no currency, but its footnote 7 fits only index values in their own currency, so the paper's returns are most likely in local currency and the case's US dollars are a difference forced by the data. Keep T1 as `different` with `other_series`. For the lead to weigh: the description of the public country file in `pot/public/french.py` (`countries`) says that the file also holds tables in local money. A series from those would take away the currency difference, though not the other index and not the dividends. The brief fixes the `country_` series as dollar returns, and I have not seen the file.

#### F3. Dividends (R1, A4, the lead's decision 6)

*What I found.* On the paper's side this is not open. The paper says that its index returns leave out dividends in the text on the data (p. 327), in the note to Table 2 (p. 328) and in the notes to Tables 4A to 4C (pp. 336-337). Only for the US indices it adds that returns with dividends lead to much the same regression results (p. 327); that says nothing about the strategy. R1 records it.

*What is open* is the project's side. Nothing that I may read says whether the `country_` series include dividends; the registry calls them dollar market returns. If they do, the difference need not be noise around zero. Firms of one country tend to pay their dividends in a few months of the year, and the strategy holds each market in fixed months, so dividends can add to one half-year more than to the other.

*How sure.* Sure about the paper. I cannot say anything about the project's series.

*How serious.* An open point is missing: A4 covers the currency only.

*What I propose.* Add dividends to A4, or add an open point of its own: the paper's returns are without dividends (stated), the project's are as the public file has them, and the choice is forced by the data. The note of T1 already names the difference.

#### F4. The years, and the period of the printed numbers (A3, the lead's decision 4, the note of T3)

*What I found.* 1983 to 2000 follows the project's rule: the Swedish index begins on 1982-09-15 and both end on 2001-12-18 (p. 328, Table 2), so 1982 and 2001 are not whole. The paper gives no months for its strategy; it says only that the investor starts in the early 1980's (p. 338). The months in `targets.yaml`, September 1982 to December 2001, are the reader's inference from Table 2.

The printed numbers support that inference. T3 equals the mean of T2 and T4 within the rounding of the printed digits. That must hold when the three numbers cover the same period, because the allocation that follows the effect and the one against it together hold each index for a whole year. The mean of the two countries' average returns over each index's own period (p. 335, Table 3) differs from T3 by more than rounding. So the three strategy numbers most likely share one period, and it does not begin with the Australian index in 1980.

*How sure.* Fairly sure.

*How serious.* Only the wording of a secondary claim's note.

*What I propose.* In the note of T3, replace the remark that the means may cover each index's own period by this: T3 equals the mean of T2 and T4, so the three share one period, most likely the one that Table 2 gives for both indices together. `decisions.md` notes the gap to Table 3 as unexplained; this would explain it.

#### F5. Which word says why T1 is different (the lead's decision 5)

Two of the four words apply. `other_series`: the currency (F2), another index, and perhaps dividends (F3). `finer_data`: the paper moves on a day, and the case 10 to 11 days later (F1). The note of T1 names both, as the rule asks. Which is the larger cannot be known without daily returns of the two local indices, which the project does not have. I am not sure either way and propose no change. See also the end of this stage: because T1 is `different`, no check of the project will show how far the case is from the paper.

#### F6. The fields against the rules: nothing found

`traded`, `benchmark`, `judged: timing`, `sign` and `sample` do what R3, R5 and R6 say. The paper sets its strategy against a neutral portfolio of constant weights in the same two markets (p. 338), which is the first case of the project's rule on what is judged, so `timing` is the measure that rule gives. I worked a year of made-up returns by hand and ran it through the engine with my own weights: the judged return of every month is the strategy's return less one half of each market's, because each market is held in six months of every whole year, so that the average weights of 1983 to 2000 are exactly one half each (216 months, 108 in each market). On 38 years of the project's made-up market the same holds to twelve decimal places. Month by month this judged return is exactly one half of the return of the paper's long-short variant (T6), so the choice between the two versions of the strategy that the paper reports cannot change a t-statistic. The average weights do depend on `sample`: two small tables that stop or begin inside the paper's own years give 0.6 and 0.4, and the tests fix both ends. `publication_year` is the year of the journal issue named in `paper.yaml`. With two moves a year the strategy reaches the project's least number of position changes after publication, 20, within ten years.

#### F7. The rules against the pages: nothing found

- R1: the two indices, value-weighted and without dividends, are on p. 327 (Table 1 and the text); the pair is the one of p. 338.
- R2: the dates are those of footnote 9 (p. 333). `stated` is right.
- R3: p. 338. That the seasons of the strategy are those of footnote 9 is an inference, so `translation` is right. The source could also name footnote 9 (p. 333) and footnote 15 (p. 338). Only the wording.
- R3 holds the market through fall as well as winter, although the paper expects low returns in the fall (pp. 326, 334). That is how the paper states its strategy (p. 338), and `decisions.md` says so (choice 4). No change.
- R5: the strategy uses nothing but the calendar (p. 338).
- R6: the comparison with one half in each index and the neglect of trading costs are on p. 338 and in footnote 15.
- A2: the other pairs are described in words only (pp. 338-339, footnote 16). A5 and A6: the paper's neutral portfolio is built from average returns of the two indices, which fits constant weights.
- The open points name the real alternatives, except that dividends have none (F3).

#### F8. The copied claims: nothing found

All six values in `targets.yaml` are the ones printed on p. 338; the minus sign of T5 is the project's, and its note says so. The numbers of Tables 3, 4B and 4C that `decisions.md` quotes are the ones on pp. 335 and 337, signs included (checked on the pictures of the pages, since the text layer of the file drops minus signs). The paper prints no t-statistic for the strategy, so none is missing.

### The tests

`test_breaker.py` holds my own computation of the weights, `my_weights`: it takes the two dates of R2, moves each to its nearest month end by counting days, and gives every row the market of the last move made by the end of the row's month. Beside it stand two tables typed by hand: 36 rows one by one, and the market by calendar month. 49 tests in all. Five need no code and pass today: the first one below and the four runs named `engine_alone`. The other 44 wait for `signal.py`; while there is none they are skipped, so that the project's run of all case tests does not fail before the code exists. With a `signal.py` in the folder none is skipped.

1. `test_R4_the_breakers_own_computation_agrees_with_the_tables_typed_by_hand`: my computation against both hand tables, on three years, on 52 years and on four stretches far from the paper's years.
2. `test_R4_three_years_row_by_row`: September 1982 to August 1985, every row typed by hand.
3. `test_R4_fifty_two_years_of_the_projects_made_up_market` (2 seeds): January 1975 to December 2026 from `make_market`, every row against my computation and against the table by month.
4. `test_R2_the_seasons_are_the_same_in_every_year` (4 starts): 30 months each from July 1926, November 1974, January 2027 and June 2040.
5. `test_R4_R5_the_first_row_is_set_by_its_own_month` (12): data that begin in each month of the year.
6. `test_R4_the_last_row_has_both_weights` (12): data that end in each month of the year.
7. `test_R3_all_the_money_is_in_exactly_one_market`: only 0 and 1, the two add up to one, six rows of every year for each market.
8. `test_R5_no_return_changes_a_weight`: nine tables of returns on the same dates, among them another market, the returns turned upside down and blown up, the two markets' returns exchanged, all zero, none at all, one market missing, every other month missing.
9. `test_R4_the_month_of_a_row_decides_not_its_day` (6): the one date of each month on the first, the 15th, the 20th, the 21st, the last weekday or the last day.
10. `test_R5_weights_do_not_depend_on_where_the_data_begin_or_end`: 1 to 13 months cut off at either end.
11. `test_R3_R4_R6_the_year_2000_worked_by_hand` (engine alone, whole case): 13 months of typed returns; the market held, the strategy's return, the neutral mix and the judged return of every month worked by hand.
12. `test_R6_the_average_weights_are_those_of_the_papers_own_years_at_their_end` (engine alone, whole case): data from July 2000 to March 2001. Fixes `sample.end_year`.
13. `test_R6_the_average_weights_are_those_of_the_papers_own_years_at_their_start` (engine alone, whole case): data from October 1982 to May 1983. Fixes `sample.start_year`.
14. `test_R6_what_is_judged_is_the_strategy_less_one_half_of_each_market` (engine alone, whole case): 38 years; judged equals strategy less mix, the average weights are one half each, and there are two moves a year, first held in April and in October.

**How I checked the tests.** In my scratch folder I wrote four stand-ins that follow the rules, each written in another way (by the row's month; by the month after it; with true and false and the columns in the other order; with whole numbers), 53 wrong versions of the code, and 11 changes to the fields of `spec.yaml`. Every right stand-in passes all 49 tests with none skipped. Every one of the 53 wrong versions fails at least one test. Nine changes to the fields that alter what is judged (`judged`, `sign`, the benchmark's weights, either end of `sample`) each fail at least one test, and two that alter nothing (the order of `traded`, the order inside `benchmark`) pass. No stand-in is committed, and there is no `signal.py` in the checkout.

The project's look-ahead battery, run in the scratch folder on its made-up market, stopped 9 of the 53 wrong versions and let 44 through. That is as it should be: the battery looks for the use of later data, and a wrong month, a swap of the two countries or a sum other than one uses none. For this paper the tests are the only check of the months.

**Three things in the tests that the lead may find too strict,** and may tell me to change:

- Weights must be exactly 0 and 1 (R3). A version that is off by a billionth fails.
- A row counts by its calendar month on whatever day it is dated (R4). A version that applies the dates of R2 to the day of the row is right on month-end dates, as the public files have them, and fails on data dated early in the month.
- Tests 12 and 13 fix the two ends of `sample`. If the lead changes the years, these two are rewritten.

### Traps of this paper, and what catches each

Where many tests catch a trap, the most direct are named.

- **One month early** (Sweden earns September to February). The paper's own monthly habit invites it (F1). Caught by `test_R4_three_years_row_by_row`, `test_R4_fifty_two_years_of_the_projects_made_up_market` and `test_R3_R4_R6_the_year_2000_worked_by_hand`.
- **One month late** (Sweden earns November to April), for example when the code shifts the weights although the engine already does, or reads the months that R4 names for the returns as months of rows. Same tests.
- **Only one of the two moves early or late.** Four versions tried. Same tests; `test_R3_all_the_money_is_in_exactly_one_market` also sees that the rows of a year are not six and six.
- **The two countries swapped.** The paper's second strategy, the one against the effect, is exactly this, and the seasons of the two halves of the world are opposite. Same tests.
- **Both markets at once:** a month split by days (A1's third option), both held in the row of September, both held in the northern winter. Caught by `test_R3_all_the_money_is_in_exactly_one_market` and the row-by-row tests.
- **Weights that do not add up to one:** the paper's long-short variant (one market bought, the other sold short), the same around the neutral mix (plus and minus one half), half a position, a month in cash, winter without fall (which the paper's own story invites), Sweden or cash. Caught by `test_R3_all_the_money_is_in_exactly_one_market` and the row-by-row tests.
- **Weights that add up to one but are not all or nothing** (three quarters and one quarter), or the neutral mix itself, or one market held always. Caught by the row-by-row tests.
- **A weight that depends on a return:** a weight left empty where a return is missing, a momentum rule on top, staying out after a loss, a position scaled by past volatility, the direction chosen from the whole sample's averages. Caught by `test_R5_no_return_changes_a_weight`; the first of these by nothing else. The battery catches only the last.
- **The first month of the data:** nothing held until the first move, a market by default until then, rows counted from the first or the last row instead of read from the date, a first row left empty, weights only from 1983 on or only inside the paper's own years. All are caught by `test_R5_weights_do_not_depend_on_where_the_data_begin_or_end`. All but the last two are also caught by `test_R4_R5_the_first_row_is_set_by_its_own_month`, and the last two by `test_R4_three_years_row_by_row` and `test_R6_the_average_weights_are_those_of_the_papers_own_years_at_their_start`.
- **The last row:** the helper `month_of_year(data, ahead=1)` has no value there, so the row comes out as Australia whatever its month, or empty, or with nothing held, or as a copy of the row before. Caught by `test_R4_the_last_row_has_both_weights` and `test_R5_weights_do_not_depend_on_where_the_data_begin_or_end`. The battery does not see it: it empties later values but keeps every date.
- **The dates of R2 applied to the day of a row,** or to the day of the year. Caught only by `test_R4_the_month_of_a_row_decides_not_its_day`.
- **Calendar slips:** February treated differently in a leap year, the month after November computed as month 0. Caught by the row-by-row tests; the hand table of three years holds a leap year.
- **Years:** right only in the years of the public file, or no move after the paper's data end. Caught by `test_R2_the_seasons_are_the_same_in_every_year`; the first of these by nothing else.
- **The two names exchanged late in the data.** Caught by `test_R4_fifty_two_years_of_the_projects_made_up_market` and `test_R6_what_is_judged_is_the_strategy_less_one_half_of_each_market`.
- **Shape:** the column named `country_Australia` in full, one series instead of a table, dates at the start of the month, a series asked for that the spec does not declare (the bill rate). The engine refuses all four, so nearly every test that needs the code fails; the battery stops them too.
- **Fields:** `judged: alpha` or `excess`, `sign: -1`, other weights in `benchmark`, other years in `sample`. Caught by the tests of the whole case, tests 11 to 14, which fail even before there is code; a change of one end of `sample` is caught by test 12 or test 13 alone.

### What I could not test, and why

- **Anything on real data,** by instruction. Two things there matter for this case. First, whether both public series have every month from December 1982 to December 2000: only then are the average weights exactly one half, and only then is `timing` the plain difference from the neutral mix. Second, whether the public file really names Australia in the shortened way; I saw it only in the project's own made-up copy of the file's layout.
- **The currency and the dividends of the public series.** They are in the project's data notes, which the breaker does not read. F2 and F3 say what the paper supports.
- **Which monthly reading is closer to the paper's numbers** (F1). That needs daily returns of the two local indices, which the project does not have. The check run will not show it either: a primary claim marked `different` is not compared with the paper, so neither the months nor the dollars nor the dividends can be validated against T1.
- **The engine beyond my examples.** Its shift by one period and its `timing` arithmetic agree with three small tables worked by hand and with 38 years of made-up data. That is a test, not a proof.
- **What is not in the copy.** The paper points elsewhere for the other pairs of countries (pp. 338-339, footnote 16), and it refers to a separate appendix that was not fetched (`paper.yaml`). No rule of this case rests on either.
- **The code.** There was none.

## Stage two

Written with the code in sight, by another breaker than stage one.

**Read:** `docs/roles/breaker.md`, `docs/writing-a-case.md` (the parts on market cases), the engine under `pot/market/`, the code that builds the public series under `pot/public/` (code only), `pot/synth/market.py`, `protocol/market_rules.yaml`, this case's `spec.yaml`, `paper.yaml`, `signal.py`, `test_signal.py`, `test_breaker.py` and stage one above, and the paper, whole, once. Of `decisions.md` I saw the headings only, and I did not open `targets.yaml`, as the role page asks; `check-case` was run whole, as the brief asks. So I did not check the lead's reasons in `decisions.md` or the copied claims. No real data, no file under `data/`, no web, no `git log`; for that last reason I cannot name the commit of the freeze here.

**In short:** the code does what R1 to R5 say, and nothing else. I could not make it fail. What I found are three holes in the tests, closed by new tests, and two things to know when the results are read.

### The code against the rules

| Rule | Where | Result |
|---|---|---|
| R1, R3 | the last line: one column for each market, 1 or 0, the second is one less the first | as the rules say |
| R2, R4 | `NORTH_ROWS` and `month_of_year(data)` with no `ahead` | the six rows R4 lists. The engine makes the one shift, so Sweden earns October to March |
| R4, last row | the row's own month is used, so the last row cannot be empty | as the rule says |
| R5 | no series is read at all | no return can matter, and the first row has weights |
| R6 | not in the code, and the comment says so | done by the engine from the fields |

- **Row dates.** Only the month of a row counts, so rows dated on the last trading day, or on any other day, are right. The engine refuses a monthly calendar with a month missing or double.
- **What the engine does with the weights.** It moves them one row, leaves out the first row, which has no weight before it, and refuses a hole between the first and the last complete month. The last row's weight earns nothing in the run.
- **The fields.** `traded`, `benchmark`, `judged: timing`, `sample` and `sign: 1` give the strategy less one half of each market in every month, which is what R6 says is judged. `timing` takes off the average weights and not the field `benchmark`; the two agree here because each market is held half of the time (see S5).
- **The rules reworded after stage one** (A1, A4, the new A7, the source of R3) agree with the pages they name. The footnote 7 named in A4 runs on to p. 327. Only the wording; no change is needed.

### Findings

#### S1. No test saw the year of publication

*What happened.* With `publication_year` changed to 2000, 2002 or 2010 every test and the battery passed. The field decides which months count as after publication, so a slip there would change the main result without a sign.

*How sure.* Sure. The value in the spec, 2003, is right: it is the year of the issue.

*How serious.* A weak test. *Settled* by the new test `test_stage_two_the_year_of_publication`.

#### S2. R5 was tested in 1980 to 1995 only

*What happened.* A version that leaves the market after a crash, but only after 2003, passed every test and the battery. So did versions that leave a weight empty where a return is missing, only after 2000 or only before 1980.

*How sure.* Sure. The code is not affected: it reads no return.

*How serious.* A weak test. *Settled* by the new test `test_stage_two_R5_no_return_changes_a_weight_in_any_year`, on 1975 to 2026.

#### S3. Very short tables were hardly tested

*What happened.* A version that puts everything in Australia when the table has one row, or fewer than five, passed every test and the battery. The coder tests a table of one row for July only, where Australia is right.

*How sure.* Sure. It cannot matter on the real data, which are long.

*How serious.* A weak test, and a small one. *Settled* by the new test `test_stage_two_R4_R5_a_table_of_a_few_rows_is_enough`.

#### S4. The battery passes, but for this case it says little

- **Truncation and poison** compare weights after later returns are emptied or spoiled. This code reads no return, so nothing could change. The pass shows that no return is used and says nothing about the months.
- **Null market.** The two averages, without and with a premium, are the same to two decimals, because under `timing` the two weights less their averages add up to zero and both markets get the same premium. The second run therefore adds nothing for a rule that is always wholly invested. It is not useless for the fields: it stops `judged: excess`. The swapped countries and every wrong month pass the check.
- **Frozen** is a check of the engine's constants. It passes for the right reason.

No check passes wrongly. But the battery stopped only 20 of my 77 wrong versions, so the tests must cover the rest, and with the new ones they do: all 77 fail.

*How sure.* Sure. *Proposal:* no change to the case. The site should not offer the battery's pass as evidence that the months are right.

#### S5. The average weights are one half only while the paper's own years are complete

*What happened.* On made-up data that begin in April 1984 the average weights are 0.495 and 0.505, and the engine says nothing. A hole inside the data is refused; a late start is not. From December 1982 on, the own years have 216 months and the averages are exactly one half.

*How sure.* Sure of the engine. I do not know where the real series begin.

*How serious.* Nothing is wrong in the case. *Proposal:* when the check run is done, read its number of months for the paper's own years. It must be 216. If it is not, `timing` is not exactly the plain difference that R6 and A6 describe.

#### S6. The series are returns beyond the US bill rate

*What I found.* The code that builds the `country_` series takes the US bill rate off each. In what is judged this drops out, as stage one says, because the weights less their averages add up to zero. In the strategy's own return and in that of the neutral mix it does not.

*How sure.* Sure, from the code.

*How serious.* Nothing is wrong in what is judged. *Proposal:* do not set the level of the strategy's or of the neutral mix's return beside the paper's levels without saying so. Only the difference between the two is free of the bill rate.

### The coder's tests

They test the rules and not the code: each has its numbers from the rules, and the wrong months, the swap, both markets held and sums other than one all fail them. Alone they miss 22 of the 77 wrong versions: slips in leap years, years far from 1990, the day of a row, most ways of using a return. `test_breaker.py` catches all 22. No change is needed.

### What I tried

In a scratch folder, one change each, every version run against `test_signal.py`, `test_breaker.py` and the battery:

- **Four right versions** written in other ways, and one harmless change of a field (the order of `traded`). All pass the tests. One of the four counts rows from the month of the first row; since a monthly calendar cannot have a hole, it is the same rule.
- **77 wrong versions of the code.** Months: both moves or only one of them early or late, the weights shifted again in the code, the next month read with the wrong rows, fall or winter alone. Countries: swapped, both held, one always held, one or cash. Sums: long and short, double, half, 1.01, off by a billionth, a month split by days. Returns: missing, zero, after a crash, momentum, volatility, the next month's return used always, only in September or only when large, the direction chosen from the whole sample. Edges: first or last row empty or by default, a start-up window, rows counted from either end, short tables. Time: leap years, the day of the row, only some years right, a flip after 2003 or in 2026. Shape: a wrong name, one series, a series not declared.
- **16 wrong fields:** `judged`, `sign`, both ends of `sample`, `publication_year`, the weights of `benchmark`, a lag, one market missing in `traded`.

Before the new tests, five wrong versions of the code passed both files of tests (S2 and S3), and three wrong fields did (S1). With the new tests none does.

**The new tests** are the last three functions of `test_breaker.py`, whose names begin with `test_stage_two`; they make nine tests. No test of stage one was changed. All 65 tests of the case pass, none skipped, and `python -m pot check-case cases/kamstra2003` passes.

### What I could not test

- Anything on the real series: where they begin, whether they have holes, and whether they hold dividends (F3).
- How far the month ends, the dollars and the other indices take the case from the paper (F1, F2, F5). No test can show it.
- The list of wrong versions is mine. That all of them fail is no proof that every wrong version would.

Verdict: accepted
