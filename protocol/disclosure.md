# Disclosure: results seen before the rules were frozen

Status: draft. This page lists published results that were seen while the rules and lists were being written. It names what was seen, never the numbers.

Version 1 of the project tests 15 whole-market papers (`protocol/scope.yaml`). What was seen about them comes first. What was seen about the stock papers is kept further down.

## Seen about the market papers (2026-12-30 and 2026-12-31)

Drafted on 2027-01-01 from the project's research notes, for the lead to check. "The design research" means the AI agents that surveyed the papers and wrote the first designs on 2026-12-30, before any rule was fixed. They opened papers, search results and data files. They computed no return of any of these strategies.

**Later studies about papers on the list, or about the same effect.**

| Paper | What was seen | How | What it could bias |
|---|---|---|---|
| Lucca and Moench 2015 (listed) | A study of 2021 whose title says that the effect is disappearing | The title only | How the stand-in for the paper's rule is built, which uses daily closes because the paper's afternoon prices are not free |
| Hong, Torous and Valkanov 2007 (listed) | A study of 2015 that found weaker results | A search summary only | How the paper's regression is turned into a trade, which is partly this project's choice |
| McConnell and Xu 2008 (reserve) | A study of 2025 that reports the effect gone after 2001. This remark stands in the list itself | The study's abstract page | Whether this reserve is ever used |
| Ariel 1987 (listed) | The notes call it a near-duplicate of McConnell and Xu 2008. So the 2025 study bears on it too. McConnell and Xu's own sample runs to 2005, long after Ariel's paper, and the notes quote a result from it | As above, and a third party's summary | How the days of Ariel's rule are read |
| Campbell and Thompson 2008, Rapach, Strauss and Zhou 2010, Driesprong, Jacobsen and Maat 2008, Neely and others 2014 (listed), Kelly and Pruitt 2013 (reserve) | Welch and Goyal 2008, an audit of predictors of the stock market, which reports that most of them fail. It is about predictors of this kind, and the notes do not say how each of these papers fared | The paper | The choice of a predictor. It is made by a written rule for this reason |
| Barroso and Santa-Clara 2015 (listed) | A study of 2020 that reports poor later results for another way of scaling a strategy by its risk (Moreira and Muir 2017, not listed) | The study's abstract or text | How strictly the scaling is read |
| Cooper, McConnell and Ovtchinnikov 2006 (reserve) | The authors' own follow-up of 2009. The notes take the trading rule from it and quote no result | The paper | Whether the rule is the 2006 paper's |

For the other listed papers (Kamstra, Kramer and Levi 2003; Bouman and Jacobsen 2002; Savor and Wilson 2013; Asness, Frazzini and Pedersen 2012; Yuan, Zheng and Zhu 2006; Faber 2007; Balvers and Wu 2006) the notes name no later result.

**Results from the papers' own years.** The notes quote returns or other results that Lucca and Moench, Savor and Wilson, Kamstra, Kramer and Levi, Barroso and Santa-Clara, and McConnell and Xu report for their own samples, some of them from summaries. These are not later results, but whoever read the notes knows what a rebuild should show.

**Later results of papers that were surveyed and not listed.** The notes report how technical trading rules on the Dow did after an earlier paper's sample, how the gap between Democratic and Republican presidencies did after its paper's sample, and how volatility management did. The first could colour the two trend papers (Neely and others 2014; Faber 2007). None of the three was a reason for leaving a paper out: the reasons are in the list.

**Data files that were opened.** The design research downloaded files of Ken French, Goyal, Shiller and others that run to 2025 or 2026, and read their headers and date ranges. By its own account it computed no strategy return from them.

**What the rules for market papers owe to this.** The notes warn that verdicts on papers with known follow-ups are not blind, and say that thresholds must be set without them. The rules on the 20 position changes and on measuring against a benchmark were proposed on the same day, by an agent that had read the survey with these remarks.

## What the models knew before they began

Every AI model used in this project has read the finance literature. So the lead and the agents know in broad terms how some of these 15 strategies did after publication, and that returns of published strategies fell on average. The rules of this project, and the choices below, were written with that knowledge and could not be written without it. Nobody can list what a model remembers, so this page cannot be complete.

- **The size of the list.** On 2027-01-01, before any result on real data existed, the project was cut from 100 papers to the 15 market papers. The reasons were the data licence and the time.
- **The cap of four papers per family.** Accepted on 2027-01-01. The list had been drawn on 2026-12-31.
- **The predictor of Campbell and Thompson 2008.** Fixed by a rule on 2027-01-01, before any result on real data existed. The design research had read the paper and had suggested one predictor. The rule does not use that suggestion.
- **The rules for a failed rebuild and for replacing a paper.** Written down for market papers on 2027-01-01.

The freeze prevents one thing: fitting the rules to this project's own numbers. It does not make the project blind.

## Not part of version 1: seen about the stock papers

Version 1 has no stock papers. This part is kept because the verdict rules are shared, and because the stock papers may be tested later.

### Seen while the paper lists were drafted (2026-12-31)

- **What.** An AI agent printed the first rows of two input tables to learn their layout: OSAP's signal table and the project's table of data needs per paper. The rows included the columns `Return`, `T-Stat`, `Evidence Summary`, `Predictability in OP` and OSAP's citation counts, for about ten signals of eight papers.
- **When.** At the start of the work, before any list or main-signal decision existed.
- **Possible effect.** Seven of the eight papers have a single signal or no usable one, so there was nothing to choose. One, Abarbanell and Bushee 1998, has three usable signals. Its main signal is the one its abstract names first.
- **How the choices were made.** Every choice between several signals was made from the paper's abstract by the written rule. No return, t-statistic or OSAP citation count was used. The script that builds the lists refuses to read those columns.
- **Also seen.** Some abstracts state results in their text. The project's survey of market papers quotes returns and Sharpe ratios from some papers, and reports from later studies. None of this was used to screen or rank a paper.

### Seen while the reading step was tried (2027-01-01)

- **What.** The first version of the reader's instructions showed an example of a file of a paper's own numbers. The AI that wrote the instructions filled the example from memory, and the figures turned out to be real ones of the first paper read with those instructions (Jegadeesh 1990): the return and t-statistic of its main portfolio, its sample months and a page number. Both readers of that paper saw the example before they opened the paper. One of them reported it.
- **Possible effect.** That the two readers agree on this paper's main number and sample is not independent evidence. Their rules were written with no example to lean on.
- **Also.** The first readers had to find their paper on the web. Search results showed one of them a one-line description, from later work, of the signal of the paper it was looking for (Sloan 1996). That reader found no copy it was allowed to use and wrote nothing. Another reader opened the first part of `docs/data-notes.md`, which says how another project weights its portfolios and gives that project's name for this paper's signal, with no recipe and no result.
- **What was changed.** The example now carries invented figures. Readers no longer use the web: a separate agent, the librarian, fetches the papers and never says what they contain. The reader's page now lists what may be read, and the rest of the repository is off limits.
- **Later the same day.** One reader of a second paper (Novy-Marx 2013) opened `protocol/fundamentals_rules.yaml`, a file of engine settings that its page did not allow, to learn how many months the engine waits for company accounts. It also saw the titles of recent commits, one of which sums up the settled rules of another paper. It saw no result, changed no rule because of it, and said so in its notes. The agent that attacks the code of the first paper (Jegadeesh 1990) read four pages under `docs/` that were not on its list: the pages for the coder and for the reader, the page on settling two readings, and `docs/data-notes.md`. None of them holds a result about that strategy.
- **What was changed after that.** The reader's page now allows the two files of engine settings and forbids the history of the repository. The breaker's page now says that its reading list is complete, and forbids the history as well.

### Seen during the design research (2026-12-30)

Drafted on 2027-01-01 from the research notes and `docs/data-notes.md`, for the lead to check. All of it was seen by AI agents of the design research.

- **A release log of Open Source Asset Pricing (OSAP).** One agent opened about the first 150 lines of `storage_checks.txt`. They print average returns by period, the years after publication included, for the whole release and for about 13 signals. The notes do not name the signals. The agent reported it and says it used none of it. It was writing the checks that a rebuild must pass. Possible effect: the bands of those checks, and the expectations behind the verdict rules.
- **OSAP's notes on a change of data format.** Another agent saw a table with average returns after 2010 for 11 signals that involve industries. The notes do not name them. The agent reported it and says it used none of it. Possible effect: the treatment of industry data.
- **The same notes, another table.** The notes copy average returns and t-statistics of three signals (price, size and short-term reversal) under the old and the new data format. They do not say which years these cover, so they may include years after publication. They belong to two papers of the stock list, Banz 1981 and Jegadeesh 1990, and to a reserve, Blume and Husic 1973. They were used to judge how much results move between data versions. Possible effect: the same bands.
- **Studies of trading costs.** The notes copy a published table (Novy-Marx and Velikov) with returns before and after costs for twelve strategies from 1963 to 2013, a span that runs past the publication of many of the papers behind them: among others size, value, momentum, accruals, asset growth and short-term reversal. They also hold turnover and costs, up to 2017, of portfolios sorted on size, value, momentum and short-term reversal, worked out from OSAP's cost files, whose rows also hold returns. Possible effect: the cost model and its checks.
- **Averages over the whole body of such papers.** The notes quote the average fall in returns after publication, or the share of results that survive, from many studies, among them McLean and Pontiff 2016, Hou, Xue and Zhang 2020, Chen and Zimmermann 2020, Jensen, Kelly and Pedersen 2023, Chen and Velikov 2023, Jacobs and Mueller 2020, and Rodeski and Vojtko 2026. Possible effect: the verdict rules themselves, which the 15 market papers share. The notes say that the thresholds come from error rates in simulations, and that the order of the cost step was argued from one of these averages.
- **OSAP's file of monthly returns.** Agents opened it to count months, and to measure how much returns vary and move together. One agent worked out the typical monthly variation after publication, over all signals at once. By their own account none worked out an average return after a paper's own years. For the papers' own years averages were worked out, to set the bands.
- **`docs/data-notes.md`.** It records dates, counts and terms of use measured from the same files. It holds no return and no later result of a listed paper.
- **`docs/paper-lists.md`.** It holds no result.
