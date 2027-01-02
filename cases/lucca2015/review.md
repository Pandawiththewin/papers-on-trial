# Review: lucca2015, by the breaker

## Stage one

Written before any code of the case existed. The freeze is commit `f40a320ca47c64c5da59c5a69dc6f8edf4275038`, which added `test_breaker.py` and this file. The commit after it wrote that id here and added one sentence about a command that I ran after committing. It did not touch the tests.

**What I read.** The brief for a whole-market paper and `docs/roles/breaker.md`. The case's `spec.yaml`, `paper.yaml`, `targets.yaml` and `decisions.md`: the brief asks the breaker of a market paper to check the last two, which the role page forbids for a stock paper. The paper, whole, in one request (the working paper of September 2011, revised August 2013). `docs/writing-a-case.md`, `protocol/market_rules.yaml`, the code under `pot/market/` and `pot/synth/market.py`, and the four made-up market cases.

**What else I came to see.** Parts of `pot/battery/`, `pot/trial/` and `pot/vault/scan.py`, to learn what the project's own checks do with a case and its tests. Three files under `tests/` (`test_market_cases.py`, `test_market_api.py`, `conftest.py`), for the helpers that build made-up markets: the brief points to the project's tests, and the role page's list does not name them. `pyproject.toml` and the workflows under `.github/`, to see how case tests are run. The names of the other folders under `cases/`, not their contents. A folder `breaker_lucca` in the shared scratch space is not mine, and I did not open it. After the freeze I ran `git show --stat` on my own commit to see what it held, which the role page forbids. It showed that commit and nothing else of the history. I had met this paper before, as any model has. Every page number here is a printed page number of this copy. I read the paper in one pass and did not go back to it, so what I say about a caption comes from my notes of that pass.

**No results in this file.** `targets.yaml` and `decisions.md` are kept from the coder, and this file is not on that list. So I left the paper's returns out of it and name claims by their ids.

**In short.** I found no rule that is wrong and no field that does something other than its rule. The copied claims agree with the paper. What is open: the list of meetings, which decides everything and which nothing here can test (finding 1); one boundary that R4 does not state (finding 2); and points of wording.

### Findings about the rules, in order of weight

**1. The list of meetings decides the whole case, and no test on made-up data can check it.**

- What: the code reads its dates from the public list `fomc`. The paper's dates are its own table (p. 56). If the list gave another day for a meeting, say the first day of a two-day meeting, the code would follow every rule and still hold the wrong day: the day before the statement day, for which the paper reports no such return (p. 40, its table of the days around a meeting).
- For the list: decision 5 says it holds the day of the statement, one date per meeting. Against: nothing. It is unchecked, and I may not open the data.
- How serious: none of the four kinds. The rules are right, and a check on the data is missing. How sure: sure that it is untested. I have no view on whether the list is right.
- Counts on the data that settle it, before the run:
  - (a) Between 1 September 1994 and 31 March 2011 the list holds exactly the 133 dates of the paper's table: its 132 and 26 March 1996. `TABLE_B1` in `test_breaker.py` holds the table, so this takes a few lines.
  - (b) Every listed date from 1995 on is a date of the calendar of `mkt`. If so, the rule on closed days (R8, A7) never applies in the years that count, and finding 4 is moot. Before 1995 the paper itself names a meeting on 6 October 1979 (p. 5, footnote 5), which was a Saturday.
  - (c) Every listed date became known before the trading day before it (A9). A date whose `known_from` is its own day, or a later one, silently gets no position. A date that became known on the trading day before it is the case of finding 2.
  - (d) None of the unscheduled days that the paper names (p. 6, footnote 8) is in the list, and the list has eight dates in every year from 1981 (p. 6), apart from years in which a meeting was called off.
- I propose that the lead, or whoever may open the data, makes these counts and writes the answers into `decisions.md`. A difference in (a) is a difference between the case and the paper that the notes must name.
- Settled: open.

**2. R4 does not say whether a meeting that became known on day t itself counts.**

- What: R4 asks that the date "was already known at the close of day t". An event list says on which day a meeting became known, not at what hour. The engine counts a meeting as known on that day: `cut_after` keeps it when the cut is that day, and `days_to_event` shows it on that day's row. Code written with the helper therefore holds day t. Code that asks for "known before day t" does not.
- The paper: scheduled meetings are known well ahead (p. 4 and footnote 4), so it has no such case, and no page speaks for either reading. A9 settles that the real dates were known long before.
- How serious: only the wording. It can matter only on a list with a meeting made known on the trading day before it. Count (c) of finding 1 says whether there is one.
- What I did: one test fixes the engine's reading, `test_R4_a_meeting_made_known_on_day_t_itself_counts_as_known_at_its_close`. It is the only test that rests on a convention of the engine and not on the paper. No other test has such a meeting, so it can be struck or turned round alone. How sure: fairly sure that this is the reading the engine intends.
- I propose one more sentence in R4: a meeting that became known on day t counts as known at its close.
- Settled: open.

**3. The primary claim is an excess return, and the fields judge timing.**

- What: T16 is the yearly excess return of holding the market on statement days (p. 58). The fields judge timing: each day's return times the weight less the average weight of 1995 to 2010. The lead's rule makes the primary claim the printed number for the measure that is judged, and the paper prints no yearly number for timing. The nearest is the difference between statement days and other days on the same page (T18), which is a regression slope and by the same rule a secondary claim. The rule's word for a paper without such a number, `other_statistic`, does not fit either: the paper does print an average return for the strategy.
- Size: per year, timing is the return of the statement days less the average weight times the return of all days. The average weight is 127 days in about 4,030, so 3.15 percent. With the two yearly figures of the table on p. 58, a perfect rebuild of the paper's own numbers comes out near 94 percent of T16. Plain returns in place of logs (A8) change that little: they raise the statement days by about 2 percent of the figure, and the term with the average weight by about as much, because every other day gains too. The years also differ: 1995 to 2010 against September 1994 to March 2011.
- How serious: only the wording. T16 is marked `close`, its note names the three reasons, and decision 3 says the same. The note's own estimate of the first reason is of the size that I get. How sure: sure of the construction. The sizes are rough, and the one for logs rests on a daily spread of the market that I took from memory.
- A count on the data cannot settle it: it is a matter of what is compared with what.
- I propose no change. Whoever reads the comparison with the paper's number should expect a ratio about 6 percent below one from the construction alone.
- Settled: open.

**4. A statement on a day on which the market is closed (R8, A7): the paper has no such case, and one of its captions would treat it the other way.**

- What: A7 chooses "no position". The other option moves the position to the next trading day, and that is what the engine's helper `days_to_event` does.
- For the choice: the paper studies the return of the day of the statement itself (pp. 6-7), and a closed day has none. Against: the main table defines the event by the return window in which the statement comes out (p. 37, caption, as I noted it when reading). For a statement on a closed day that window ends at the next trading day's close, which is the other option.
- How serious: only the wording, and most likely nothing. I know of no scheduled statement on a day on which the market was closed. How sure: not very, about which reading is closer to the paper. Count (b) of finding 1 settles whether it matters.
- I propose no change if that count is zero, and one sentence in `decisions.md` that says so. If it is not zero, the lead should look at each such day before the run and not let either rule decide silently. The tests fix the rule as written.
- Settled: open.

**5. R8 does not warn the coder that the engine's helper does the opposite.**

- What: `decisions.md` notes under "Engine gaps" that the helpers in `pot.market.api` move an event on a closed day to the next trading day. The coder cannot read that file. The natural first version of this case, `days_to_event` with `ahead=1`, breaks R8 and R5 and passes every check of the project's battery (see "What I tried").
- How serious: only the wording. `test_R8_a_statement_day_on_which_the_market_is_closed_gets_no_position` catches it. How sure: sure, I ran it.
- I propose half a sentence in R8: the helper for events moves such a day to the next trading day, and the code must not.
- Settled: open.

**6. The brief's general rule on dropped dates is applied only to the years that count.**

- What: the general rule says that dates which the paper drops from an event list are a list of dates in the rules that the code applies. The paper leaves out six dates of its table from 1994 on (p. 56: the five before September 1994 and 26 March 1996) and four earlier ones (p. 5, footnote 5). R5 and A5 let the code drop only 26 March 1996, and decision 5 says so openly.
- For: the other nine lie before 1995. So they touch neither the paper's own years nor the years after publication, and the average weight is taken from 1995 to 2010 only. The five of 1994 lie before September 1994, where the paper's main sample begins (p. 5). Against: the letter of the general rule.
- How serious: only the wording. It changes no number that is judged. How sure: sure.
- I propose no change. `test_R5_R9_the_papers_own_list_of_meetings_gives_137_positions` fixes A5 as written: the five early days of 1994 are held. If the lead turns A5 round, that test changes with it, and no other.
- Settled: open.

**7. Three secondary claims are marked `close` although the index and the years differ.**

- What: T1 (the paper's main index), T9 and T10 (that index, in years before there were statements). I would have marked a claim on another index `different`. I know of no written rule for the label of a secondary claim. T17 is the index of the case over a longer sample, and `close` fits it.
- How serious: only the wording. Only the primary claim is compared. How sure: it is a matter of taste.
- I propose `different` for T1, T9 and T10, or no change.
- Settled: open.

### Findings that turned out to be nothing

- **R5: is the dropped day out of the version with daily closes too, and is it an ordinary day there?** Yes, as far as the paper shows. The table of results counts 132 meetings for daily closes (p. 37, column 4), which is the table of dates without its marks (p. 56). So 26 March 1996 is not an event there, and 1 July 1998, which only the 2 pm version lacks (p. 7, footnote 10), is one. The same column has 4,175 days. By my count from memory of the trading days of each year, that is every trading day from 1 September 1994 to 30 March 2011. So the dropped day stays in the sample as one of the other days, which is what "no position" builds. The table for the whole market (p. 58) prints no counts, so for the series of the case this is inferred. Counting the rows of `mkt` in that period settles it: 4,175.
- **A7, meetings called off.** Leaving such a meeting out of the list is hindsight only if it was still expected at the close before. The one case I know of, in March 2020, was called off on the Sunday before. Nothing in the paper's years.
- **A4, the last day of a two-day meeting.** The table of dates gives one day and one time of release per meeting (p. 56). I checked the dates I know against it. They are the last days.
- **A1, which version.** The close-to-close window is the fourth column of the main table and the first that daily closes can build (p. 37), so it is the version the lead's rule asks for. The paper reports it for the whole market too (p. 58).
- **R7, the years before 1994.** There were no statements then. The paper uses the day of the meeting (p. 10). If the list holds the last day of each meeting, the same rule builds it. These years are not judged.
- **R2 and R3.** The public series is not the paper's index to the last digit (slightly other stocks in it, plain returns in place of logs), and the paper does not say outright that dividends are in (`decisions.md` notes this). The riskless rate is the one the paper names (p. 7). Small, and not code.
- **A2, A3, publication year.** They follow the lead's rules for all market papers: whole years inside September 1994 to March 2011, timing for a rule that moves in and out of one market, the year of the journal article.

### The second reading: what I checked

- R1 to R10, each against the page it names. Each says what the page says. R8's sentence on closed days and R4's last sentence are the project's, not the paper's, and A7 and A9 say so.
- A1 to A9: each names the real alternatives. The choices are the paper's own where the paper speaks (A1, A4), and the lead's rules elsewhere.
- The fields: `mkt` traded and as benchmark, the list `fomc` and no other, timing, 1995 to 2010, 2015, sign 1. They do what the rules say. `test_the_fields_are_the_ones_that_my_hand_worked_numbers_rely_on` holds them.
- The 21 claims: value, unit, sample, page and table of each, and the two t-statistics (pp. 11 and 49). All agree with the paper. I did not tick off the standard errors and Sharpe ratios inside the notes one by one.
- The counts in `decisions.md`: meetings and days of the tables on pp. 36, 37 and 39, and 127 of the 132 meetings in 1995 to 2010. All agree.
- The lead's decisions 1 to 7 against the brief's rules for all market papers. They agree, apart from what findings 3 and 6 say about the letter of two rules.

### The tests

`test_breaker.py` has 28 tests, 60 with their variants. It holds my own computation of the weights, `my_weights`, written from R1, R4, R5, R7 and R8 without the engine's helpers, and a second one, `statement_days`, that says the same rules the paper's way. Each table worked out by hand is checked twice: against my computation, which needs no code, and against the code of the case. While the case has no `signal.py`, the tests that need it are skipped, so that `pytest cases` stays clean: 27 pass and 33 wait. With code that follows the rules, all 60 pass.

The code is called the way a run calls it (`case_view`, `case_weights`), so it sees `mkt` and `fomc` and nothing else.

| Test | What it fixes |
|---|---|
| `test_R1_R7_the_weight_is_one_on_the_trading_day_before_...` | Two weeks, one statement day: the ten weights, one by one. |
| `test_R1_the_day_before_is_the_trading_day_before_...` | A statement day after a closed Monday, on the first day of a month, and on a Monday after a statement day. |
| `test_R7_the_first_date_of_the_data_is_held_...` | A statement on the second date puts a 1 on the first. One on the first date gives nothing. |
| `test_R7_R8_two_statement_days_in_a_row_and_a_day_listed_twice` | Both days before are held. A day listed twice gets 1, not 2. |
| `test_R5_the_meeting_of_26_march_1996_gets_no_position` | The ten weights of two weeks around the dropped day. |
| `test_R5_the_days_next_to_the_dropped_day_are_not_dropped` | Statements on the 25th and the 27th are held. The weight dated the 26th is 1. |
| `test_R5_the_dropped_day_is_dropped_whatever_the_trading_day_before_it_is` | With the 25th closed, the 22nd is not held. |
| `test_R5_the_same_day_of_another_year_is_not_dropped` | 26 March of 1997, 2002 and 2019. |
| `test_R5_R9_the_papers_own_list_of_meetings_gives_137_positions` | The paper's 138 dates on a made-up calendar: 137 held, 7 in 1996, the five early days of 1994 held, 132 from September 1994, 127 in 1995 to 2010. |
| `test_R8_a_statement_day_on_which_the_market_is_closed_...` | A closed weekday, a Saturday and a Sunday give nothing, and nothing is moved. |
| `test_R8_with_no_meeting_in_the_list_every_weight_is_zero` | An empty list: zeros, not empty weights, and no error. |
| `test_R8_the_weight_is_zero_before_the_first_meeting_...` | Zeros before the list begins and after it ends. The last date is 0 even when a meeting follows the data. |
| `test_R4_a_meeting_that_was_not_known_at_the_close_before_...` | Made known on the day, on the day after, on the Saturday between: not held. Made known two trading days before: held. |
| `test_R4_a_meeting_made_known_on_day_t_itself_...` | Finding 2. |
| `test_R4_a_meeting_of_the_unscheduled_list_is_not_traded` | The data hold a second list. The weights do not change, and code that asks for it gets an error. |
| `test_R4_the_unscheduled_list_changes_nothing_when_the_code_is_handed_it` | The same when the code is called on the whole data. This goes beyond a run, which never hands the code that list. |
| `test_R4_cutting_the_data_off_changes_no_earlier_weight` | The project's own check, on a list with meetings made known late. |
| `test_one_table_with_every_kind_of_meeting_at_once` | Four months, 19 rows of every kind, nine days held. |
| `test_R9_a_statement_day_outside_the_papers_sample_...` | 1965, 1983, April 2011, 2024, 2031. |
| `test_the_code_gives_my_weights_on_a_made_up_market_date_by_date` | Three made-up markets of 11 years with the rows their generator never makes: equal to my computation on every date. |
| `test_R2_the_weights_do_not_depend_on_any_return` | The same dates with six other sets of returns, two of them with returns missing. |
| `test_later_dates_in_the_data_change_no_earlier_weight` | The same market with two more years. |
| `test_end_to_end_the_engine_alone_on_weights_written_by_hand` | Three months with returns chosen by hand: the days held, the strategy's return, the average weight 4/63, the judged return of single days, both whole months. Needs no code. |
| `test_end_to_end_the_whole_case_earns_the_hand_worked_returns` | The same numbers through the whole case. |
| `test_end_to_end_on_a_long_made_up_market_...` | 19 years: the strategy earns the statement days and nothing else. The average weight comes from 1995 to 2010. |
| `test_end_to_end_the_whole_case_gives_the_returns_of_my_weights_...` | The whole case equals the engine on my weights, table by table. |
| `test_my_two_computations_agree`, `test_the_fields_are_...` | My own work and the fields it rests on. Need no code. |

### The traps of this paper, and what catches each

"The battery" is the project's look-ahead battery. I ran it on scratch copies of wrong versions, with its own made-up data.

| Trap | Caught by |
|---|---|
| The position one day early, or held for two days | `test_R1_R7_...`. The battery passed the version one day early. |
| The weight dated on the statement day, so that the engine holds the day after; the code shifting as well as the engine | `test_R1_R7_...`, `test_end_to_end_the_whole_case_earns_...`. The battery passed the first. |
| The day before taken as the calendar day or the weekday before | `test_R1_the_day_before_is_...`, `test_R8_a_statement_day_...` |
| 26 March 1996 not dropped; the weight dated the 26th zeroed and not the one before; the 25th zeroed by name | The four `test_R5_...` tests and the end-to-end quarter, where that day has the largest return. The battery passed the version without the drop. |
| Every 26 March dropped, all of March 1996, or all six days that the paper leaves out | `test_R5_the_same_day_of_another_year_...`, `test_R5_the_days_next_to_...`, `test_R5_R9_the_papers_own_list_...` |
| A statement on a closed day moved to the next trading day, as the engine's helper does, or held on the last trading day before it | `test_R8_a_statement_day_...`. The battery passed the plain helper: its lists hold trading days only. |
| A meeting traded before it was known: `known_from` ignored, or compared with the statement day | `test_R4_a_meeting_that_was_not_known_...`, `test_R4_cutting_the_data_off_...`. The battery passed both: see below. |
| An unscheduled meeting traded | The two `test_R4_..._unscheduled_...` tests. The engine also refuses a list that the spec does not declare. |
| A weight that depends on a later return | `test_R2_...`. The battery too: its lint finds a shift into the future, and its null market finds the gain. |
| A weight scaled or shifted by a number of all years | The battery (truncation, poison, frozen), and every test that asks for 0 or 1. |
| Empty weights where no meeting is known; an error on an empty list | `test_R8_with_no_meeting_...`, `test_R8_the_weight_is_zero_before_...`. The battery passed the first. |
| The rule applied only in the paper's years | `test_R9_...`, `test_R5_R9_...`. The battery passed it. |
| The last date held for a meeting after the data; the first date never held | `test_R8_the_weight_is_zero_before_...`, `test_R7_the_first_date_...` |
| A day listed twice counted twice; the second of two days in a row lost | `test_R7_R8_two_statement_days_in_a_row_...` |
| The paper's table of dates written into the code in place of the list | Every test with a made-up meeting. |
| The sign, or a weight other than 0 and 1 | Every table. |

**A weak check of the project, beyond this case.** The battery's made-up event lists hold only trading days that are known a year ahead. So its truncation and poison checks cannot see code that trades a meeting before it was known, which is a look into the future. A lint-clean version that ignores `known_from` passed the whole battery. I propose that the made-up lists get a few events that become known on the day or the day before. How serious: a test is weak. Settled: open.

### What I tried, and what happened

- **Three stand-ins** in my scratch folder: one with a loop, one with the engine's helper after taking out the closed and the dropped days, one without a loop that returns true and false. The third failed `test_R8_with_no_meeting_...` at first: it broke on an empty list. That was a fault of the stand-in and a trap I had not thought of, so the broken one became a wrong version. All three now pass all 60.
- **59 deliberately wrong versions**, each a stand-in with one mistake. Every one fails at least one test. They cover the seven named in my task and the traps above. Five fail exactly one test: the strict reading of finding 2, the unscheduled list traded only when it is visible, the error on an empty list, the 25th of March 1996 zeroed by name, and a weight set to zero on days without a return.
- **One version passes and is not wrong by the rules:** a statement day listed twice with two different days of becoming known, taking the later. The rules do not say what that means, and the tests do not fix it.
- **The battery on scratch copies.** It passed lint-clean versions that were one day early, one day late, without the dropped day, blind to `known_from`, restricted to 1995 to 2010, and the plain helper. It failed the versions that used a later return or a number of all years, and the ones never or always in the market. One stand-in failed its lint for a reason that has nothing to do with the rules: the dropped date was built by a call at the top of the file. A plain text constant passes.
- **The engine alone on hand-written weights** gives my hand-worked numbers, before any code.
- **`check-case --quick`** on the case as it is: the four files of the rules pass.
- A few runs stopped while pytest was collecting, because my scratch folder lies under the system's temporary folder, where other sessions make and remove folders. The same runs went through when repeated. It has nothing to do with the tests.
- **The project's own tests**, with my two files in place, on made-up data. The first run failed one test, `tests/test_case_tests.py::test_the_first_failure_is_named`. That file passed when run alone, and a second run of everything passed. I take it for the same trouble with the temporary folder, and did not look further.
- After the last run of all versions I changed one comment in `test_breaker.py` and nothing else. I compared the two files to be sure.

### Where the role page and the brief did not fit

- The role page forbids `targets.yaml` and `decisions.md`, and the brief asks me to check them. I followed the brief, and kept the paper's results out of this file, which the coder may see.
- The role page's list of where mistakes live is about stocks: the universe, the accounts, two stocks with one history. For a paper that trades one market on dates I used: which day is held, trading days against calendar days, what was known when, closed days, the two ends of the data, and that returns must not matter.
- The guide names `MarketData` for a small table and no helper like the one for stocks, so the tests build their tables from it and from `pot.synth.market`.
- Neither page says what a test should do before the code exists, while `pytest cases` runs on every push. I chose to skip, and only while `signal.py` is missing.
- The role page says the review names the freeze, and a commit cannot hold its own id. So the id is written by the commit after it.
- The brief and `decisions.md` date the lead's rules 2 January 2027. My clock said 1 January 2027.

### What I could not test, and why

- **The list `fomc` and the series `mkt`.** I may not open the data. Finding 1 lists the counts.
- **The number 4,175** of trading days, which I counted from memory.
- **Whether the table for the whole market (p. 58) uses the same 132 days** as the one for the main index. It prints no counts.
- **R6**, the paper's main rule, is not built: it needs prices within the day.
- **The size of the three differences behind `close` on T16.** They need the data.
- **A date with a time of day in the list.** The rules do not speak of it. Code that compares dates exactly would find no meeting, and the screen for the number of position changes would show a case that never trades.
- **A statement day listed twice with two different days of becoming known.** The rules do not say which one counts.
- **The caption of the main table (p. 37) in finding 4.** I did not go back to the page, by the rule that the paper is read once.
- **The code itself.** That is stage two.

## Stage two

Done by another breaker than stage one, with the code at hand, on commit `01b6ab5530679b9c51ac533083323bdb24a613e1`. The tests of stage one were run unchanged before any was added.

**What I read.** `docs/roles/breaker.md`, `docs/writing-a-case.md` (the parts on market cases), `spec.yaml`, `signal.py`, `test_signal.py`, `test_breaker.py`, this file, the code under `pot/market/`, `pot/synth/market.py`, and the code under `pot/public/` that builds the real list of meetings (the code, no data). The paper, whole, once. I did not read `targets.yaml` or `decisions.md`, because the role page forbids them: of the second I saw only the heading of the part that settles stage one. So I cannot say how the lead answered findings 1, 3, 4, 6 and 7. The rules themselves show that findings 2 and 5 are settled: R4 now has the sentence on day t, and R8 the warning about the helper. I also saw the names of other people's files in the shared scratch folder, opened none of them, and read `protocol/market_rules.yaml`.

**In short.** I could not break the code. It does what R1 to R5 and R7 to R9 say, and nothing else. Six wrong versions got past all tests. They are caught now by five new tests, which the code passes.

### The code against the rules, line by line

| Rule | Where in `signal.py` | Result |
|---|---|---|
| R1, R7 | `row - 1` in the calendar of the data, and the weight is set on that date | The trading day before, across weekends, closed days, months and years. The engine shifts once (`run_weights`), and the code does not shift as well. |
| R2, R3 | no series is read | The weights cannot depend on a return. |
| R4 | `data.events("fomc")` and `known_from <= day_t` | Only the declared list. What became known on day t counts, as R4 now says. |
| R5 | `DROPPED`, compared with the statement day | It drops the statement, not a weight by its date. No other date is named. |
| R8 | the series starts as 0.0; `not in calendar`; `row == 0` | Closed days give nothing and are not moved. The first date of the data has no day before it, and without that line the code would hold the last date. The last date is 0. A day listed twice gives 1, because the weight is set and not added. |
| R9 | no date is restricted | As the rule asks. |
| R6, R10 | not in the code | R6 is not built. R10 is the engine's work. |

Look-ahead: the code uses the next date of the calendar, which is known ahead, and the list, which it asks for what was known. I found no other use of the future.

**The fields.** `traded`, `benchmark`, `judged`, `sample`, `sign` and `events` make the engine measure what A3 says is judged. In the paper's own years the average judged return of a day equals p(1 - p) times the difference between statement days and other days, where p is the share of days held. That difference is the slope of the paper's regression with a constant (pp. 8-9). I checked the identity through the engine on a made-up market, and it holds to rounding. After 2010 p stays fixed, so there it holds only nearly.

### Findings, in order of weight

**S1. On the real list the test for "already known" can never bite.**

- What: the builder of the real list does not know when a schedule was published. It sets `known_from` to 1 January of the year of the meeting (`known_list` in `pot/public/events.py`). So the line `known_from <= day_t` is right, but on real data it tests an assumption and not a fact. Count (c) of finding 1 in stage one would come out clean whatever the truth is.
- Two consequences. A statement on the first trading day of a year would silently get no position, since day t lies in the year before. None of the paper's dates is such a day (p. 56). And a meeting put on the calendar during the year would be traded as if it had been planned, unless the source marks it as unscheduled.
- How serious: none of the four kinds. The rules and the code are right. A9 already makes this assumption, and the paper supports it (p. 4, footnote 4). How sure: sure, from the code of the builder.
- I propose one sentence in `decisions.md`: that the days of becoming known are set by the project and not observed. And that count (a) of finding 1, the list against the paper's own table, is what protects the years that count.
- Settled: open.

**S2. The comparison of the real list with the paper's table is still the one check that matters.**

- What: finding 1 of stage one. I compared `TABLE_B1` in `test_breaker.py` with the paper (p. 56) by eye, date by date: all 138 agree. The builder dates a meeting on its last day, as A4 asks. Whether the real list equals the table I cannot say, since I may not open the data.
- The notes on the source also say that its pages before 1981 do not mark meetings called at short notice. For 1978 to 1980 the list may thus hold meetings that R4 excludes. No judged year is touched.
- How sure: sure that no test on made-up data can replace it.
- I propose that the lead makes count (a) before the check run, if it is not made yet. The code need not wait for it.
- Settled: open, or settled in `decisions.md`, which I did not read.

**S3. Six wrong versions passed every test.** A test is weak. How sure: sure, I ran them. Each is caught now:

| Wrong version | New test in `test_breaker.py` |
|---|---|
| The four earlier dates that the paper leaves out (p. 5, footnote 5) dropped as well, against R5 | `test_R5_the_four_earlier_days_that_the_paper_leaves_out_are_not_dropped` |
| The day before looked for only within the same year | `test_R1_the_trading_day_before_may_lie_in_the_year_before` |
| The day before accepted only within 4, or within 5, calendar days (two versions) | `test_R1_the_trading_day_before_may_be_many_calendar_days_earlier` |
| Of two rows with the same date, the one that became known later is used | `test_R4_a_day_listed_twice_counts_from_the_first_time_it_was_known` |
| The unscheduled list traded when the code can see it, with `known_from` respected | `test_R4_an_unscheduled_meeting_is_not_traded_even_if_it_was_known_ahead` |

- The fourth rests on my reading of R4: a date that was known once was known. Stage one left this open. The builder of the real list never lists a day twice, so the test can be struck if the lead reads R4 otherwise. The last one is a state that a run never reaches: the engine hides a list that the spec does not declare, and the public one is known on the day only.
- Settled: by the five new tests (15 with their variants). No change to the code is needed.

**S4. Three parts of the battery pass for this case without testing anything.** A test is weak, in the project and not in the case.

- Truncation and poison: the code reads only dates, and every made-up meeting is known 365 days ahead. I counted over the 60 cuts of a made-up market: no meeting that a cut removes lies within ten days after it. So no cut could change a weight that is compared. The report counts hundreds of thousands of numbers compared, and none of them could have differed. The same holds for the real runs, by S1.
- Frozen: of the case's own part it tests as little, for the same reason. It still tests that the engine takes the average weight from the paper's own years only.
- The null market passes for a right reason, but a weak one: weights that ignore returns find nothing on average, whichever day they hold.
- The lint is a real check here. So is the engine's refusal of empty weights in the middle, which two parts of the battery run into.
- How sure: sure. Of my 55 wrong versions the battery let 51 through, among them one day early, one day late, no dropped date, the plain helper, `known_from` ignored, and the wrong sign.
- The case's own tests cover all of this: each of the 55 now fails at least one. `test_R4_cutting_the_data_off_changes_no_earlier_weight` does what truncation should do, on a list with meetings made known late.
- I propose what stage one proposed: a few made-up events that become known on the day, or the day before.
- Settled: open, for the project.

**S5. Finding 4 of stage one: the caption of the main table is as remembered.**

- What: I read p. 37. The caption defines the variable by the return window in which the statement comes out. For a statement on a closed day that would be the next trading day's return, the option that A7 did not choose. Table B.1 (p. 56) has no such day, so the two readings give the same positions for every date the paper lists.
- How serious: only the wording. How sure: sure for the paper's dates, provided that the market was open on all of them, which is count (b).
- I propose no change.
- Settled: open.

**S6. The coder's tests are weaker than the breaker's.** They test the rules and not the code: each of the rules R1 to R9 has a test that fails when it is coded wrongly in the plain way. Alone, they would miss among others every 26 March dropped, the first date never held, a day before in another month, and any change of `judged` or `sample`. `test_breaker.py` catches all of these, so nothing need be done. How sure: sure, I ran them apart. Settled: nothing to settle.

### What I tried

- **The tests as I found them:** 71 pass, none skipped. With the new ones 86 pass. `check-case` passes before and after.
- **55 wrong versions:** 48 of `signal.py` and 7 of the fields of `spec.yaml`, one mistake each, in a scratch folder. They cover the days held (early, late, two days, the calendar day before), the dropped date (not dropped, dropped in every year, dropped by naming the day before or the weight of the 26th, further dates dropped), closed days (the helper, moved forward), what was known (ignored, compared with the wrong day, strictly before, a week ahead), the unscheduled list, days listed twice, empty weights, the two ends of the data, the years traded, dependence on a return, and the size and sign of the weight. 49 failed at least one test at once. The other six are S3.
- **3,000 random small tables** with random closed days and lists, half of them around March 1996, with days listed twice and days of becoming known before and after the statement: the code equals a computation of mine, written day by day without the engine's helpers, on every date. Cutting each table after each of its dates changed no earlier weight.

### What I could not test, and why

- The real list and the real series: I may not open them (S1, S2).
- `targets.yaml`, and so the comparison with the paper's number.
- A time of day in the list. The code would silently find no meeting. The builder of the real list gives plain dates, so it cannot happen there.

**Verdict: accepted.**
