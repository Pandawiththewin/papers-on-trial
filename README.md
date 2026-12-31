# Papers on Trial

100 published trading-strategy papers, each tested on the years the authors studied and then on the years after publication, with trading costs included.

**Status:** the design is approved (see `docs/superpowers/specs/`). The portfolio engine and the verdict rules are built and tested on made-up data only. No real data has been used and there are no results yet.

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
    .venv/Scripts/python.exe -m pot verify-released
    .venv/Scripts/python.exe -m pot scan .

`run-synth` runs a toy momentum strategy on a synthetic stock market with a planted effect and prints its average monthly return and t-statistic. `judge-synth` runs the same strategy through the full verdict rules on a 50-year synthetic market: `--world lasting` (the effect never stops) should print "Still works", `--world fading` (it stops when the paper's sample ends) "Faded", and `--world none` "Never worked". `battery` checks that a case does not use information from the future and exits non-zero if any check fails. `verify-released` re-checks the signature and the statistics of every report in `results/released/`. `scan` looks for licensed-looking content in a folder and prints rule names and counts; a file is identified by a short hash, because its name could hold data too. On macOS or Linux use `.venv/bin/python`.

Code is licensed GPL-2.0-only (see `LICENSE`); text is CC BY 4.0.

## The wall around licensed data

Some of the data comes under a licence that forbids loading it into AI tools, and this project is built with one. So licensed files live on an encrypted drive that is open only while no AI is running, and only a small report leaves it: monthly returns of portfolios with at least 20 stocks a side, rounded, with no names or stock numbers. The rules are in `protocol/release_rules.yaml`, the code in `pot/vault/`, and the owner's setup steps in `docs/owner-setup.md`.

This guards against accidents and careless code, not against code written to leak on purpose. A report's signature shows that it was signed with the vault's key and not changed since; it does not prove the numbers are right. So far the wall has only been tested on made-up data.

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
