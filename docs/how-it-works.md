# How Papers on Trial works

This guide explains the whole project in plain words. You need no finance background. Every term is explained where it first appears.

## What does the project ask?

Researchers publish papers that say: follow this rule for buying and selling, and you would have made money. Think of each paper as a recipe, and of this project as a tester of recipes. It turns the rules of 15 papers into computer code and asks two questions of each. Did the recipe work in the years the authors studied? And did it keep working after the paper came out, when everyone could read it?

"After the paper came out" has an exact meaning here: the months from the January after the year of publication up to December 2025. All of that is recorded history. Nothing is traded, and nothing is tested on the future.

## What is a strategy for a whole market?

A strategy is a fixed rule that a computer could follow. The 15 strategies here never pick single companies. Their rules say how much of a whole market to hold, and when. A whole market means, for example, all shares on the US stock exchanges together, each counted by its size. A few of the strategies switch between countries, between shares and bonds (loans to a government), or between ready-made groups of shares.

Here is a made-up one. All of it is invented.

- **The rule:** hold the whole stock market in every month whose name contains the letter r. In the other months, keep the money in Treasury bills, which are short, safe loans to the US government.
- **The claim:** from 1950 to 1980 this beat simply holding the market by half a percent a month.

What a holding gains or loses in a month, as a share of its value, is its return. The claim is always about a return compared with something else.

Real papers look at the calendar, at announcements such as the meetings of the US central bank, at the trend of past prices, at how much prices have been swinging, or at numbers said to predict the market.

## Why can a strategy look good and fail later?

- **Luck among many attempts.** Researchers try many rules on the same past data, and the ones that happen to look good get written up.
- **A published rule can get traded away.** Once a rule is public, anyone can follow it. Their trading can move prices until little of the advantage is left.
- **Trading costs.** Buying and selling is not free. Many papers report returns before these costs, and a rule that trades often can lose its whole profit to them.

The project measures whether returns fell after publication. It cannot say why.

## How is one paper tried?

AI agents do the reading, the coding and the attacking. Each has one job and strict limits on what it may read. An AI called the lead runs the project and settles every open point in writing.

1. **The librarian** finds a free and legal copy of the paper. Where no tool can fetch one, the project's owner saves a copy by hand.
2. **The reader** writes down the paper's rules, with page numbers, and lists what the paper leaves unclear. There is one reader per paper. It never uses the web, where later work about the paper could bend its reading.
3. **The breaker, first stage.** Before any code exists, a second agent holds the rules against the paper, rule by rule. This is the second reading. It also writes tests with answers worked out by hand. The lead settles what it finds: the reading closest to the paper's words wins, never the one expected to earn more.
4. **The coder** turns the rules into code without ever seeing the paper or what it found. If a rule is too vague to code, this is where it shows.
5. **The breaker, second stage.** Now it attacks the code, and hands back tests that fail, not opinions.
6. **The freeze.** A fingerprint of the rules and the code is recorded. It is a long number that changes if a single letter of a file changes, so nothing can be altered unnoticed. Nothing runs on real data before this step.
7. **The check on the paper's own years.** The code runs on real data that is cut off where the authors' years end. The result is compared with the number the paper prints.
8. **The sealed run.** The code runs on all years. This is allowed once per paper, so nobody can try several versions and keep the one with the best later years.

When every paper has a result or is recorded as not tested, all of them are judged together.

## What does the check on the paper's own years show?

If our version of a recipe is right, it should give about the number the authors got for the same years. If it does not, something is wrong with it, and the cause may be looked for in those years only. A paper gets at most three such runs. If the third fails too, the paper is listed as not tested.

Some papers cannot be checked this way. The number they print rests on data that cannot be had for free, such as prices from the middle of a trading day, and free data cannot rebuild it. Such a strategy is still tested, and its page says that it was not checked against the paper's number, and why.

## How does the code avoid seeing the future?

A test on past data is fair only if, at each date, the code uses only what was known then. Otherwise it is like predicting Saturday's match with Sunday's newspaper in hand. This mistake is called look-ahead. Several things guard against it.

- **Written once.** Dates are handled by shared code called the engine, which no paper's code can change. What a rule decides today earns only what comes after today.
- **Late numbers stay late.** Inflation, for example, is published weeks after the month it describes. The rules give each such number a delay, and the engine holds it back that long.
- **Cut.** Cut the data off at a date and run again. Nothing decided up to that date may change.
- **Poison.** Replace all later data with nonsense. Earlier decisions must not move.
- **Nothing to find.** On made-up markets without any pattern, the strategy must not look profitable on average.
- **Planted mistakes.** Known look-ahead mistakes are put into toy strategies on purpose, and the checks must catch them. This tests the checks themselves.

## What is a strategy compared with?

Over the long run stock markets have mostly risen. A rule that holds the market most of the time would look good for that reason alone. So each strategy is judged by the comparison its own paper makes: against simply holding the same market, against a fixed mix (such as 60% shares and 40% bonds), or against the paper's own control, which is the plain version the authors set beside their rule.

## What about trading costs?

Results are shown before trading costs. No researched figure exists for the cost of trading a whole market many decades ago, so any number would be a guess.

Instead, each result comes with its break-even cost: the cost of one purchase or one sale that would have used up the whole return after publication. If it is tiny, the strategy probably earned nothing in practice. Its label can still say "still works", so read the two together.

## What outcomes can a paper get?

There are four. The rules below are checked in this order, and the first that fits decides. An average return is "clear" when it is about twice as large as its own uncertainty, or more. That ratio is called the t-statistic, and the line is drawn at 1.96. "Beyond luck" is explained in the next section.

1. **Never worked:** even in the paper's own years, our version shows no clear return.
2. **Too early to tell:** there are fewer than ten years of data after publication.
3. **Still works:** the return after publication is above zero, beyond luck. It is marked "weaker" if it also fell beyond luck.
4. **Faded:** the return after publication is lower than in the paper's own years, beyond luck.
5. **Too early to tell:** anything else. The page then shows how much of the original return is left, and which way it leans.

**Not tested** is not an outcome. It means that no fair test was possible, and the page gives the reason. Data may be missing, the check on the paper's own years may have failed three times, or the rule may have changed its position fewer than 20 times after publication, which is too few to judge. Such a paper stays in the count of 15, so that failures do not quietly disappear.

The rules are fixed and published before the first real run. That order matters: rules chosen after seeing results can be bent until they tell a pleasing story.

## Why does testing 15 at once need a correction?

If 15 people each flip a coin ten times, it is more likely than not that at least one of them gets eight or more heads. That person has no special skill. Test 15 strategies and one may look like a winner in the same way. So the project does three things.

- **It raises the bar.** The more strategies are tested together, the stronger a result must be to count as "beyond luck". Of the strategies labelled "still works", on average no more than about one in twenty should be there by luck. This is called the Benjamini-Hochberg method.
- **It checks again, more strictly.** Reshuffling the months ten thousand times shows how good the luckiest strategy looks by chance. A label that passes this too is marked "robust".
- **It leans on the average.** The firmest statement is the average return over all tested papers, before and after publication, not any single label.

Because the bar depends on all the papers, every label is provisional until each of the 15 has a result or is recorded as not tested.

## What do the evidence labels mean?

Each result says how much of it the project built itself. For all 15 papers the answer has the same shape: **the rule is rebuilt by this project, and the returns are not.** The code decides when to hold what. What the holdings earned comes from public sources that someone else computed. The label names them.

The main source is the data library of the economist Ken French. His market factor is the return of the whole US stock market above that of Treasury bills. His ten momentum portfolios are groups of shares sorted by how they did in the past year.

So no strategy here is rebuilt from scratch, and a mistake in a source would be a mistake here too. Ken French does not allow his data to be passed on. That is why the site shows averages and sums over several years, and never the return of a single month.

## How do I read a paper's page?

1. Look at the outcome, and at the sentence under it that gives the reason.
2. Look at the bars. Each is the average month of a block of years, and the red line marks the end of the publication year.
3. See whether our version was checked against the paper's number.
4. Look at the break-even cost.
5. Look at the evidence label, and at what the paper left unclear and how we chose.

## What is honest to claim?

If all goes well, the project can say how 15 published rules did on recorded history after they were published, by rules set in advance. It cannot say more than that.

- **It is not a forecast.** A label describes the past and says nothing certain about next year.
- **It is not blind.** How some of these strategies did later is already published, and some of it was seen during the design. The file `protocol/disclosure.md` lists what was seen.
- **Few years.** The time after publication is often too short to tell a small real effect from none.
- **Close, not identical.** Free data sometimes differs from what the authors used, and then the rule had to be adapted. The paper's page says where.
- **AI.** The project is built with AI assistance (Claude). The agents are closely related models, can share blind spots, and have probably met these papers before. One reader and a breaker are also weaker than two separate readers, because the breaker sees the first reading before it forms its own.

This is research, not investment advice. The project places no trades.

## What is not part of version 1?

The project was first planned for 100 papers, 85 of them about picking single stocks. On 1 January 2027, before any result on real data existed, the owner cut it to the 15 papers on whole markets. The stock papers need licensed data that could not be used in time.

Their code stays in the repository, tested on made-up data only. It includes a model of trading costs, the handling of company accounts, and a locked drive for the licensed data. The licence forbids loading that data into AI tools, so the drive was designed to open only while no AI is running, and to let out only a small report of summary numbers.

## Where do things stand today?

As of 1 January 2027:

- **Built, and tested on made-up data only:** the engine, the checks against look-ahead, the outcome rules, the statistics and the commands for the real runs.
- **Still drafts:** the rules of the project. They are frozen and published before the first real run.
- **Run on real data:** no strategy. **Papers with a result:** none.
- **In progress:** the first papers have their rules written down. None of the 15 has code yet.

The front page of the website counts how many papers have an outcome.

## Questions people ask

**Is this a backtest?** Yes. A backtest runs a rule on past data to see what it would have earned. The years that matter most here are those after publication, which the authors could not see.

**Can I use this to invest?** No. It describes the past, before trading costs.

**Does a paper prove that a strategy makes money?** No. It reports that a rule would have earned money in certain past years, often before costs.

**How were the 15 papers chosen?** By written rules from recorded inputs: the most cited papers on whole-market strategies that free public data can rebuild, with at most four of one kind. No result was used to choose them. `docs/paper-lists.md` has the details.

**What if the AI just remembers the answer?** It may. So no AI opinion decides an outcome: fixed code computes each one from the data. Memory could still bend a reading. The page numbers, the breaker and the written reasons are there to catch that.

**Can I repeat it?** Yes. The code is public and the data is free to download. The sources revise their files from time to time, so small differences are possible. Each result records which files it used.
