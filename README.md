# Papers on Trial

Fifteen published trading strategies for whole markets, each turned into code and tested twice: on the years the authors studied, and on the years after the paper came out.

**There is no result yet.** No strategy has been run on real data. Everything so far is built and tested on made-up data, and the project's rules are still drafts. They are frozen and published before the first real run.

New here? [How it works](docs/how-it-works.md) explains the whole project in plain English and needs no finance background.

## What it does

A whole-market strategy never picks single companies. Its rule says how much of a whole market, or of a few ready-made groups of shares, to hold, and when. For each of the 15 papers in `protocol/lists/market_papers.yaml`:

1. One AI agent reads the paper and writes down the exact rules, with page numbers.
2. A second agent, the breaker, holds those rules against the paper before any code exists.
3. A third agent, the coder, turns the rules into Python without ever seeing the paper.
4. The breaker tries to break that code, looking for bugs and for look-ahead bias (using information that was not available at the time).
5. The rules and the code are frozen. Then the strategy runs on the paper's own years, at most three times, and is compared with the number in the paper.
6. It runs on all years, once.
7. When every paper is done, all are judged together.

A paper gets one of four outcomes, by rules set in advance: **still works**, **faded**, **never worked** or **too early to tell**. Or it is listed as **not tested**, with the reason, and stays in the count.

- **After publication** means the months from the January after the year of publication up to December 2025. All of it is recorded history. Nothing is tested on the future.
- **The comparison is the paper's own.** Each strategy is judged against what its paper compares it with: simply holding the same market, a fixed mix, or the paper's own control.
- **Not every paper can be checked against its printed number.** Where free data cannot rebuild that number, the strategy is still tested, and its page says that it was not checked against the paper's number, and why.
- **Results are shown before trading costs**, with the break-even cost: the cost of one purchase or one sale that would have used up the whole return. No researched cost exists for trading a whole market decades ago.
- **The timing rules are rebuilt here, the returns are not.** They were computed by others, for example Ken French's market factor. Every result names whose returns it rests on.

The finished project will have a website with a page for each paper and a written report of the overall findings.

## What was cut and why

On 1 January 2027, before any result on real data existed, the owner cut the project from 100 papers to these 15. The other 85 are about picking single stocks. They need licensed data that could not be used in time.

The code for them stays in the repository: the model of trading costs, the handling of company accounts and the locked drive for licensed data. It is built and tested on made-up data, and it is not part of version 1. `protocol/scope.yaml` holds the scope.

## Run it

Requires Python 3.12 or later.

    python -m venv .venv
    .venv/Scripts/python.exe -m pip install -e ".[dev]"
    .venv/Scripts/python.exe -m pytest
    .venv/Scripts/python.exe -m pot run-synth cases/toy_trend
    .venv/Scripts/python.exe -m pot judge-synth cases/toy_trend --world fading
    .venv/Scripts/python.exe -m pot battery cases/toy_trend
    .venv/Scripts/python.exe -m pot check-case cases/toy_trend
    .venv/Scripts/python.exe -m pytest cases/<paper id>
    .venv/Scripts/python.exe -m pot check-case cases/<paper id> --code-only
    .venv/Scripts/python.exe -m pot public-data list
    .venv/Scripts/python.exe -m pot freeze-protocol --check
    .venv/Scripts/python.exe -m pot verify-protocol
    .venv/Scripts/python.exe -m pot verify-released
    .venv/Scripts/python.exe -m pot site-data
    .venv/Scripts/python.exe -m pot scan .

`run-synth` runs a toy strategy on a made-up market with a planted effect and prints its average monthly return and t-statistic. `judge-synth` runs the same strategy through the full verdict rules: `--world lasting` (the effect never stops) should print "Still works", `--world fading` (it stops when the paper's sample ends) "Faded", and `--world none` "Never worked". It also prints how often the position changed, how much was traded, the break-even cost, and whether there were at least 20 position changes after publication. `battery` checks that a case does not use information from the future and exits non-zero if any check fails.

There are four whole-market toy cases: `cases/toy_turn_of_month`, `toy_trend`, `toy_scaled_factor` and `toy_stock_bond`. Each runs on a made-up market with an effect that suits it, and the last line of the output names that effect.

The same commands work on the toy cases that pick stocks (`cases/toy_momentum`, and with company accounts `toy_asset_growth` and `toy_earnings_yield`), which are not part of version 1. For these, `judge-synth --costs` also takes off trading costs on made-up spreads.

`check-case` checks all files of a case (the rules, the record of the copy that was read, the paper's own numbers, the notes on decisions, the code, the look-ahead battery, the case's own tests), prints PASS or FAIL with a reason for each, and exits non-zero if any fails; `--quick` leaves out the battery and the tests. `--code-only` is for the coder, who must not have the paper's numbers: it does not ask for them, and fails if they are there. `freeze-case` runs the same checks as `check-case` in full and, if they pass, records the fingerprints of the rules, the code, the paper's numbers and the record of the copy in `frozen.yaml`; after that, `check-case` fails if one of them changes.

`public-data list` names the free public series a market case may use. `market-run` starts the real runs of a case. It refuses until the project's rules and the case are frozen. `docs/writing-a-case.md` describes these commands.

`freeze-protocol --check` lists what still blocks the freeze of the project's own rules, and exits non-zero while anything does. `freeze-protocol --version v1.0` writes the frozen file once nothing blocks it, and `verify-protocol` checks that the frozen rules have not changed since.

`verify-released` re-checks the signature and the statistics of every report in `results/released/`. `site-data` writes the files the website reads, `site/data/`, from those reports, the case folders and the list of papers that `protocol/scope.yaml` names, and from nothing else; it refuses if a report fails its checks or a case changed after it was frozen. Run it again after any of them changes. `--as-of 2027-01-31` sets the date the site shows. `scan` looks for licensed-looking content in a folder and prints rule names and counts; a file is identified by a short hash, because its name could hold data too. On macOS or Linux use `.venv/bin/python`.

## What is where

- `docs/how-it-works.md`: the plain-English guide to the whole project. The website shows the same text.
- `cases/`: one folder per strategy, with its rules in `spec.yaml`, its code in `signal.py`, the numbers the paper itself reports in `targets.yaml` and a record of which copy of the paper was read in `paper.yaml`. `docs/writing-a-case.md` describes every file and field. The folders `toy_*` are small made-up examples. Some folders belong to reserves or to stock papers, which version 1 does not test.
- `docs/roles/`: the instructions given to the AI agents. The librarian finds a free and legal copy of a paper. One reader writes down its rules. The coder turns them into code without ever seeing the paper. The breaker reads the rules against the paper and then attacks the code. The lead, the AI that runs the project, settles open points in writing (`docs/roles/settling.md`).
- `pot/market/`: runs and judges a whole-market case, with its own look-ahead checks, and holds the real runs.
- `pot/public/`: fetches the free public files and turns them into the series a case may use. `docs/data-notes.md` says what each source allows.
- `data/public/`: where the fetched files go. Git ignores the folder, and the files are never committed.
- `results/released/market/`: where the public record of every real run will go. A record holds averages and sums over at least five years, never the return of a month. There is none yet.
- `pot/battery/`, `pot/stats/`, `pot/synth/`: the look-ahead checks, the statistics and verdicts, and the made-up data.
- `protocol/`: the rules, kept apart from the code. `scope.yaml` says what version 1 covers, `verdict_rules.yaml` how an outcome is given, `market_rules.yaml` what a whole-market strategy must meet, `replication_bands.yaml` how close to the paper is close enough, and `fallback_rule.yaml` what happens when that check fails. `disclosure.md` lists what was seen before the rules were fixed. `freeze_set.yaml` lists what the freeze holds.
- `protocol/lists/`: the list of the 15 papers and the inputs it was made from. `docs/paper-lists.md` says how.
- `pot/protocol/`, `DEVIATIONS.md`: the freeze of the rules and the record of every change made after it.
- `site/`: the website.
- Not part of version 1: `pot/trial/` and `pot/portfolio/` (running a stock case; version 1 uses some shared parts of `pot/trial/`), `pot/costs/` (trading costs), `pot/fundamentals/` (company accounts) and `pot/vault/` (the locked drive, with the setup steps in `docs/owner-setup.md`).

Code is licensed GPL-2.0-only (see `LICENSE`); text is CC BY 4.0.

## Ground rules

- The verdict rules are fixed and published before the first real run. They are drafts until the freeze. The freeze stores a fingerprint of every rule file of version 1, of the list of market papers and of the code that gives the verdicts in `protocol/FROZEN-v1.0.yaml`. After that, only the numbers named in the calibration clause of `protocol/freeze_set.yaml` may change, once, in version 1.1. Any other change needs an entry in `DEVIATIONS.md`, or `verify-protocol` fails; the public tests run it on every change.
- Every result says whose returns it is built on. No strategy of version 1 is called rebuilt from scratch.
- Testing 15 strategies at once means one may look good by luck, and the verdict rules account for that.
- No return series of a strategy is published, because the sources do not allow their data to be passed on.
- Raw datasets and copies of the papers are not stored here.

## Prior work

The idea is not new. Academics have run large studies of published return predictors, including McLean and Pontiff (2016), Hou, Xue and Zhang (2020), and Chen and Zimmermann's [Open Source Asset Pricing](https://www.openassetpricing.com/).

## Other notes

- Built with AI assistance (Claude).
- This is research, not investment advice. The project places no trades.
