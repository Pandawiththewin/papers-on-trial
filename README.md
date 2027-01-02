# Papers on Trial

> **Scope change, 1 January 2027.** Version 1 of this project tests 15 whole-market strategies on free public data. The 85 stock-picking papers described below need licensed data and are not part of version 1. This was decided before any result on real data existed. The rest of this page still describes the full design and is being brought up to date.

100 published trading-strategy papers, each tested on the years the authors studied and then on the years after publication, with trading costs included.

New here? [How it works](docs/how-it-works.md) explains the whole project in plain English and needs no finance background.

**Status:** the design is approved (see `docs/superpowers/specs/`). The engines for stock strategies, whole-market strategies, trading costs and company accounts, and the verdict rules, are built and tested on made-up data only. No real data has been used and there are no results yet.

## The plan

For each paper:

1. Read it and write down the exact trading rules.
2. Turn the rules into Python.
3. Try to break that code, looking for bugs and for look-ahead bias (using information that was not available at the time).
4. Test on the paper's original years, then on the years after it was published, with trading costs.
5. Give one of five outcomes, fixed in advance: **still works**, **faded**, **never worked**, **no profit after costs** or **too early to tell**.

A 10-paper pilot comes first, to prove the pipeline. The finished project will have a public scoreboard site with charts and code for each paper, a written report of the overall findings, and a plain-English guide to how it all works.

## Run it

Requires Python 3.12 or later.

    python -m venv .venv
    .venv/Scripts/python.exe -m pip install -e ".[dev]"
    .venv/Scripts/python.exe -m pytest
    .venv/Scripts/python.exe -m pot run-synth cases/toy_momentum
    .venv/Scripts/python.exe -m pot judge-synth cases/toy_momentum --world fading
    .venv/Scripts/python.exe -m pot battery cases/toy_momentum
    .venv/Scripts/python.exe -m pot judge-synth cases/toy_trend --world fading
    .venv/Scripts/python.exe -m pot check-case cases/toy_momentum
    .venv/Scripts/python.exe -m pytest cases/<paper id>
    .venv/Scripts/python.exe -m pot check-case cases/<paper id> --code-only
    .venv/Scripts/python.exe -m pot compare-readings cases/<paper id>
    .venv/Scripts/python.exe -m pot freeze-protocol --check
    .venv/Scripts/python.exe -m pot verify-protocol
    .venv/Scripts/python.exe -m pot verify-released
    .venv/Scripts/python.exe -m pot site-data
    .venv/Scripts/python.exe -m pot scan .

`run-synth` runs a toy momentum strategy on a synthetic stock market with a planted effect and prints its average monthly return and t-statistic. `judge-synth` runs the same strategy through the full verdict rules on a 50-year synthetic market: `--world lasting` (the effect never stops) should print "Still works", `--world fading` (it stops when the paper's sample ends) "Faded", and `--world none` "Never worked". `battery` checks that a case does not use information from the future and exits non-zero if any check fails.

The same three commands work on whole-market cases, which decide how much of a market to hold instead of which stocks to buy: `cases/toy_turn_of_month`, `toy_trend`, `toy_scaled_factor` and `toy_stock_bond`. They run on a made-up market with an effect that suits the case, and name that effect in the last line of `run-synth` and `judge-synth`. For these cases `judge-synth` also prints how often the position changed, how much was traded, the one-way trading cost that would eat the whole return, and whether there were at least 20 position changes after publication.

Cases that declare company accounts (`cases/toy_asset_growth`, `cases/toy_earnings_yield`) work with the same three commands. They run on a made-up world where low asset growth and a high earnings yield are followed by high returns, and `run-synth` and `judge-synth` name that effect in their last line. For any stock case, `judge-synth --costs` judges the returns after trading costs on made-up spreads, and prints turnover, cost, where the spreads came from, and the verdict at half and double cost.

`check-case` checks all files of a case (the rules, the record of the copy that was read, the paper's own numbers, the notes on decisions, the code, the look-ahead battery, the case's own tests), prints PASS or FAIL with a reason for each, and exits non-zero if any fails; `--quick` leaves out the battery and the tests. `--code-only` is for the coder, who must not have the paper's numbers: it does not ask for them, and fails if they are there. `compare-readings` compares two separate readings of one paper and writes where they differ to `agreement.yaml`. `freeze-case` runs the same checks as `check-case` in full and, if they pass, records the fingerprints of the rules, the code, the paper's numbers and the record of the copy in `frozen.yaml`; after that, `check-case` fails if one of them changes.

`freeze-protocol --check` lists what still blocks the freeze of the project's own rules, and exits non-zero while anything does. `freeze-protocol --version v1.0` writes the frozen file once nothing blocks it, and `verify-protocol` checks that the frozen rules have not changed since.

`verify-released` re-checks the signature and the statistics of every report in `results/released/`. `site-data` writes the files the website reads, `site/data/`, from those reports, the case folders and the two paper lists, and from nothing else; it refuses if a report fails its checks or a case changed after it was frozen. Run it again after any of them changes. `--as-of 2027-01-31` sets the date the site shows. `scan` looks for licensed-looking content in a folder and prints rule names and counts; a file is identified by a short hash, because its name could hold data too. On macOS or Linux use `.venv/bin/python`.

## What is where

- `docs/how-it-works.md`: the plain-English guide to the whole project, for a reader with no finance background.
- `cases/`: one folder per strategy, with its rules in `spec.yaml`, its code in `signal.py`, the numbers the paper itself reports in `targets.yaml` and a record of which copy of the paper was read in `paper.yaml`. The `kind` in the spec is `stock` or `market`. `docs/writing-a-case.md` describes every file and field. So far there are toy cases and the first records of the pilot papers.
- `docs/roles/`: the instructions given to the four kinds of AI agent that work on a paper. The librarian finds a free and legal copy. The reader writes down the paper's rules. The coder turns the rules into code without ever seeing the paper. The breaker tries to show that the code is wrong. In the pilot two readers read each paper separately, and `docs/roles/settling.md` says how their two readings become one. `protocol/disclosure.md` lists what went wrong along the way and what was seen that should not have been.
- `pot/trial/`, `pot/portfolio/`: run and judge a stock case.
- `pot/market/`: the same for a whole-market case, with its own look-ahead checks.
- `pot/costs/`: the cost engine, which estimates what each stock trade costs and takes it off the return. `judge-synth --costs` uses it on made-up data.
- `pot/fundamentals/`: the accounting engine, which links company accounts to stocks and decides from which month a number could have been known. The two toy cases with accounts use it.
- `pot/battery/`, `pot/stats/`, `pot/synth/`, `pot/vault/`: the look-ahead checks, the statistics and verdicts, the made-up data, and the wall around licensed data.
- `protocol/`: the rules, kept apart from the code: `verdict_rules.yaml`, `cost_rules.yaml` (trading costs), `market_rules.yaml` (whole-market strategies), `fundamentals_rules.yaml` (company accounts) and `release_rules.yaml` (what may leave the vault). They are drafts until the protocol is frozen. `freeze_set.yaml` lists what the freeze will hold.
- `pot/protocol/`, `DEVIATIONS.md`: the freeze of the rules and the record of every change made after it.
- `protocol/lists/`: the lists of stock and market papers and the inputs they were made from. They are a draft for review, not the final 100; `docs/paper-lists.md` says how they were made.

Code is licensed GPL-2.0-only (see `LICENSE`); text is CC BY 4.0.

## The wall around licensed data

Some of the data comes under a licence that forbids loading it into AI tools, and this project is built with one. So licensed files live on an encrypted drive that is open only while no AI is running, and only a small report leaves it: monthly returns of portfolios with at least 20 stocks a side, rounded, with no names or stock numbers, and for the final run the trading costs as one total per year. The rules are in `protocol/release_rules.yaml`, the code in `pot/vault/`, and the owner's setup steps in `docs/owner-setup.md`.

This guards against accidents and careless code, not against code written to leak on purpose. A report's signature shows that it was signed with the vault's key and not changed since; it does not prove the numbers are right. So far the wall has only been tested on made-up data.

## Ground rules

- The verdict rules are fixed before any results are seen. Nothing is frozen yet. The freeze will store a fingerprint of every rule file of version 1, of the list of market papers and of the code that gives the verdicts in `protocol/FROZEN-v1.0.yaml`, and it will be published before the first run that computes a return from real data. After that, only the numbers named in the calibration clause of `protocol/freeze_set.yaml` may change, once, in version 1.1. Any other change needs an entry in `DEVIATIONS.md`, or `verify-protocol` fails; the public tests run it on every change.
- Every paper is labelled with its level of evidence. A strategy is never called "rebuilt" if the returns were computed by someone else.
- Testing 100 strategies at once means some will look good by luck, and the analysis has to account for that.
- Raw datasets and copies of the papers are not stored here.

## Prior work

The idea is not new. Academics have run large studies of published return predictors, including McLean and Pontiff (2016), Hou, Xue and Zhang (2020), and Chen and Zimmermann's [Open Source Asset Pricing](https://www.openassetpricing.com/).

## Other notes

- Built with AI assistance (Claude).
- This is research, not investment advice. The project places no trades.
