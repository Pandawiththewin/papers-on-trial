# How Papers on Trial works

This guide explains in plain words how the project is meant to work. Nothing has yet run on real data.

## What does the project ask?

Researchers publish papers that say: follow this rule for buying and selling shares (stocks), and you would have made money. Think of each paper as a recipe, and of this project as a tester of recipes. It turns the rules of 100 papers into computer code and asks two questions of each. Did the recipe work in the years the authors studied, and did it keep working after publication, when everyone could read it? Where it can, it also takes off estimated trading costs.

## What is a trading strategy from a paper?

A fixed rule that a computer could follow. Here is a made-up one.

> Each month, rank all companies by the street number of their head office. Buy shares in the 10% with the lowest numbers and bet against the 10% with the highest (by selling borrowed shares, which pays off if prices fall). From 1950 to 1980 the low numbers beat the high by half a percent a month. (All invented.)

The ranking number is called the signal; what a group of shares earns is its return. The claim is the gap between the two groups' returns.

Real papers rank by last year's price change, company size or figures from companies' published accounts. Fifteen of the 100 pick no shares: their rule says how much of a whole market to own, and when.

## Why can a strategy look good and fail later?

- **Luck among many attempts.** Researchers try many rules on the same past data, and those that happen to look good get written up.
- **Trading costs.** Many papers report returns before trading costs. A rule that trades often, in small companies' shares that are costly to trade, can lose its whole profit.
- **A published edge can get traded away.** Once a rule is public, anyone can follow it, and their trading can move prices until little of the advantage (the edge) is left.

The project measures whether returns fell after publication, not why.

## How is one paper tried?

In six steps. AI agents of four kinds do the first four, each with one job and rules on what it may read. Reader, coder and breaker never see a result from real data.

1. **The librarian** looks for a free, legal copy of the paper; failing that, the project's owner saves one by hand. The readers of step 2 never use the web, where later work about a paper could bend their reading.
2. **The readers**, two per paper in the ten-paper pilot, each read the paper alone and write down its rules, with page numbers, and what it leaves open. The AI that coordinates the project decides between differing readings in writing: the one closest to the paper's words, never the one expected to earn more. This finds unclear passages; agreement does not prove a reading right.
3. **The coder** turns the rules into code without ever seeing the paper or what it found: its copy of the project does not even hold the paper's numbers. Rules too vague to code come to light.
4. **The breaker** tries to prove the code wrong. Before seeing the code, it checks the rules against the paper and writes tests with answers worked out by hand. It hands back tests that the code fails, not opinions.
5. **The check on the paper's own years.** The code runs on real data cut off where the authors' data stopped. The result is compared with the paper's numbers and with returns that Open Source Asset Pricing, a public academic project, published for the same strategy. Where it exists, the second comparison decides whether the code is accepted; a gap to the paper is reported. This should catch code that trades some other strategy before the later years are seen; a paper that cannot be mended drops to a lower evidence level (see below).
6. **The test on the later years** is allowed once per paper, after a fingerprint of the rules and code is recorded so neither can change unnoticed. So no version can be chosen for its later results.

## How does the code avoid seeing the future?

A test on past data is fair only if, at each date, the code uses only what was known then. Otherwise it is like predicting Saturday's match with Sunday's newspaper in hand. This mistake is called look-ahead.

- **Written once.** The steps where look-ahead usually hides (when a figure counts as known, when shares are bought) live in shared code called the engine, which no paper's code can change.
- **Cut.** Cut the data off at a month and run again, on made-up data and later on real data: nothing decided up to that month may change.
- **Poison.** Replace all later data with nonsense: earlier decisions must not move.
- **Availability.** A figure from a company's accounts is used only once it could have been known: accounts for 1990 came out some months into 1991.
- **Nothing to find.** On made-up markets with no pattern, the strategy must not look profitable on average.
- **Bad patterns.** A program searches the code for known ways of reaching forward in time.
- **Planted bugs.** Ten known look-ahead mistakes are put in one at a time, and the checks must catch each. This tests the checks themselves.

## What does trading cost?

At any moment a share has two prices, a higher one to buy at and a lower one to sell at; the gap is the bid-ask spread. Whenever a strategy changes its holdings, each share bought or sold is charged half that month's spread, and the total comes off the return.

What is rough: before May 2001 the spread itself is an estimate, and some costs are left out, such as a large order pushing up the price it pays, and the fee for borrowing shares. So each result is also shown at half and double cost. Whole-market strategies have no cost estimate; they are judged and labelled "before costs".

## What outcomes can a paper get?

The rules are checked in order, and the first that fits decides. "Clear" means an average monthly return at least about twice its own uncertainty (a t-statistic of 1.96 or more). "Beyond luck" is defined in the next section.

| Outcome | Plain meaning |
|---|---|
| Never worked | Even in the paper's own years, before costs, neither our version nor a second, independent one shows a clear profit |
| Too early to tell | Fewer than ten years of data after publication |
| Still works | It made money after publication and after costs, beyond luck ("weaker" if it also fell beyond luck) |
| No profit after costs | In the paper's own years, no clear profit once costs are taken off |
| Faded | It earned less after publication than in its own years, beyond luck |
| Too early to tell | Anything else; the result shows how much of the original return is left |

These rules were written before the project had any result, and are to be published and frozen before the first run on real data (today they are drafts). That order matters: rules chosen after seeing results can be bent until they tell a pleasing story.

## Why is testing 100 strategies at once a problem?

If a hundred people each flip a coin ten times, about five will get eight or more heads. Test 100 strategies and a few will look like winners the same way. So the project:

- **Raises the bar.** The more strategies are tested together, the stronger a result must be to count as "beyond luck". Of those labelled "still works", on average no more than about one in twenty is there by luck (the Benjamini-Hochberg method).
- **Checks again, more strictly.** Reshuffling the months ten thousand times shows how good the luckiest strategy looks by chance. A strategy that beats that gets a "robust" badge (a Romano-Wolf bootstrap).
- **Plans a placebo.** The outcome rules will be applied to random numbers, to count the labels luck hands out.
- **Stands behind the average.** Its main claim is the average return over all strategies, before and after publication, not any single label.

## Why can the AI never see the stock data?

The monthly records of US shares, and company accounts, come under a university subscription that forbids loading them into AI tools. This project is built with an AI tool, so the AI never sees them: it works on made-up data, and on public data about whole markets and groups of shares.

Real runs happen on a password-locked drive, called the vault, on the owner's computer. The owner quits the AI and starts one program, which refuses to work while the AI is running and locks the drive afterwards. Only a small report of summary numbers gets out: this is the wall.

Even a summary can leak: an average over one share is that share's own return, and two reports that differ by one share can be subtracted to reveal it. So the release rules demand at least 20 shares in each group every month, none too large a part, and let returns out only as the rounded gap between the groups. Each new report is checked against all earlier ones.

This guards against accidents and careless code, not against code written to leak on purpose. So the owner reads each paper's code before it runs.

## What is honest to claim?

Every result carries an evidence level, saying how much of it the project built itself:

- **Rebuilt from stock-level data:** our code did everything, starting from single shares.
- **Rebuilt from public series:** our code, on free public data.
- **Their signal, our portfolios:** Open Source Asset Pricing's signal; our groups of shares (portfolios) and costs.
- **Evaluated only:** their published returns, before costs; we only judge them.

The limits, besides the rough costs above:

- **Data.** Today's data, in a newer format than the authors had. Company accounts as corrected later, not as investors saw them. Shares matched to their companies' accounts with hindsight.
- **Statistics.** The years after publication are often too few to tell a small real effect from none. Fixing the rules in advance is not a blind test: how these strategies did later is already published, and some of it was seen during the design.
- **AI.** Built with AI assistance (Claude). The agents are closely related AI models, can share blind spots, and have probably seen these papers before.

This is research, not investment advice. The project places no trades.

## Where do things stand today?

As of 2027-01-01:

- **Built and tested, on made-up data only:** the engine, the look-ahead checks, the cost and outcome rules, the statistics and the wall.
- **Run on real data:** nothing. **Papers with a result:** none.
- **In progress:** the ten-paper pilot. One paper is coded and with the breaker; others are being read or wait for a copy.
- **Website:** a skeleton with made-up numbers, labelled as such, not published.
- **Not yet built:** the comparison with Open Source Asset Pricing and the fall-back to its figures; company accounts inside the vault; the placebo.
- **Not yet done:** freezing the draft rules and paper lists; the real vault; licensed data; any real run; 90 more papers; the findings report.

## Questions people ask

**Is this a backtest?** Yes: it runs rules on past data to see what they would have earned. The years that matter most are those after publication, which the authors could not see.

**Can I use this to pick stocks?** No. A label describes the past, under rough cost estimates, and says nothing about next year.

**Does a paper prove that a strategy makes money?** No. It reports that a rule would have earned money in certain past years, often before costs.

**How are the 100 papers chosen?** By written rules from recorded inputs: the most cited papers that the available data can rebuild. The lists are still drafts.

**What if the AI just remembers the answer?** It may. So no AI opinion decides outcomes: fixed code computes each one from the data. Memory could still bend a reading; page numbers, the breaker and, in the pilot, a second reader and the owner are there to catch that.

**May the AI see the results?** The project's reading is yes: summary results are research output, not licensed data. The owner must confirm that judgement against the licence terms before any real run.

**Will many papers end as "too early to tell"?** The design expects so. In its simulations on made-up data, 15% to 55% of strategies ended there.

**Why not use free data for everything?** The whole-market strategies do. Picking stocks needs the return of every US share, including companies that later went bust, and no free source of those was found. A test on survivors alone flatters most strategies.
