# Papers on Trial: design

**On 2027-01-01, before any result on real data existed, version 1 was cut to the 15 whole-market papers on free public data: the last table of section 23 says what changed, and the rest of this text stands as it was approved.**

Date: 2026-12-30. Status: approved by the owner on 2026-12-30. Amended on 2026-12-31: the release rules of section 10 and the thin-month rule of section 12 were made stricter after attack tests on made-up data (section 23).

## 1. Goal

Take 100 published trading-strategy papers. For each one, write down its exact rules, turn them into code, try to break the code, and test the strategy on the paper's original years and on the years after publication, with trading costs. Publish a scoreboard website, a findings report and a plain-English guide.

This is a replication project. Large studies of the same question exist (section 18), including AI-assisted ones from 2026. Nothing here is claimed as new. It is research, not investment advice, and the project places no trades.

## 2. Decisions already made

- 100 papers in the final scoreboard. A 10-paper pilot comes first, only to prove the pipeline.
- The 100 are 85 stock-picking papers and 15 whole-market strategies.
- Stock-picking papers are rebuilt from CRSP and Compustat data obtained through a university WRDS subscription. Whole-market strategies are rebuilt from free public series.
- Python for research, Next.js (static export) for the site.
- No paid data, hosting or services. No paid API calls: the AI roles run as Claude Code subagents on a flat-rate plan.
- Verdict rules are fixed and published before results are seen.

## 3. Approach

**Chosen: a shared engine with thin papers.** A paper contributes a rules file and one small function that computes its signal. One shared, heavily tested engine does everything else: the stock universe, timing, portfolio sorting, weights, costs, statistics and the verdict. Most look-ahead bugs live in timing and portfolio code, so that code is written once and no paper can touch it.

Rejected:

- **One complete backtest script per paper.** It is closest to "an agent reads a paper and writes a backtest", but it gives 100 places for the same bug and 100 slightly different conventions.
- **No rebuilding, only scoring returns that others computed.** It is fast, but it is a re-reading of someone else's work. It is kept only as the fallback for a paper whose rebuild fails its checks.

## 4. The 100 papers

Both lists are produced by written rules from inputs only, and frozen in `protocol/` before any result exists.

**Stock list (85, plus ordered reserves).**

1. Candidates: the papers behind the predictors in Open Source Asset Pricing (OSAP), October 2026 release.
2. One main signal per paper, chosen first: the signal the paper's abstract names first, alphabetical by OSAP acronym on a tie. It must be rebuildable from the data in section 9 and graded good or fair by OSAP. If it is not, take the next signal named in the abstract that is; if none, the paper leaves the pool. Choosing the signal with the strongest reported t-statistic is forbidden, because it would inflate measured decay.
3. Published in 2015 or earlier, so that at least 120 post-publication months exist through December 2025.
4. Ranked by citation count from OpenAlex, pulled by script on a recorded date (Crossref where OpenAlex lacks the work). The top 85 are the list; the rest are reserves in order. OSAP's own citation column is not used for ranking because it contains errors.

About 112 of OSAP's 141 papers are rebuildable with the available data, and about 108 remain after the main-signal rule, so the pool is large enough.

**Market list (15, plus reserves).** Candidates are the whole-market, calendar, timing and portfolio-level papers surveyed for this project that run on free public series. Screens applied before ranking: at least 120 post-publication months, at least 20 position changes after publication, data downloadable from its original issuer under terms that allow it, and a readable full text. Ranked by OpenAlex citations, with at most three papers per strategy family (calendar, announcement, trend, risk-managed, predictor timing, portfolio momentum).

A paper that appears in both lists counts once, in the stock list.

**No replacement after the freeze.** A reserve is used only when a listed paper turns out to be ineligible before any of its data is run (for example, no full text can be obtained). A paper whose rebuild fails stays on the scoreboard at a lower evidence level or as "not tested", with a reason.

**Pilot.** Ten papers drawn from the frozen lists to cover the code paths: eight stock papers and two market papers. Expected stock picks, subject to the list rules: Jegadeesh and Titman 1993 (momentum), Jegadeesh 1990 (reversal), Banz 1981 (size), Fama and French 1992 (value), Cooper, Gulen and Schill 2008 (asset growth), Novy-Marx 2013 (profitability), Sloan 1996 (accruals), Piotroski 2000 (F-score). Expected market picks: McConnell and Xu 2008 (turn of the month) and one more from the frozen market list. Pilot papers count toward the 100.

## 5. Evidence levels

Every card on the site shows how much of the result this project built itself.

| Level | Meaning |
|---|---|
| Rebuilt from stock-level data | Our code computed the signal and the portfolios from CRSP and Compustat |
| Rebuilt from public series | Our code applied the paper's rules to free public series. The card says so when a series is itself someone's computed portfolio (for example a Ken French file) |
| Their signal, our portfolios | OSAP's public stock-level signal, run through our engine on CRSP returns, so costs are ours |
| Evaluated only | OSAP's published portfolio returns, before costs |

A strategy is never described as rebuilt if it uses returns someone else computed.

## 6. Architecture

Three zones on the owner's PC:

- **Agent zone.** The git repository, made-up (synthetic) data, and public portfolio-level data. Claude Code works here.
- **Vault.** An encrypted drive holding every licensed file and everything derived from it at stock level. Claude Code can never read it (section 10).
- **Outbox.** A folder where the vault's release program writes signed, aggregate-only reports. A fetch tool verifies each report and copies it into `results/released/`.

Repository layout:

```
protocol/           frozen rules, paper lists, cost model, gates, disclosure, hash manifest
pot/                the shared engine (Python package)
  api.py            the only module per-paper code may import
  data/             loaders, data contracts, universe, timing alignment, CRSP-Compustat link
  portfolio/        sorts, weights, returns, turnover
  costs/            spread estimates and cost application
  stats/            windows, tests, multiple-testing adjustment, bootstrap, verdict
  synth/            synthetic worlds and canary data
  battery/          look-ahead tests, lint, planted-bug suite
  vault/            launcher, release program, error sanitiser, scanner
  cli.py            the `pot` command
cases/<paper-id>/   spec.yaml, targets.yaml, signal.py, tests/, review.md, decisions.md, freeze.json
runs/<run-id>/      request.json (what to run in the vault, at which commit)
results/released/   one signed result.json per paper, aggregates only
site/               Next.js static site, built only from results/released
docs/               guide, findings report, data notes, download checklist, specs, plans
tests/              engine tests and synthetic fixtures
tools/              vault opener script, fetch scripts for public data
```

Paper PDFs go in the ignored `/papers/` folder and are never committed.

There is no status column anyone edits. `pot status` derives each paper's state from which files exist and whether their recorded hashes still match, so an interrupted batch resumes from disk.

## 7. One paper's trial

**Files per paper.**

- `spec.yaml`: the rules. Universe, signal definition, timing, sort, weighting, holding period, sample years, publication year, the paper's predicted sign. Every rule carries a page reference and is marked "stated by the authors" or "our translation". It ends with a list of ambiguities and the choice made for each.
- `targets.yaml`: the numbers the paper reports (mean return, t-statistic, table reference). Kept apart so the coder never sees them.
- `signal.py`: one pure function, `compute_signal(data)` for stock papers or `compute_weights(data)` for market strategies. It may import only `pot.api`, numpy and pandas; a market case's code may import only `pot.market.api`, numpy and pandas. Any constant estimated from data is declared in the spec, estimated on the paper's own sample and then frozen.
- `review.md`: the breaker's findings and how each was resolved, including failures.
- `decisions.md`: every interpretation choice and deviation, with what had been seen when it was made.

**Roles.**

| Role | Model | Reads | Never reads | Writes |
|---|---|---|---|---|
| Reader | Fable | The paper's full text | OSAP code and documentation, other replications, any result | spec.yaml, targets.yaml |
| Coder | Opus | spec.yaml, engine documentation, synthetic data | The paper, targets.yaml, OSAP code and documentation, any result | signal.py and its tests |
| Breaker | Fable | spec.yaml, the paper, then the code | targets.yaml, OSAP code, any result | Black-box tests written before seeing the code, then review.md |

Reference material (the OSAP code clone, OSAP's signal documentation) is kept outside the repository so role agents cannot reach it. A script, not an agent, compares each spec with OSAP's documented settings; the owner settles every difference in the pilot.

All three roles are one model family and will share blind spots, and the models have very likely seen these papers in training. So acceptance rests on computed checks and outside anchors, not on the agents' opinions, and the site says this.

**Steps.** Each gate is computed by code.

1. **Spec.** Schema-valid, every rule referenced, ambiguities listed, differences from OSAP's settings settled.
2. **Build.** The coder's function passes its tests on synthetic data.
3. **Attack.** The breaker's black-box tests and the look-ahead battery (section 8) pass. Findings are resolved in review.md.
4. **Freeze.** The spec and code hashes are recorded.
5. **Check on the paper's own years.** Run in the vault on data cut off at the paper's sample end, at most three times. Two anchors, with starting bands that may only be recalibrated under section 13:
   - Against OSAP's public series, with our signal and OSAP's portfolio settings: pass at correlation 0.95 or more and a mean ratio of 0.80 to 1.25; marginal at 0.85 and 0.67 to 1.50.
   - Against the paper's own number: pass when our mean and t-statistic are within 0.67 to 1.50 of the paper's; marginal at 0.50 to 2.00. Where the paper's evidence is a regression or event study, the check is the same sign with a t-statistic of at least 1.96.

   The OSAP anchor decides whether our build is accepted, because it tests our implementation. A build that matches OSAP but not the paper is accepted, and the mismatch with the paper is reported as a finding. A strategy with no OSAP series is accepted on the paper anchor plus agreement between two independent implementations.
6. **Sealed run.** One run on all years, after the code is frozen. Costs and the verdict are computed by the engine.
7. **Publish.** The signed result enters the repository and the site renders the card.

**When a check fails.** Diagnose from aggregates only. Code may change only together with a new failing synthetic test. The spec may change only with a page-referenced correction. After three runs the paper falls back to "their signal, our portfolios", then to "evaluated only", or is marked "not tested" with a reason code. Each card carries a replication status: matched, approximately matched, or judged on the fallback.

**Depth of checking.** The pilot is heavy: two independent readings of each paper with agreement measured, a second independent implementation for the two market papers (which have no outside benchmark series), at least ten planted bugs across three papers, and the owner reads all ten specs against the papers. At scale it is lighter: one reading, the script comparison, the breaker, and a random 20% audit fixed in advance, with pilot-level checks again for the first paper of each new kind.

## 8. Look-ahead defences

Prevention first: per-paper code receives data only through the engine, and the engine owns every date calculation.

Run on every strategy:

1. Truncation test. Cut the data at every month of a test panel; nothing decided on or before that month may change.
2. Poison test. Corrupt all data after a date, one input table at a time; earlier signals and weights must not move.
3. Availability check. Every accounting value enters only on or after its availability date.
4. Null world. On synthetic data with no real effect, the strategy must not look profitable (pooled over 30 seeds). For market cases the test also runs on a market that earns a premium, so a rule that is simply long most of the time cannot pass when it is judged on raw excess return.
5. Static lint for known bad patterns, such as negative shifts, full-sample ranks and back-filling.
6. Planted-bug suite. Ten canonical look-ahead bugs are inserted one at a time and every one must be caught.
7. Real-data tripwire. The truncation test runs inside the vault and releases only pass or fail and a count.

Limits no test removes, disclosed on the site: Compustat values are today's restated values, not what was known at the time; CRSP has back-filled some industry codes; the CRSP-Compustat link is built with hindsight.

## 9. Data

| Data | Source | Where it lives | Notes |
|---|---|---|---|
| CRSP monthly stock file, security history, delistings | WRDS, downloaded by hand | Vault | New CRSP format (CIZ), through December 2025 |
| CRSP daily bid and ask, May 2001 on | WRDS, by hand, about five queries | Vault | Needed for trading costs; before the pilot is unsealed |
| Full reduced CRSP daily file | WRDS, by hand | Vault | Decided after the pilot. About a dozen listed papers need it; without it they drop to "their signal, our portfolios" |
| Compustat annual, later quarterly | WRDS, by hand | Vault | |
| OSAP portfolio returns | Public, CC BY 4.0 | Agent zone | Benchmark and fallback |
| OSAP stock-level signals | Public, CC BY 4.0 | Vault only | No AI reads stock-level rows from any source |
| Ken French files, Shiller, Goyal, Fed dates | Public | Downloaded at run time, never committed | French forbids redistribution. Results built on his series are published as statistics and bitmap charts only, with no downloadable series |

FRED is avoided because its terms bar storing its content.

Conditions attached to WRDS data: the owner runs every query by hand, because WRDS forbids automating its website; no AI tool reads the data; the data is never committed or published; use is academic and non-commercial; and anything prepared with it carries this line: "Wharton Research Data Services (WRDS) was used in preparing Papers on Trial. This service and the data available thereon constitute valuable intellectual property and trade secrets of WRDS and/or its third-party suppliers."

Engine conventions, written once and tested:

- Named universe functions (ordinary common shares on NYSE, AMEX and NASDAQ), applied to the formation month, never to the holding month's own row, so delisting months are kept.
- Returns are CRSP's monthly return. Baseline: no imputed delisting returns. One sensitivity run compounds a standard delisting loss where CRSP's flags say the delisting return is excluded.
- Market value is lagged by calendar month, never by row position.
- Compustat: standard filters; two alignment functions (the Fama-French June rule and a fixed six-month lag); quarterly data by announcement date.
- CRSP-Compustat link by CUSIP, because the commercial link table is not in the subscription: match Compustat's CUSIP to any historical CRSP CUSIP of a security and use the link only inside that security's dates. This is the largest data risk; about 52 of the top 85 stock papers depend on it. It is validated in the vault against OSAP's public asset-growth signal, with starting floors of 90% coverage after 1975 and 97% agreement. If it fails, accounting papers are shown as "their signal, our portfolios". The link is never tuned on strategy results.

The exact download checklist (tables, columns, date ranges) is written after the owner has looked at the WRDS query forms, since no AI may open them. After each download a profiling script in the vault records row count, hash, date range and duplicate keys.

## 10. The wall around licensed data

**Finding.** Claude Code's own settings are guard rails, not a boundary: its documentation says a script that opens a file itself gets past a read rule, and its sandbox does not run on native Windows. On the owner's PC, Windows' elevation prompt is switched off, so programs Claude starts have administrator rights and folder permissions do not bind them.

**Boundary.** The vault is a BitLocker-encrypted virtual drive with no automatic unlock. It is unlocked only while no Claude process is running.

**A real-data run.** The owner quits Claude, starts one script and types the drive password. The launcher then:

1. refuses to start, and stops, if any Claude process exists;
2. exports the requested git commit into the vault and runs it there, never the working tree;
3. checks the hashes of the release program, bootstrap and schemas against a lock file the owner maintains;
4. runs the pipeline with no console, output to log files inside the vault, and no network;
5. lets the release program, not strategy code, compute every number that leaves;
6. signs the report, writes it to the outbox, scans the outbox and repository for identifier patterns, and locks the drive, also on error.

**What may leave.** A closed-schema JSON report:

- only the long-minus-short return. The two sides' own returns never leave, because together they can be solved for a single stock;
- at least 20 stocks per portfolio side per month, an effective number of stocks of at least 10 (one divided by the sum of squared weights), and no stock above 40%. The last two also hold for the long-minus-short portfolio as a whole;
- released months form one unbroken run that ends with the data. Failing months at the start are left out; a failing month later refuses the whole release (section 12, "Thin months");
- returns rounded to four decimals before any statistic is computed, and statistics computed from released months only. Stock counts leave as one of six bands. In check mode month counts are rounded to whole years. The reasons for failed months stay in the vault;
- no identifiers, no minimum or maximum values, no free text, and no time of day: run ids and file times carry the date only, and a run ends on a whole minute;
- a check that a new release cannot be differenced against earlier ones, of the same paper or of any other, to recover a single stock;
- a check that the paper's code treats every stock on its own (below);
- errors reported without values. Before the paper's code has run: an allow-listed exception class, the repository file and function, banded counts. Once it has run: one fixed word and the stage;
- every run counts, whatever its outcome: at most 12 runs per paper, of which at most six check releases and one sealed release.

Two modes: "check" releases statistics for the paper's own years only; "sealed" releases the monthly portfolio series once per paper.

**Each stock on its own.** A signal value may depend only on that stock's own past, never on another stock's data, on the stock's number or on its position in the table. The release program tests this on every run. It splits the stocks into two random halves, recomputes the signal on each half alone with the histories exchanged among that half's stock numbers, and refuses the release unless every value is exactly the one its history had in the full run. It does this for three random splits. For honest code this means that operations that mix stocks, including matrix products, are not allowed in signal code, and the shared engine will offer the per-stock versions papers need (rolling regressions, industry steps). Without this rule, code could turn the whole portfolio round, or blank out a month, according to one stock's return, and the released series would spell that return out. A paper whose rule needs other stocks' data (an industry average, a cross-sectional rank) declares that step in its spec, and the shared engine applies it.

**What the wall is for, and what it is not.** It is built to make three things hold. Nothing leaves by accident: no row, log, traceback, file or error text. Ordinary, honest code cannot produce a release that gives away a single stock. And simple ways of leaking on purpose are refused by tests, not by trust. It does not make leaking impossible for code written to leak that also gets past the lint, the tests above, the breaker's review and the owner's reading of the signal file: such code could still pass a few bits per run through whether and how a run ends, or more through carefully built portfolios. Everything in the vault runs as one Windows user, so an in-process guard is a net, not a wall. These limits are stated on the site.

**Debugging.** The release program produces diagnostics from aggregates (row funnels, coverage by year, merge rates, comparisons with public series). If the owner has to look at rows, he does so himself and answers in words or counts. Nothing from the vault is ever pasted into a chat: no rows, logs or tracebacks.

**Second layer.** Claude Code deny rules for the vault's name, a hook that refuses every tool call while the vault drive is unlocked, and a prompt guard. The owner installs these.

**Proof before any licensed download.** A drill on fake "licensed" files seeded with canary values, run through the real launcher. No canary may appear in the outbox, the repository, the console or Claude's transcripts. The drill is repeated after any change to the wall.

**What this does and does not protect against.** It protects against accidents and sloppy code. It does not protect against code written to leak on purpose: pipeline code runs as the same Windows user while the drive is open, and a number can in principle encode information. The site says so. The upgrade path, if wanted later, is a second Windows account that owns the vault with the everyday account made a standard user.

**Open judgement.** WRDS prohibits loading its data into AI tools. This project treats portfolio-level results as research output, not as that data, which is how published research and OSAP itself work. The owner confirms this reading against the WRDS terms and AI policy before the first sealed run, and records the date.

## 11. Trading costs

**Stock strategies.** The cost of a trade is half the stock's bid-ask spread in that month, charged on every change in portfolio weight on both sides. Spread estimates:

- From May 2001: the closing quoted spread from CRSP daily bid and ask.
- Before May 2001: the average of two estimates that need no daily download (OSAP's public high-low estimate, and a volume-over-volatility estimate), with gaps filled from the most similar stock by size and volatility, and a size-by-era table as the last resort.

This is the version that drives labels, fixed at the freeze. If the full daily file is downloaded later, a richer pre-2001 estimate is reported as a sensitivity only.

Each card says in words how its costs were obtained (from closing quotes, estimated from prices and volume, or rule of thumb) and shows the result at half and at double cost, with a flag when the outcome would change. Excluded and stated beside every net number: price impact, short-selling fees, commissions, taxes, financing. No cost-reducing trading rules are applied; the paper is tested as published.

Before any net number is released, the cost model must pass a validation run on aggregates (turnover of momentum and reversal portfolios, spreads by size group) against published figures.

**Market strategies.** No researched cost exists for trading the market in, say, 1950. They are shown before costs, in their own group, with the break-even one-way cost printed.

## 12. Verdicts

**Windows.** By calendar year: the paper's sample years; a gap up to and including the publication year; post-publication from the next year through December 2025.

**Measure.** The monthly return of long minus short, signed so the paper's predicted direction is positive. Market-timing strategies are measured as return beyond what their market exposure explains (alpha). The benchmark against which alpha is measured is declared in the case's spec, as one series or as fixed weights; the slope on it is estimated on the paper's own years and then frozen. Tests use the larger of the plain and the autocorrelation-robust standard error.

**Outcomes.** The first matching row wins.

| # | Outcome | Rule |
|---|---|---|
| 1 | Never worked | Before costs, in the paper's own years, the t-statistic is below 1.96 in our validated build, and OSAP's series for the same signal fails too. For a strategy with no OSAP series, two independent implementations must agree |
| 2 | Too early to tell | Fewer than 120 post-publication months |
| 3 | Still works | The post-publication return net of costs is positive and passes the luck adjustment below. Tagged "weaker" if the decline test also passes |
| 4 | No profit after costs | Net of costs, the t-statistic in the paper's own years is below 1.96 |
| 5 | Faded | The post-publication return is lower than the in-sample return and the difference passes the luck adjustment |
| 6 | Too early to tell | Anything else. The card shows the share of the original return retained, with its interval, and a "leaning" (still works if at least half is retained, otherwise faded) |

If our build fails row 1 but OSAP's series passes, the fault is treated as ours: the paper is judged on OSAP's series at the lower evidence level. Strategies with no net series skip row 4 and carry "(before costs)" on their label.

**Luck across 100 tests.** Benjamini-Hochberg at 5%, separately for the "still works" tests and the decline tests, and separately for net and before-costs strategies. In plain words: of the strategies labelled "still works", about 1 in 20 is expected to be there by luck. Robustness check: a Romano-Wolf bootstrap over calendar months (fixed seed); labels that also pass it get a "robust" badge. Benjamini-Yekutieli and Holm results are reported beside them.

Labels are final only when all 100 papers are in. Pilot labels are provisional.

**Placebo.** The frozen rule is applied to pure noise and to OSAP's 114 placebo signals, and the report states how many earn each label.

**What to expect.** In simulation, between 15% and 55% of strategies end as "too early to tell": ten to twenty years of data cannot separate a modest real effect from zero. The firm statement is therefore the pooled one: the average return in sample, in the gap and after publication, across all listed strategies, before and after costs, with intervals. The report says that returns fell, not why.

**Thin months.** Months at the start of a paper's record that fail the release rules of section 10 are left out of the series and the statistics. A failing month after the first released one refuses the whole release, because the pattern of missing months can itself carry single stocks' returns. A paper whose release is refused, or that loses more than 20% of its sample months, is judged on OSAP's series at the lower evidence level, and the card says so. This rule can cost honest papers their top evidence level. It is reviewed once before the freeze, using only the pilot's count of refusals and never a return.

**Sensitivities** (reported, never label-changing): half and double costs; gap plus post-publication as the test window; value-weighted portfolios; a 10% error rate; a 60-month minimum record; stricter and looser reproduction thresholds; the delisting-return adjustment.

## 13. Freezing the rules

1. Build everything on synthetic data.
2. Publish tag `protocol-v1.0` as a GitHub release, with a web-archive snapshot, before the first real-data run that computes any portfolio return. It holds the verdict rules and statistics code, the window definitions, both paper lists with main signals and reserves, the cost model, the gates with starting bands, the fallback rule, and a disclosure of what has already been seen. A calibration clause names the only numbers that may change afterwards: the replication bands, the link floors and the cost-validation tolerances.
3. Run the engine and link validation and the pilot's own-years checks, on data cut at each paper's sample end.
4. Publish `protocol-v1.1` (calibration only) before any post-publication number is computed here or read from OSAP's files.
5. Each paper gets a freeze record before its sealed run. The runner refuses if engine or spec files changed since.
6. Every later change goes in an append-only `DEVIATIONS.md`. A rule change after any sealed run becomes a new version shown beside the original headline.

The freeze is not blind and the project says so: these papers' later performance is already published, and the research for this design incidentally saw post-sample figures for about two dozen OSAP signals, listed in `protocol/disclosure.md`. The freeze prevents tuning the rules to this project's own numbers.

## 14. Testing

- Test-first development throughout, on synthetic data with CRSP's and Compustat's real column names.
- Synthetic worlds with a known answer: no effect, a planted effect, a decaying effect, and traps (restatements, delistings, late filings).
- A six-stock example small enough to compute by hand, which the owner works through himself.
- Engine conformance, run once in the vault before any paper: OSAP's signals through our engine against OSAP's published returns; our CRSP-only signals against OSAP's; then end to end.
- A canary suite for the wall (section 10).
- Continuous integration on GitHub runs the tests on synthetic data only and re-verifies every published result's signature and schema. Tests run before every push.

## 15. Site, report and guide

- **Site.** A sortable scoreboard and a card per paper: the rules in plain words, cumulative return across the three windows before and after costs, the outcome and its reason, evidence level, replication status, how costs were obtained, thin-month count, and links to the spec, code and review. Default order: by outcome, then by post-publication Sharpe ratio, described as descriptive, not tested. Pages for method and limits. It carries the WRDS credit line, "built with AI assistance", "research, not investment advice", and a note that the AI models have probably seen these papers. Hosted on GitHub Pages, deployed only when the owner says so.
- **Findings report.** Pooled decay; outcome counts; what costs did; results by category; the placebo comparison; agreement rates with OSAP; what failed and why; limits.
- **Guide.** How the system works, in plain English, for a reader with no finance background.

## 16. Pilot and scaling

**Phase 0, synthetic only.** Engine, statistics, cost code, look-ahead battery, synthetic worlds, vault tooling, the canary drill, the site skeleton on fake results, the frozen lists, and `protocol-v1.0`.

**Phase 1, data.** The owner creates the encrypted drive, passes the drill, accepts the WRDS terms and runs the downloads. Then engine conformance, link validation and cost validation.

**Phase 2, ten papers.** Own-years checks, planted-bug drill, `protocol-v1.1`, sealed runs, provisional verdicts, ten cards on the site, and a written pilot report to the owner.

**Scale to 100 only if:** all ten papers reach a final state; every planted look-ahead bug and at least nine of ten planted bugs overall are caught; no wall incident and no canary found; a clean re-run reproduces results exactly; the link either passed or was formally failed; the owner's time and the plan usage per paper are measured and 90 more are affordable; the owner can explain one paper end to end.

Then waves: CRSP-monthly papers, annual-Compustat papers, daily and quarterly papers, market papers.

**If the project stops early,** the scoreboard shows the papers finished so far, says how many of the 100 are done, and marks every label provisional.

**Planning.** This document covers the whole system. Implementation plans are written one phase at a time, and the first plan covers Phase 0 only. Later plans are written when the phase before them has produced its measurements.

## 17. What the owner does

- Creates the encrypted drive and installs the guard settings, from written steps.
- Reads and accepts the WRDS terms; looks at the query forms; runs about nine downloads by hand.
- Fetches papers that are behind a paywall through his library. Free legal copies of the others are downloaded by the AI into the ignored `/papers/` folder.
- Starts every real-data run. A few dozen over the project.
- Reads the ten pilot specs against the papers, works the six-stock example by hand, and audits the random 20% at scale.
- Approves the frozen protocol, the pilot report and any site deployment.

## 18. Prior work and positioning

McLean and Pontiff (2016) measured post-publication decay for 97 predictors. Hou, Xue and Zhang (2020), Chen and Zimmermann's Open Source Asset Pricing, and Jensen, Kelly and Pedersen (2023) replicated hundreds of anomalies. Chen and Velikov (2023) and Novy-Marx and Velikov (2016) studied costs. In 2026, Muravyev used an AI pipeline to rebuild the main result of 1,328 finance papers; Rodeski and Vojtko had a Claude agent rebuild nine equity anomalies; QuantCrew split reader, coder and tester roles.

What this project adds is a combination of design choices, not a first: an evidence level beside every verdict, a published trail of spec, code and attack findings including failures, a rule that the AI never sees licensed data, and plain-English writing. Agreement with OSAP is reported as an agreement rate, never as an error rate.

## 19. Limits stated on the site

One data vintage; restated accounting data; a hindsight link without the commercial link table; the new CRSP format, which differs slightly from the tapes the papers used; rough cost estimates before 2001 and none for market strategies; no price impact or shorting costs; low statistical power after publication; three AI roles from one model family; a freeze that is not blind.

## 20. Out of scope for version 1

Multi-factor alphas, cost-reducing trading rules, intraday data, non-US stocks, Bayesian shrinkage of results, real-data runs started by the AI, notebooks, a database or workflow engine, and analyst, holdings or options data.

## 21. Licence

Code under GPL-2.0, the same as OSAP, whose public code informed the engine's conventions. Text under CC BY 4.0. Result files carry the WRDS credit line and no open-data licence.

## 22. Usage

The design research used about a third of one week's Fable allowance. Fable is reserved for reading papers, attacking code and design; Opus does routine coding, charts and the site. The pilot measures usage per paper, and the 90 remaining papers are scheduled in weekly waves inside the plan's limits.

## 23. Amendments

**2026-12-31, before any licensed data existed.** After the wall was built, it was attacked on made-up data with marked values, and several ways through were found and closed. The rules became stricter than the approved text in these points; nothing was loosened.

| Approved text | Now | Why |
|---|---|---|
| A thin month is left out and counted on the card | Thin months are dropped only at the start of a record; one later refuses the release | The pattern of missing months gave away several returns in one report |
| Counts rounded | Stock counts in six bands; month counts in whole years in check mode | Exact counts could be steered by the data |
| Errors name an exception class, file and function | After the paper's code has run, one fixed word and the stage | The choice of error class spelled out a return in four runs |
| Three own-years check runs per paper (section 13) | Every run counts: 12 per paper, six check releases, one sealed release | Failed runs were not counted and say something too |
| Differencing checked against earlier releases | Also against the releases of every other paper | Two near-identical papers could be subtracted |
| (not stated) | Only long minus short leaves; never the two sides | Two side returns can be solved for one stock |
| (not stated) | Each stock on its own, tested on every run | Code could encode one stock's return in the whole series |
| (not stated) | The signal is recomputed on data cut at three random months inside the vault | A look-ahead bug must not pass just because the data is real |
| (not stated) | No time of day anywhere; runs end on a whole minute | The length of a run is a number the paper's code controls |
| A closed-schema JSON report | The schema also refuses negative zero | The sign of a zero is one more yes-or-no answer |
| The outbox and the repository are scanned at the end of a run | The repository is also scanned before the first run, and any finding stops the session there, before a run is counted | An old, harmless file could hold back a finished report. What the scan at the end finds is then always new |
| The stocks are split into two random halves | Whether the file can be split at all is checked when it is loaded, and reported as an input problem | An honest paper was told that its own code had failed, and lost a run |
| A check that a new release cannot be differenced against earlier ones | The trading costs of sealed releases are compared as well, block by block and in mixes of several releases | Two papers' returns can be too close to tell apart while their costs differ by one dear, thinly traded stock |
| (not stated) | Costs and each side's trading must come from at least 20 stocks, an effective number of 10 and no more than 40% from one; if a whole window fails, the release is refused as `cost_concentrated` | A total that is mostly one stock's cost gives away its spread, and a turnover that is mostly one stock's trading gives away its weight |

**2026-12-31 and 2027-01-01, before any licensed data existed: changes outside the wall.** Building the engines for costs, accounting data and whole-market strategies, and drawing up the paper lists, settled points that the approved text left open or got wrong. None was decided after seeing a result on real data, because there is none yet.

| Approved text | Now | Why |
|---|---|---|
| Per-paper code may import only `pot.api`, numpy and pandas (section 7) | A market case's code may import only `pot.market.api`, numpy and pandas | Market cases get whole series and calendar helpers, not a table of stocks |
| The null test runs on data with no real effect (section 8) | For market cases it also runs on a market that earns a premium | A rule that is simply long most of the time must not pass when it is judged on raw excess return |
| Alpha is measured against the market (section 12) | The benchmark is declared in the case's spec, as one series or fixed weights; the slope comes from the paper's own years and is then frozen | Some papers trade a factor, or stocks and bonds, and the market alone is the wrong yardstick for them |
| A card says in three phrases where its spreads came from (section 11) | Four phrases: from closing quotes, estimated from prices and volume, borrowed from a similar stock, rule of thumb | A spread borrowed from a similar stock is neither measured nor estimated for that stock, and the card should say so |
| Cost series leave the vault with the returns (sections 10 and 11) | Costs leave only with the one sealed release, as one total per calendar year of each window, with each window's average turnover per side and average spread paid, and the paper's shares of trading by where the spread came from (all over released months only); a year that a few stocks dominate makes its window leave a single total, and a window whose costs or trading a few stocks dominate refuses the release. Outside, a month's return after costs is its return before costs minus the average monthly cost of its block: its year, or its whole window where that left a single total | A month's cost can be dominated by one thinly traded stock; a year's total across many stocks is tested not to be, and fewer numbers leave. The price is that the timing of costs inside a year is not known outside |
| Half and double cost are re-run in the vault (section 12) | They are computed outside from the released totals | Costs scale exactly with the spread, so nothing more needs to leave |
| Per-paper code reads accounting data through the engine (section 7) | It asks for one table per declared item, `data.accounts(item, months_ago=k)`; the spec names the items and one timing rule for annual data (June rule or fixed lag), quarterly data is always timed by its announcement; the code never sees company numbers or period dates, and a value from before a change of company is blank | The timing of accounting data is where look-ahead errors hide, so the engine owns it and the checks can cut, poison and move it |
| Look-ahead cuts are at random months (section 8) | For a case with accounts the made-up-data checks cut in every calendar month, and one of the vault's random cuts is a May | Annual accounts become usable in one month of the year, and a cut that never falls just before it cannot catch an early use |
| The 15 market papers come from at most three per family (section 4) | If fewer than 15 pass, the cap rises by one for every family until 15 are listed (it rose to four). Awaiting the owner's yes | Three per family filled only 12 places |
| A main signal is chosen from the paper's abstract (section 4) | Where no abstract page can be read, a page that reproduces it or library excerpts may be used; a reading from excerpts keeps the paper flagged until a person has read the page | Publisher pages ask for proof of not being a robot, which the project's tools do not work around |
| Portfolios are re-formed every month and held one month (section 7) | A spec may also name the calendar months in which portfolios are formed, a holding period of up to 60 months, fixed thresholds instead of quantiles, and a narrower universe (exchanges, no financial firms, a lowest price). Stocks are picked at the end of each formation month from that month's data alone, and the group is held for the stated number of months. Each month a group is weighted equally, or by market value one month earlier, over its stocks that have a return in the month. When several groups are held at once, the strategy is their plain average, in returns and in weights. A stock that leaves the universe after it was picked stays until its group's time is up, and it keeps a trading cost. A holding period must reach the next formation month: a strategy that is invested only part of the year is not supported yet | The ten pilot papers form portfolios in these ways; the default stays monthly. A record with months missing is refused by the wall, so such a spec is refused when it is written |
| Three roles per paper: reader, coder, breaker (section 7) | A fourth, the librarian, finds a free and legal copy of each paper and records where it came from. Readers do not use the web: they read the paper, the format guide and the engine's code, and nothing else. Where no such copy can be fetched, the owner saves one by hand | The first readers met other people's descriptions of the signal in search results, and most older articles sit behind pages that ask for proof of not being a robot, which the project's tools do not work around |
| Each paper is tested on the stocks its own text names (section 7) | Where a paper does not restrict the kind of security, it is tested on ordinary common shares of US companies. Where a paper names a data file and no exchange, the exchanges are those that file held when the paper was written, taken from the data provider's own documentation and not from memory | The kinds of security on the stock file have changed since most papers were written, and a rule about stocks is tested on stocks. What a file held at the time is a fact about the data, which two readers of the first pilot paper could not settle from the paper |
| Two readers read each pilot paper, and their agreement is measured (section 7) | Both readings are kept in the case's folder. A script compares them field by field and number by number. The project's lead decides each difference and writes down why, one of the readers writes the settled files, and the breaker later checks the settled rules against the paper | The first pair of readings agreed on everything but the exchanges; the step needed a fixed form |
| The coder never sees the paper or its numbers (section 7) | The paper's numbers, the readers' notes and both original readings are merged into the repository only after the paper's code, so the coder's checkout does not contain them | An instruction not to open a file is weaker than the file not being there |

**2027-01-01, before any result on real data existed: the scope of version 1.** The owner cut the project to what can be finished in two weeks. None of these points was decided after seeing a result on real data, because there is none yet. Where a row differs from the text above, the row holds for version 1.

| Approved text | Now | Why |
|---|---|---|
| 100 papers: 85 stock papers and 15 whole-market papers (sections 2 and 4) | Version 1 is the 15 papers of the market list, on free public data only. The stock list, the cost model, the rules for company accounts and the locked drive stay in the repository, built and tested on made-up data, and are not part of version 1. The freeze does not hold them. `protocol/scope.yaml` holds the scope | The stock papers need licensed data that the owner's university licence does not let the owner use before the end of January 2027, and the owner set a deadline of two weeks |
| The luck adjustment and the bootstrap run across 100 tests; labels are final when all 100 papers are in (section 12) | The family for the false-discovery step and for the joint bootstrap is the 15 papers of the frozen market list. A paper recorded as not tested stays in the count of 15 and gets no outcome. Labels are provisional until every one of the 15 has a result or is recorded as not tested | The family is the papers that are judged together |
| Five outcomes (section 12) | A market strategy can get four: still works, faded, never worked, too early to tell. It never gets "no profit after costs" | Market strategies have no cost model. They are shown before costs, with the break-even cost |
| A card says so when a public series is itself someone's computed portfolio (section 5) | Every market result carries an evidence label that says whose return series the strategy is built on, for example Ken French's market factor or his ten momentum portfolios. No page calls such a strategy rebuilt from scratch | The project rebuilds the timing rule. It does not rebuild the returns underneath |
| A pilot of ten papers (sections 4 and 16) | The first three market papers go through every step (reading, code, attack, freeze of the case, check run, sealed run), and the lead reports on them before the other twelve are run. The lead chooses the three and records the choice before their runs | The pilot shrinks with the project |
| Two independent readings of each pilot paper (section 7) | One reader per market paper. The breaker's first stage, the rules against the paper before any code exists, serves as the second reading, and the lead settles the breaker's findings in writing. Reader, coder and breaker stay three different models where usage allows (Opus 5.6, Sonnet 5.6 and Fable 5.2; when the week's Fable is used up, the breaker is Opus 5.6 in a fresh context). Each case records which model did which step | The deadline. This is weaker than two independent readings: the breaker sees the first reading before it forms its own |
| The owner starts every real-data run (sections 17 and 20) | The lead starts the runs. A run still refuses unless the rules and the case are frozen. The owner still decides on putting the site online | The owner was to start the runs because licensed data was involved, and now all data is public. The owner said on 2027-01-01: "you can do everything you need to finish the project and get it up and running" |
| After three failed runs a paper falls back to "their signal, our portfolios", then to "evaluated only", or is marked "not tested" (section 7) | A market paper that still fails after at most three check runs is recorded as not tested, with its reason, and stays in the count. `protocol/fallback_rule.yaml` holds the rule | Open Source Asset Pricing covers stock papers, so there is no series to fall back to |
| A reserve is used only when a listed paper proves ineligible before any of its data is run (section 4) | A reserve may replace a listed market paper only before the freeze, with the reason recorded, for example that a series the paper needs cannot be had as free public data. After the freeze nothing is replaced. `protocol/no_replacement_rule.yaml` holds the rule | The list must be fixed when the rules are |
| At most three papers per family on the market list (section 4) | The cap is four. Decided by the lead for the owner, 2027-01-01 | The list was drawn before any result, and redrawing it now would be one more choice made with knowledge of the literature |
| Version 1.1 may change the calibration numbers only (section 13) | It may also hold another change that a recorded entry in `DEVIATIONS.md` covers. Without such an entry it is refused, as before | A bug fixed between the two versions must not block version 1.1 |
| The calibration numbers are the replication bands, the link floors and the cost-validation tolerances (section 13) | For version 1 they are the replication bands against the paper's own number, and the share of lost months that marks a paper as thin | The other numbers concern stock papers only |
| The thin-month rule is reviewed once before the freeze, using only the pilot's count of refusals (section 12) | "Before the freeze" means before version 1.1. The review looks only at how many months were refused, never at a return | The pilot comes after version 1.0, so its count does not exist earlier |
