# Phase 0B: statistics and verdicts (build notes)

Second part of Phase 0 of `docs/superpowers/specs/2026-12-30-papers-on-trial-design.md`, section 12. Unlike Phase 0A, this part was written and tested directly rather than from a step-by-step plan, so this file records what was built and why. Everything runs on made-up data.

## What was built

| File | What it does |
|---|---|
| `protocol/verdict_rules.yaml` | Every number the verdict uses, in one file, so the rules can be frozen before any real result exists |
| `pot/stats/params.py` | Loads that file; refuses unknown settings |
| `pot/stats/windows.py` | Labels each month: before the sample, the paper's own years, the gap up to publication, after publication, past the data end |
| `pot/stats/se.py` | Mean, plain and Newey-West standard errors, t-statistics |
| `pot/stats/multiplicity.py` | One-sided p-values; Benjamini-Hochberg, Benjamini-Yekutieli and Holm adjustments |
| `pot/stats/retention.py` | Share of the original return retained, with a Fieller interval |
| `pot/stats/verdict.py` | The decision table: five outcomes from six ordered rows |
| `pot/stats/bootstrap.py` | Romano-Wolf step-down over resampled calendar months (the "robust" badge) |
| `pot/stats/pooled.py` | Average return across all strategies in each window, with bootstrap intervals |
| `pot/trial/judge.py` | Turns a strategy's monthly returns into the verdict's inputs |
| `pot/cli.py` | `python -m pot judge-synth <case> --world lasting\|fading\|none` |

## Choices and their reasons

- **Standard error.** Every test uses the larger of the plain and the Newey-West (6 lags) standard error. Long-short returns are mildly autocorrelated, which makes the plain one too small; Newey-West alone is noisy in short samples. Taking the larger can only make a test stricter.
- **Gates use the plain t-statistic, rounded to two decimals.** The gate asks whether we recover the paper's claim by the paper's own yardstick, and this is how Open Source Asset Pricing measures reproduction.
- **Row order.** "Too early to tell (short record)" comes before the cost row, so a strategy is never called unprofitable after costs when its post-publication record was too short to test. "Still works" comes before the cost row because trading costs have fallen: a strategy can fail to clear 1970s costs and clear today's.
- **"No profit after costs" is its own outcome.** It is reached by failing to find something, which is weaker evidence than a rejected test, so it is not folded into "never worked".
- **Four families for the luck adjustment.** Benjamini-Hochberg at 5% is applied separately to the still-works tests and the decline tests, and separately for strategies judged after costs and those with no cost series. Strategies judged before costs pass more easily and must not share a family with the rest.
- **Retention is never shown without its interval.** A single strategy's retained share is weak evidence; the interval is unbounded when the original result is itself not clearly above zero.
- **The bootstrap check** resamples whole calendar months in blocks (mean 12 months), which keeps the correlation between strategies. It assumes monthly returns are stationary and weakly dependent over time. A draw that leaves any strategy with fewer than 24 months in a window is redrawn.
- **The pooled estimate** is the project's firm statement, because between 15% and 55% of single strategies are expected to end as "too early to tell".

## How it is tested

- Hand-worked numbers for each formula (standard errors, adjusted p-values, the Fieller interval, the step-down).
- One made-up strategy for every row of the decision table, with adjusted p-values computed by hand.
- 100 pure-noise strategies: at least 90 must be "never worked" and none "still works".
- End to end on synthetic stock markets: an effect that lasts is judged "still works", one that stops at the end of the paper's sample "faded", and none "never worked".

## Not built yet

- The fallback to Open Source Asset Pricing's series when our own build fails the first gate (needs real data).
- Returns after costs (the cost model is a later part); until then every synthetic strategy is judged "before costs".
- The measure for market-timing strategies (return beyond market exposure).
- Dropping thin months, the sensitivity runs and the placebo run on real placebo signals.
- Calling the bootstrap check and the pooled estimate from one "judge all papers" command.
