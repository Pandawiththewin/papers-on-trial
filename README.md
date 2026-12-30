# Papers on Trial

100 published trading-strategy papers, each tested on the years the authors studied and then on the years after publication, with trading costs included.

**Status: just started.** There are no results yet. The current step is working out what free data can honestly support: see [docs/data-notes.md](docs/data-notes.md).

## The plan

For each paper:

1. Read it and write down the exact trading rules.
2. Turn the rules into Python.
3. Try to break that code, looking for bugs and for look-ahead bias (using information that was not available at the time).
4. Test on the paper's original years, then on the years after it was published, with trading costs.
5. Give a verdict: **still works**, **faded** or **never worked**.

A 10-paper pilot comes first, to prove the pipeline. The finished project will have a public scoreboard site with charts and code for each paper, a written report of the overall findings, and a plain-English guide to how it all works.

## Ground rules

- The verdict rules are fixed before any results are seen.
- Every paper is labelled with its level of evidence. A strategy is never called "rebuilt" if the returns were computed by someone else.
- Testing 100 strategies at once means some will look good by luck, and the analysis has to account for that.
- Raw datasets and copies of the papers are not stored here.

## Prior work

The idea is not new. Academics have run large studies of published return predictors, including McLean and Pontiff (2016), Hou, Xue and Zhang (2020), and Chen and Zimmermann's [Open Source Asset Pricing](https://www.openassetpricing.com/).

## Other notes

- Built with AI assistance (Claude).
- This is research, not investment advice. The project places no trades.
