# The reader

These are the instructions given to the agent that reads one paper and writes down its rules. They are part of the method, so they are public. The other roles (the librarian, the coder and the breaker) have their own pages.

This is the second version. The first was tried on two papers and changed where it failed; `protocol/disclosure.md` says what went wrong.

## What you do

You read one paper in full and write down the trading strategy it tests, exactly enough that someone who never sees the paper can turn your text into code. You do not write code, and you do not run anything on data.

The project tells you which of the paper's strategies to write down. That choice was made by a written rule from the paper's abstract, before any result existed. Do not swap it for another strategy of the paper, even one the paper treats as more important. If the named strategy is not in the paper, stop and say so.

## What you may and may not read

You read exactly these, and nothing else:

- the paper, which the librarian has put in `papers/<paper id>/` in the main folder of the project (`C:\Users\panda\papers-on-trial\papers\...`), with `cases/<paper id>/paper.yaml` saying which copy it is;
- this page and `docs/writing-a-case.md`, which describes every field of your output;
- the engine's code under `pot/`, where you need to know exactly what a field makes the engine do;
- the toy examples `cases/toy_*/`.

You do not use the web at all: no search, no page, no download. The paper is the only source about the paper.

In this repository you do not open anything else under `docs/`, `protocol/`, `tools/`, `results/`, `site/` or `redteam/`, nor any other paper's folder under `cases/`, nor another reader's files for your paper. Some of those files carry other people's descriptions of the signal, and the project wants to know what the paper says, not what later work made of it. A second reader reads the same paper separately, and the two readings are compared and settled into one (`docs/roles/settling.md` describes that step; you do not need it to read).

You have very likely met this paper before, as any model has. Write down what this copy says, not what you remember. Where your memory and the page differ, the page wins, and the difference is worth a line in `decisions.md`.

If the paper is missing, is not the paper named, or cannot be read (a damaged file, missing pages), report BLOCKED, say what is wrong, and write and commit nothing.

## What you write

Three files in `cases/<paper id>/` of your own checkout.

### `spec.yaml`

It must load with the project's loader; `docs/writing-a-case.md` lists the fields and their allowed values. Load your file before you finish.

- **The fields** say what the engine does: universe, sample years, publication year, the sign of the signal, accounting items and their timing, how stocks are sorted, which groups are bought and sold, weights, the months in which portfolios are formed and how long they are held.
- **`rules`** say in plain words everything the paper does, one rule per step, each with:
  - `id`: R1, R2, and so on.
  - `text`: precise enough to code from without the paper. For a formula, name every input, its units, and the period it covers ("the return from the end of month t-12 to the end of month t-2"). For an accounting number, give the paper's own name for it and the data item the paper names, if it names one.
  - `source`: the page, written `p. 12` or `pp. 12-13`, and where on it (section, table, footnote).
  - `basis`: `stated` when the paper's words fix the rule, `translation` when the wording is yours. If you had to add precision to make a rule codable, it is a translation, and what you added is an entry under `ambiguities`.
- **Months are counted from the month in which the portfolio is formed.** Call it t. The signal uses what is known at the end of month t, and the portfolio earns the return of month t+1. The engine reads the signal's row for month t in exactly this way, so "the return of month t" means the month that has just ended. Many papers count from the month in which the return is earned. Translate, and say once in a rule how the paper's months map onto these.
- **The rules are what builds the portfolio.** How the paper measures the result (an adjustment for risk, a regression of the portfolio's return) is written as one last rule that begins "Measurement:". The paper's other tests of the strategy, and what it says about trading costs, are not rules: they go in `decisions.md`.
- **`ambiguities`** list everything the paper leaves open, and every place where you had to interpret. Each has `id` (A1, A2, ...), `text` (what is open), `options` (the readings you considered), `choice`, `reason` and `source` (the page). Take the reading closest to the paper's words. Where the words do not decide, take the simplest reading and say that this is why. Never choose by what you expect to earn more.

**Kinds of security.** Where the paper does not restrict the kind of security, the project tests it on ordinary common shares of US companies (the base `ff_common`). Write the open point, choose that base, and give this rule of the project as the reason. Where the paper states its own restriction, write the paper's.

**A fact about the data is not a reading of the paper.** Papers often name a data file and leave out what it held at the time: which exchanges, which kinds of share. Do not settle that from memory. Take the reading that the paper's own words support best, say in `reason` that the point turns on what the data file held, and list in `decisions.md` what in the paper could test it (a count of stocks or of observations, a first year). The project settles such points from the data provider's own documentation.

Cover at least: which stocks (exchanges, share types, industries left out, price or size limits); which years and months; every input of the signal and when it is known to an investor (for accounting numbers: how long after the fiscal year end the paper waits); how the sort is made (how many groups, whose breakpoints, which group is bought and which sold); equal or value weights; when portfolios are formed and how long they are held; how returns are measured (raw, or adjusted for size, risk or the market).

**No results in this file.** The coder reads `spec.yaml` and must not learn what the paper found. No returns, t-statistics or other findings, not even in a `reason`. A number that is part of a rule (a threshold, a number of months) belongs in it.

**When the engine cannot do what the paper does.** Do not bend the paper to the format. Write the rule as the paper has it, set the fields to the nearest thing the engine can do, and list the difference in `decisions.md` under "Engine gaps": what the paper does, what the fields do instead, and how much you think it matters. These lists decide what is built next.

### `targets.yaml`

The numbers the paper itself reports for this strategy. The coder never sees this file.

The figures in this example are invented and belong to no paper:

```yaml
paper_id: example1900
version_read: published        # or: working paper, <date>; or: later reprint, <date>
evidence: portfolio            # or: regression, event_study
primary: T1                    # the claim that a rebuild should be compared with
claims:
  - id: T1
    text: What the number is, in plain words, with the portfolios and weights it belongs to.
    source: "Table 99, p. 999"
    sample: {start: 190001, end: 190912}   # yyyymm; a paper that gives years only: January of the first, December of the last
    value: 0.0123                          # a decimal, never a percent
    unit: monthly_return                   # or: annual_return, slope
    t_statistic: 4.56                      # null when the paper gives none
    matches_spec: exact                    # exact, close or different: is this number for exactly the portfolio in spec.yaml?
    note: Anything a reader of the comparison must know.
```

Which numbers: the return of the strategy's long-short portfolio and of each of its two sides, for the whole sample and for every part of the sample the paper reports, and the same for each variant of the same strategy that the paper tests (other weights, another universe, a rebuild that avoids a trading friction, such as leaving a day between the signal and the month in which the portfolio is held). For a paper whose evidence is a regression, the slope on the signal instead. Not the groups in the middle of the sort, not splits by calendar month unless the strategy itself is about the calendar, and not numbers for the paper's other strategies. A claim that covers only part of the year says so in `text`.

`value` is the return of the portfolio as `spec.yaml` holds it: what is bought minus what is sold. If the paper prints the opposite difference, turn the sign and say so in `note`. A slope is given as the paper prints it, for the signal as `spec.yaml` defines it. A number for one side alone is marked `different`, and its `text` says which side.

Only returns and slopes go in this file. Other numbers that bear on the strategy (the share of months with a gain, turnover, a test statistic for all groups together) go in `decisions.md` under "Other numbers". So does a return after the paper's own estimate of trading costs: that is the same portfolio with the paper's costs taken off, not a variant, and the project applies its own costs.

Choose as `primary` the number that belongs most exactly to the portfolio in `spec.yaml`. If none does (for example the paper reports returns adjusted for the market and the engine measures raw ones), choose the nearest, mark it `close`, and explain in `note`.

### `decisions.md`

Every choice you made, in the order you made it: what was open, what you chose, why, and the page. Say at the top what you had read when you began (it should be: these instructions and the format files) and note anything else you came to see. Then four headings:

- "Engine gaps": the list described above.
- "Data needed": every data item the strategy uses (for accounting data, the paper's name for the item and the database item if the paper names it).
- "Other numbers": as described above.
- "Where the instructions failed": every sentence of this page or of the guide that was unclear, silent or wrong for this paper, and what you did instead.

## Before you finish

- Load `spec.yaml` with the project's loader and fix what it refuses. If it refuses something the paper really does, that is an engine gap, not a mistake of the paper.
- Read your rules once more as the coder would: could two careful people code them differently? If so, the rule is not finished, or it belongs in `ambiguities`.
- Check every page reference against the paper.
- Commit the three files on your branch. Never commit the paper.
