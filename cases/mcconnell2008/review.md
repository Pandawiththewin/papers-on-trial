# Review: mcconnell2008

McConnell and Xu (2008), "Equity Returns at the Turn of the Month". The breaker's review of the case.

## Stage one

Written before any code existed. Every finding is open until the lead settles it.

**What was read.** The brief for the breaker's first stage on a whole-market paper; `docs/roles/breaker.md`; `docs/writing-a-case.md`; the case's `spec.yaml`, `paper.yaml`, `targets.yaml` and `decisions.md`; the paper, whole, once, as pictures of its 16 pages; the engine under `pot/` and `protocol/market_rules.yaml`; the made-up case `cases/toy_turn_of_month`; and, for the helpers that build made-up data, the project's tests of the market engine under `tests/`, `pyproject.toml` and the workflow that runs the tests. Nothing was run on real data, no file under `data/` was opened, the web was not used, and the history of the repository was not read.

**Pages.** Printed page numbers, 49 to 64. Page n of the file is printed page n + 48.

**The files reviewed.** As they stand in commit `63ed847a952e`: `spec.yaml` (git blob `42114e05`), `targets.yaml` (`54f9d3f9`), `decisions.md` (`8d8cd15d`), `paper.yaml` (`b91fd39d`). The copy of the paper has the sha256 that `paper.yaml` records.

**The freeze.** The commit that adds this file and `test_breaker.py`. A file cannot hold the id of its own commit, so the tests are named by their content: at the freeze `test_breaker.py` is the git blob `056cf347c19a44b9650ca01b9ccbd5de81e68afe`. `git rev-parse <commit>:cases/mcconnell2008/test_breaker.py` prints that id for as long as the tests are unchanged.

### The two questions of the task

- **Are the four days the paper's?** Yes. The paper numbers the trading days around each change of month, -1 for the last trading day of the old month and +1, +2, +3 for the first three of the new one, with no day 0 (figure on p. 50, notes to Table 1 on p. 51, figure on p. 53). It settles on Days -1 to +3 on p. 50, after remarking that the rise could be said to begin a day earlier, and it uses these four days in every table and in its conclusion (p. 62).
- **How does the paper count them?** In trading days, on the days for which its index has a return. It says nothing about Saturdays, holidays or closings. For its comparison the other days are the nine before and the seven after the four, Days -10 to -2 and +4 to +10 (notes to Table 1, p. 51), 16 in all (pp. 51 and 62). That limit belongs to the measurement and not to the strategy, as A4 says.

### Findings, in order of weight

**1. As the engine stands, this paper cannot pass a check run, whatever the code does. Beyond the case.**
T1 is marked `matches_spec: different`. By the brief's rule that is right: Table 1 (p. 51) prints means per day and the paper prints no return per month or year of any strategy of its own. But `compare_with_paper` answers `not_comparable` for every primary claim marked `different`, before it looks at the evidence or the unit (`pot/trial/anchor.py`, line 80). A check run passes only on `pass` or `marginal` (`pot/market/record.py`, line 33, and `pot/market/realrun.py`, line 311), and the sealed run refuses without a check run that passed (`realrun.py`, line 326). The words after `why_different:` are read nowhere under `pot/`.
- What I tried: `compare_with_paper` on this case's `targets.yaml` with a made-up mean and a made-up t-statistic. The answer was `not_comparable`, and it does not depend on the two numbers.
- How sure: certain of the code at this commit. I do not know what the lead plans for such claims.
- How serious: it decides whether the paper is tested at all. It is not a fault of the rules.
- What I propose: the lead writes down, before the first check run, what a check run does with a primary claim that is `different` for `other_statistic`. A check run that cannot pass still counts against the limit on check runs. Three ways I can see; the choice is not mine. (a) Judge it by sign and t-statistic, as the engine already does for evidence that is not a portfolio (`_judge_other`): here a positive timing return in 1926-2005 with a t above the band's minimum. (b) Let the check run count the paper's own statistic on the project's series, the mean daily `mkt` on the four days less its mean on Days -10 to -2 and +4 to +10, and hold it against T1. The bill rate is nearly the same on every day, so it drops out of that difference. (c) Close the paper as not tested.
- Status: open.

**2. R5 names its days by their returns and its weight by the row.**
R4 speaks of the returns of the four days and then gives the rows in the engine: weight 1 on the rows of Day -2, -1, +1 and +2. R5 says weight 0 on all days from Day +4 to Day -2. Read as returns, that is right: the returns of Day +4 to Day -2 are not earned. Read as rows, which is what a weight sits on, it takes the row of Day -2 away from R4 and gives the row of Day +3 to neither rule. A coder who follows R5 by rows builds three days (without Day -1) or five (with Day +4).
- Pages: p. 51 for the four days. Nothing in the paper speaks for the other reading; the rule means the right thing.
- How sure: sure that the words allow the wrong reading.
- How serious: only the wording, but it is the one sentence of the rules that could put a wrong number into the code.
- What I propose: R5 says it the way R4 does. In the engine the weight is 0 on the rows of Day +3 to Day -3.
- Tests: the two tables fix every row (`test_R4_R6_the_first_two_months_of_the_data_with_saturday_sessions_row_by_row`, `test_R3_R4_R5_three_months_around_the_turn_of_the_year_row_by_row`). Both wrong readings fail them.
- Status: open.

**3. R6 says the exchange's calendar is known in advance. Closings at short notice are not.**
The rule counts days among the dates of the data, that is, on the calendar as it turned out. When a closing that nobody expected takes away the last scheduled trading day or days of a month, an earlier day becomes Day -1, and the row before it gets weight 1, although at that day's close nobody could know that the next trading day would be the last of the month. The rule as written then earns one day's return that an investor following the strategy day by day would have missed. A closing at the start of a month does no such harm: the position is held over the closed days and the count goes on.
From memory, not checked (no web, no data), three such rows:
  - Thursday 27 March 1969. Monday 31 March was closed for a state funeral, decided after the Thursday. Friday 28 became the last trading day of March.
  - Thursday 26 September 1985. Friday 27 was closed for a hurricane. Monday 30 was the last trading day of September, and the Thursday became the row before it.
  - Friday 26 October 2012, after publication. Monday 29 and Tuesday 30 were closed for a hurricane. Wednesday 31 was the last trading day of October.
- Pages: the paper says nothing about closings. It numbers the days that traded (notes to Table 1, p. 51), so its own Day -1 moves in the same way. The rule as written is the paper's count.
- How sure: sure of the logic. The dates are from memory, and there may be more such days, before 1950 above all.
- How serious: small. One day's return in each of a few months out of more than a thousand cannot move the result. But it is information an investor did not have, and R6 says the opposite.
- What I propose: keep the rule. Reword R6: the dates of the data are taken as known in advance, which holds for scheduled holidays and not for the few closings at short notice. Add the exception to `decisions.md`. A count on the data could list the rows: the weekdays that are missing from the daily file, are no regular holiday and fall among the last scheduled trading days of a month. That count is for the lead.
- Tests: none can show this as a fault. The engine's look-ahead checks take the calendar as known: they empty the later values and keep the dates. `test_R6_closed_days_move_the_four_days_and_nothing_else_does` fixes the rule as written, with a made-up closing of this kind at the end of October 2012.
- Status: open.

**4. R6 on the first day held.**
R6 says the first day held is the first of the four days that exists in the data. That day is the first date of the series, the first trading day of July 1926, and the engine cannot hold it: its weight would have to stand on a row before the data begin. The first return held is that of the second date. The lead's decision 3 and choice 4 in `decisions.md` say so; the rule does not.
- Pages: none. This is about the project's data. A6 covers the paper's side (Table 1, panel C, p. 51).
- How sure: sure. How serious: only the wording.
- What I propose: R6 says that the first return held is that of the second trading day of the data, and that the first row gets its weight like any other row.
- Tests: the first row of both tables has weight 1; `test_the_saturday_at_the_end_of_july_1926_is_held_and_the_first_of_july_is_not` fixes the first day held.
- Status: open.

**5. R8: "Day -1 is counted with the month that follows it".**
R8 gives the notes to Table 1 (p. 51) as the source. The notes do not say this. What the paper shows is that one change of month is one observation. The shares of positive observations in Table 1 (p. 51) count changes of month. The z-statistics on p. 52 fit whole numbers of months out of the months of their period, as `decisions.md` works out; I worked them out again and they fit. Pages 55 and 61 treat the twenty trading days around a month end as one period. Day -1 then stands with the days before it as much as with the days after it. `decisions.md` repeats the sentence under "Engine gaps".
- How sure: fairly. The paper never says outright how one observation is formed.
- How serious: only the wording. The code does not use R8.
- What I propose: R8 and `decisions.md` say that one observation is one change of month with the twenty trading days around it, and that the engine's table by calendar month cuts each of them in two.
- Status: open.

**6. T1's note names one of its three reasons by the brief's word.**
The note begins with `why_different: other_statistic`, as the brief asks. It then gives two more reasons in plain words: the public series begins in July 1926 (the brief's `other_years`) and the paper's index has no bill rate taken off (`other_series`). The brief says that the note names all reasons.
- How sure: sure. How serious: only the wording, and only if a program is meant to read the words.
- What I propose: add the two words to the note.
- Status: open.

**7. A daily file that ends a day or two before the end of its last month. Beyond the case.**
A daily calendar may lack up to two weekdays at its end (`edge_month_max_missing_weekdays: 2` in `protocol/market_rules.yaml`, `check_whole_months` in `pot/market/data.py`). This case counts from the month end. If the public file ends one or two trading days early, the last date present is taken for the last trading day of its month, the row before it gets weight 1, and the strategy holds that last date although it is not one of the four. Only the last day of a run can be touched. The check run is safe: its data end on Friday 30 December 2005, the last trading day of that month.
- How sure: sure of the code. Whether it ever happens depends on the file.
- How serious: small.
- What I propose: before the sealed run the lead looks at the last date of the daily file. Or the engine refuses a last month that is not whole for a case that counts days from the month end.
- Status: open.

**8. A5 is still open.**
Whether the paper's index includes dividends cannot be settled from the paper (p. 50 does not say). It does not touch the rule, because no return enters the weights. For the paper's numbers it adds nearly the same small amount to both means and leaves their difference alone.
- What I propose: close A5 with these words.
- Status: open.

### Checked and found right

- **R1** (p. 50): the daily value-weighted index of US stocks. The equal-weighted index has the same standing in Table 1 (p. 51); A1 names the real alternatives.
- **R2, R3** (pp. 50, 51, 53): the numbering of the days, the four days, no day 0, the same days at every change of month. Table 2 (p. 54) splits the changes of month by year end and quarter end, and the main result takes them all.
- **R4**: a daily return runs from close to close, so the returns of Day -1 to Day +3 are earned by weight 1 on the rows of Day -2 to Day +2. I worked this through by hand on two calendars and through the engine (see the tests).
- **R5, A3**: bills on all other days is the project's translation under the brief's rule for papers that compare days. The only switching rule in the paper is an earlier study's (p. 49), and the rule and `decisions.md` both say that the translation is the project's.
- **R7** and the fields `sample` (1926 and 2005), `publication_year` (2008), `calendar`, `series`, `traded`, `benchmark`, `sign`: each against the paper (abstract on p. 49, Table 1 on p. 51) and the brief's rules.
- **`judged: timing`**: a rule that moves in and out of one market, which is the brief's case for `timing`; the paper itself sets the four days against the other days of the same index.
- **A2** (p. 50), **A4** (text and notes on p. 51), **A6** (p. 51): the alternatives are the real ones, and each choice is the reading closest to the paper.
- **All 24 claims of `targets.yaml`** against the pages: values, t-statistics, periods and sources. Table 1 (p. 51) for T1 to T9 and T13 to T15, the text on p. 52 for T10 and T11, p. 61 for T12, Table 2 (p. 54) for T16 to T23, Table 4 (p. 57) for T24. The notes on T6 (the table and the text on the same page print the number with different digits), T13 (the table and the text on p. 61 differ) and T17 (rounding) are right. The numbers themselves are kept out of this file, because the coder may read it.
- **`decisions.md`**: the counts (16 other days; the months of note 1 on p. 63), the contradictions it lists (the equal-weighted difference, the first month of one country, a count of countries on pp. 56 and 60) and the lead's six decisions, each against the paper and the brief's rules. Apart from findings 1, 3, 4 and 5 I found nothing to change.

### The traps of this paper, and what catches each

| A careless build would | Caught by |
| --- | --- |
| put weight 1 on the four days themselves, so that each is held a day late | every row-by-row test. The look-ahead checks pass it: it is wrong, not look-ahead |
| put the weights a day too early | every row-by-row test |
| hold three days or five: without Day -1, without Day +3, with Day -2 (the other option of A2), with Day +4 | the two tables; `test_R4_R5_only_one_and_zero_and_four_days_held_in_every_month` |
| read R5 by rows (finding 2) | the two tables |
| count calendar days: the first three dates of a month by their number, the last calendar day | the year-end table (31 December 2005 is a Saturday, and 1 and 2 January are no trading days); the twelve years |
| count weekdays by a formula, or take holidays from a list | the twelve years (30 May is closed there); the closed days; both Saturday tests |
| leave Saturday sessions out of the count, or give them no weight | the first-months table (in it the last trading day of July is a Saturday session); the Saturday years |
| find the month by its number without the year | the twelve years; the Saturday years; the closed days |
| treat the turn of the year or of a quarter differently | the year-end table; the twelve years |
| set a weight from the return of the day it is held on, or a later one | `test_R6_the_weights_are_the_same_whatever_the_market_does`, `..._two_made_up_markets_...`, `..._garbage_in_later_returns_...`; the engine's truncation and poison checks |
| set a weight from the day's own return, which is known but against R6 | the same three tests. The look-ahead checks pass it |
| count trading days among the returns that exist, so that the last day of a month is known only when the month is over | `test_R6_a_weight_is_set_before_the_return_it_earns_is_known`, and no other test of mine; the engine's truncation check |
| leave the first rows empty or at zero, wait for a first whole change of month, or need a window of history | the first row of both tables; `test_R6_earlier_and_later_years_change_no_weight` |
| hold something in the middle of a month, go short, hold a part, or leave a weight empty | every row-by-row test; `..._only_one_and_zero_...` |
| follow the place of a row in the table instead of its date | `test_R6_earlier_and_later_years_change_no_weight`; the long calendars |
| treat a long closed stretch as a break and hold nothing over it | `test_R6_closed_days_move_the_four_days_and_nothing_else_does`, and no other test of mine |
| get the engine's side wrong: held a day off, the average weight over the wrong years, a month that is not whole kept | the two examples with returns worked out by hand, through the engine alone and through the whole case |
| use a closing that nobody expected (finding 3) | nothing. The tests fix the rule as written |

### The tests

`test_breaker.py` holds my own computation of the weights, `expected_weights`: plain steps on the dates alone, without the engine's helpers. It holds two calendars written out day by day with every weight worked out by hand: the first two months of a series that begins in July 1926, with Saturday sessions, and November 2005 to January 2006. It has 16 tests, 47 with their cases.

Five cases pass before any code exists: the fields of the spec that the numbers rest on, my computation against my two tables, and the returns worked out by hand against the engine with my weights. The other 42 call the case's code and are skipped while there is no `signal.py`. So `pytest cases` stays green between the freeze and the coder's commit, and "42 skipped" must not be read as passed.

The weight on the last row of a table is never checked.

**How the tests were checked.** In a scratch folder outside the repository, never committed: seven stand-ins that follow the rules, written in different ways (the engine's helpers asked about the next date; plain steps without the helpers; counted from today instead of tomorrow; the month end found by the change of month; the last row empty, zero or one; true and false instead of numbers). All seven pass all 47. The project's own `check-case --code-only` on the first stand-in: no lint findings, the look-ahead battery passes, 47 tests pass.

43 versions that are wrong on purpose. Each fails at least one test:
- the four days a day late, a day early;
- three days (without the last day of the month; without Day +3), five days (with Day -2; with Day +4), Day -2 in place of Day -1, only the last day, the last four days of the month;
- calendar days; the month end by the calendar date; weekdays by a formula; holidays from a list; Saturdays not counted; Saturdays given no weight; the month without the year; a fixed cycle of 21 rows;
- a weight from tomorrow's return, from today's, from the return two days ahead, from the sum of the four days ahead; out after a large loss; out when past volatility is high; days counted among the returns that exist;
- short on other days; half the money on other days; a quarter of the money on the four days; one day held in mid-month; the days outside the paper's twenty held; empty weights on other days; the sign turned; in on the other days and out on the four; in on every day; never in;
- no turn of the year; quarter ends only; a fifth day in January;
- the first rows empty; the first row at zero; the first month numbered wrongly; a month of history needed; the first change of month skipped;
- nothing held over a long closed stretch.

Two of them are caught by one test only, as the table of traps says.

The look-ahead battery alone passes several of these, as it should: a day late, a day early, five days, short on other days, a weight from today's return. None of them looks ahead. Only the tests catch them.

### Where the instructions did not fit

- The role page forbids `targets.yaml` and `decisions.md`. The brief asks for both to be checked. I followed the brief.
- The role page's list of places where mistakes live is about stocks (accounts, identical stocks, denominators). For this paper I read it as: the same weights whatever the returns, and the same weights wherever the years sit in the table.
- The role page says the review names the freeze commit. See "The freeze" above.
- The role page does not say what the breaker's tests do while there is no code. I made them skip.
- The paper is read once. My working notes were cut down by the length of the session before I wrote this file, and I did not open the paper a second time. The page numbers here come from the notes of that one reading.
- A search for a word in the repository listed file names in three other papers' case folders, and a listing of files showed one more. I opened none of them. A file or folder named `a` lies beside the paper's copy. I did not open it.

### What I could not test, and why

- **The code.** There is none yet.
- **The weight of the last row.** The day it would be held on is not in the data, and the engine never uses it.
- **Saturdays in the real file.** The lead's decision 4 rests on the daily series having a row for each Saturday session. I open no data. A count of Saturday dates in the daily file before the 1950s would show it.
- **The closings of finding 3.** The dates are from memory. The look-ahead checks cannot see them, because they take the calendar as known.
- **The paper's number** (finding 1). No run on real data is mine to make, and as the engine stands the comparison gives no answer.
- **A5.** Not in the paper.
