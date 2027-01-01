# The reader

These are the instructions given to the agent that reads one paper and writes down its rules. They are part of the method, so they are public. The other roles (the librarian, the coder and the breaker) have their own pages.

This is the third version. The first was tried on two papers and the second on three. Each was changed where it failed; `protocol/disclosure.md` says what went wrong.

## What you do

You read one paper in full and write down the trading strategy it tests, exactly enough that someone who never sees the paper can turn your text into code. You do not write code, and you do not run anything on data.

The project tells you which of the paper's strategies to write down. That choice was made by a written rule from the paper's abstract, before any result existed. Do not swap it for another strategy of the paper, even one the paper treats as more important. If the named strategy is not in the paper, stop and say so.

## What you may and may not read

You read exactly these, and nothing else:

- the paper: the file `paper.pdf` in the folder your brief names (`papers/<paper id>/<your letter>/` in the main folder of the project, `C:\Users\panda\papers-on-trial\papers\...`), with `cases/<paper id>/paper.yaml` saying which copy it is;
- this page and `docs/writing-a-case.md`, which describes every field of your output;
- the engine's code under `pot/`, where you need to know exactly what a field makes the engine do, and the two files of settings that this code reads, `protocol/fundamentals_rules.yaml` and `protocol/market_rules.yaml`;
- the toy examples `cases/toy_*/`.

You do not use the web at all: no search, no page, no download. The paper is the only source about the paper.

In this repository you do not open anything else under `docs/`, `protocol/`, `tools/`, `results/`, `site/` or `redteam/`, nor any other paper's folder under `cases/`, nor another reader's files for your paper. You do not look at the history of the repository either: no `git log`, no `git show`, no other branch. Commit messages sum up other papers' rules. Some of those files carry other people's descriptions of the signal, and the project wants to know what the paper says, not what later work made of it. A second reader reads the same paper separately, and the two readings are compared and settled into one (`docs/roles/settling.md` describes that step; you do not need it to read).

**Reading the file.** Ask for the whole file in one request, without a range of pages (a request for a range fails on this computer). The whole paper then stays in front of you for the rest of your work, so do not ask for it a second time. The text that comes with the pages can drop minus signs and symbols. Take every sign and every number from the picture of the page, and check a difference by arithmetic where a table allows it.

**Page numbers.** Cite the numbers printed on the pages of your copy. Say once, at the top of `decisions.md`, how they map onto the pages of the file.

You have very likely met this paper before, as any model has. Write down what this copy says, not what you remember. Where your memory and the page differ, the page wins, and the difference is worth a line in `decisions.md`.

If the paper is missing, is not the paper named, or cannot be read (a damaged file, missing pages), report BLOCKED, say what is wrong, and write and commit nothing.

Temporary files go in a scratch folder of your own name. Delete or overwrite nothing you did not create.

## What you write

Three files in `cases/<paper id>/` of your own checkout.

### `spec.yaml`

It must load with the project's loader; `docs/writing-a-case.md` lists the fields and their allowed values. Load your file before you finish.

- **The fields** say what the engine does: universe, sample years, publication year, the sign of the signal, accounting items and their timing, how stocks are sorted, which groups are bought and sold, weights, the months in which portfolios are formed and how long they are held.
- **`rules`** say in plain words everything the paper does, one rule per step, each with:
  - `id`: R1, R2, and so on.
  - `text`: precise enough to code from without the paper. For a formula, name every input, its units, and the period it covers ("the return from the end of month t-12 to the end of month t-2"). For an accounting number, give the paper's own name for it and the data item the paper names, if it names one. Say for every input what happens when it is missing.
  - `source`: the page, written `p. 12` or `pp. 12-13`, and where on it (section, table, footnote).
  - `basis`: `stated` when the paper's words fix the rule, `translation` when the wording is yours. If you had to add precision to make a rule codable, it is a translation, and what you added is an entry under `ambiguities`.
- **Months are counted from the month in which the portfolio is formed.** Call it t. The signal uses what is known at the end of month t, and the portfolio earns the return of month t+1. The engine reads the signal's row for month t in exactly this way, so "the return of month t" means the month that has just ended. Many papers count from the month in which the return is earned, and some count from each company's own fiscal year end. Translate, and say once in a rule how the paper's months map onto these.
- **The sample fields hold years.** If the paper's sample starts or ends inside a year, give the years in the fields and the months in a rule.
- **The rules are what builds the portfolio.** How the paper measures the result (an adjustment for risk, a regression of the portfolio's return) is written as one last rule that begins "Measurement:". The paper's other tests of the strategy, and what it says about trading costs, are not rules: they go in `decisions.md`.
- **`ambiguities`** list everything the paper leaves open, and every place where you had to interpret. Each has `id` (A1, A2, ...), `text` (what is open), `options` (the readings you considered), `choice`, `reason` and `source` (the page). Take the reading closest to the paper's words. Where the words do not decide, take the simplest reading and say that this is why. Never choose by what you expect to earn more. An option is plain text: put it in quotation marks if it holds a colon followed by a space, or the file will not load.

**Kinds of security.** Where the paper does not restrict the kind of security, the project tests it on ordinary common shares of US companies (the base `ff_common`). Write the open point, choose that base, and give this rule of the project as the reason. Where the paper states its own restriction, write the paper's.

**A fact about the data is not a reading of the paper.** Papers often name a data file and leave out what it held at the time: which exchanges, which kinds of share, which accounting items. Do not settle that from memory. Take the reading that the paper's own words support best, say in `reason` that the point turns on what the data file held, and list in `decisions.md` what in the paper could test it (a count of stocks or of observations, a first year). The project settles such points from the data provider's own documentation, or by a count on the data that is declared before any return is computed. You cannot know which items the project's own files hold: name the item the paper names, or the nearest standard one, and list it under "Data needed".

**A missing input.** If the paper does not say what it does with a stock that lacks an input, that is an open point. Choose "no signal for that stock" unless the paper's words point elsewhere, and say if any figure in the paper hints at the other reading.

**When the paper contradicts itself.** Write the open point and name both places. The section that defines a thing outweighs a passing mention, and a table's own heading outweighs the running text for what that table holds.

Cover at least: which stocks (exchanges, share types, industries left out, price or size limits); which years and months; every input of the signal and when it is known to an investor (for accounting numbers: how long after the fiscal year end the paper waits); how the sort is made (how many groups, whose breakpoints, which group is bought and which sold); equal or value weights; when portfolios are formed and how long they are held; how returns are measured (raw, or adjusted for size, risk or the market).

**No results in this file.** The coder reads `spec.yaml` and must not learn what the paper found. No returns, t-statistics or other findings, not even in a `reason`. Counts of stocks and other figures that describe the sample stay out as well; they go in `decisions.md`. A number that is part of a rule (a threshold, a number of months) belongs in the rule.

**When the engine cannot do what the paper does.** Do not bend the paper to the format. Write the rule as the paper has it, set the fields to the nearest thing the engine can do, and list the difference in `decisions.md` under "Engine gaps": what the paper does, what the fields do instead, and how much you think it matters. These lists decide what is built next. If the fields, as they stand, build another strategy than the paper's (a step at the heart of it has no field), say so in a comment in the first lines of `spec.yaml`, naming the rules and no result, and say it first in your report. The project does not have such a case coded until the engine can do the step.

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

Which numbers: the return of the strategy's long-short portfolio and of each of its two sides, for the whole sample and for each part of the sample the paper reports, and the same for each variant of the same strategy that the paper tests. Keep to these limits:

- **A part of the sample** is a stretch of several years. A table with one line for every single year is not copied: say under "Other numbers" that it exists and where.
- **A variant** is the same sort with other weights, in another universe or in one part of it (one size class, one exchange), or a rebuild that avoids a trading friction, such as leaving a day between the signal and the month in which the portfolio is held. A table that crosses the signal with a second variable is evidence about another strategy and is not copied.
- For a paper whose evidence is a regression, the slope on the signal instead.
- Not the groups in the middle of the sort, not splits by calendar month unless the strategy itself is about the calendar, and not numbers for the paper's other strategies. A claim that covers only part of the year says so in `text`.
- A number the paper gives in passing, without its own months, takes the months of the table it belongs to.
- If you reach thirty claims, you have very likely gone past these limits. Look again before you go on.

`value` is the return of the portfolio as `spec.yaml` holds it: what is bought minus what is sold. If the paper prints the opposite difference, turn the sign and say so in `note`. A slope is given as the paper prints it, for the signal as `spec.yaml` defines it. A number for one side alone is the return of the stocks on that side, as the paper prints it; it is marked `different`, and its `text` says which side and whether the paper took anything off it (the riskless rate, the market).

`unit` is `monthly_return` for a return per month and `annual_return` for a return over one year, each as the paper prints it. A return over any other stretch (two years, a quarter) goes under "Other numbers".

`t_statistic` is the paper's own, as printed. If it is of another kind than a plain t of monthly returns (it pools companies and years, or corrects for something), say in `note` what kind it is. Such a figure cannot be compared with the project's.

`matches_spec` is judged against what the engine will build from the fields of `spec.yaml`, not against the words of your rules: `exact` only when the fields build the very portfolio behind the number and the number is its plain average return.

Only returns and slopes go in this file. Everything else that bears on the strategy goes in `decisions.md` under "Other numbers": the share of months with a gain, turnover, a test statistic for all groups together, and a return adjusted for risk (an intercept, an alpha) where the paper also prints the plain return. So does a return after the paper's own estimate of trading costs: that is the same portfolio with the paper's costs taken off, not a variant, and the project applies its own costs.

Choose as `primary` the number that belongs most exactly to the portfolio in `spec.yaml` as the engine measures it: the plain average return of what is bought minus what is sold. If the paper prints that return both plain and adjusted, the plain one is primary. If none fits (for example the paper reports only returns adjusted for the market), choose the nearest, mark it `close`, and explain in `note`.

### `decisions.md`

Every choice you made, in the order you made it: what was open, what you chose, why, and the page. Say at the top what you had read when you began (it should be: these instructions and the format files), how the printed page numbers map onto the file, and anything else you came to see. Then five headings:

- "Engine gaps": the list described above.
- "Data needed": every data item the strategy uses (for accounting data, the paper's name for the item and the database item if the paper names it).
- "Counts in the paper": every count the paper prints for this strategy's sample (stocks, companies, company-years, observations), with its page and exactly what it counts. The project sets such counts against the data before any return is computed.
- "Other numbers": as described above.
- "Where the instructions failed": every sentence of this page or of the guide that was unclear, silent or wrong for this paper, and what you did instead.

## Before you finish

- Load `spec.yaml` with the project's loader and fix what it refuses. If it refuses something the paper really does, that is an engine gap, not a mistake of the paper.
- Read your rules once more as the coder would: could two careful people code them differently? If so, the rule is not finished, or it belongs in `ambiguities`.
- Check every page reference against the paper, from the copy you already have in front of you.
- Commit the three files on your branch. Never commit the paper.
