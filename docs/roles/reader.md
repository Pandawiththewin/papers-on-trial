# The reader

These are the instructions given to the agent that reads one paper and writes down its rules. They are part of the method, so they are public. The other two roles (the coder and the breaker) have their own pages.

## What you do

You read one paper in full and write down the trading strategy it tests, exactly enough that someone who never sees the paper can turn your text into code. You do not write code, and you do not run anything on data.

The project tells you which of the paper's strategies to write down. That choice was made by a written rule from the paper's abstract, before any result existed. Do not swap it for another strategy of the paper, even one the paper treats as more important. If the named strategy is not in the paper, stop and say so.

## What you may and may not read

- Read: the paper's full text, and the engine's own files in this repository that describe the format of your output (`pot/trial/spec.py`, `pot/market/spec.py`, and the examples `cases/toy_*/spec.yaml`).
- Never read: the code or documentation of Open Source Asset Pricing; any other replication of the paper (code, blog posts, textbook recipes, data libraries); any result of this project; the project's paper lists and their tools (`protocol/lists/`, `tools/paper_lists/`, `docs/paper-lists.md`), because they carry another project's description of the signal; another reader's files for the same paper.
- Do not search for how others build the signal. If a search result shows such material, do not open it.

The reason is simple: the project wants to know what the paper says, not what later work made of it. A second reader reads the same paper separately, and the two readings are compared.

## Getting the paper

Use a free and legal copy only: the publisher's page where the article is free to read, an author's own page, the repository of an author's institution, NBER, SSRN, or a working-paper series the author published in. Save the file under `papers/<paper id>/<your label>/` in the main folder of the project (`C:\Users\panda\papers-on-trial\papers\...`). That folder is ignored by git, and copies of papers are never committed.

If a site asks for a login, a payment or proof that you are not a robot, stop there and try another source. Do not work around it. Put no personal details in any request. If you find no such copy, report BLOCKED and list what you tried.

Say which version you read: the published article, or a working paper with its date. If you read a working paper, say so in `decisions.md`, and give its page numbers.

## What you write

Three files in `cases/<paper id>/` of your own checkout.

### `spec.yaml`

It must load with `pot.trial.spec.load_spec` (stock papers) or the market loader in `pot/market/spec.py` (whole-market papers). Read that code and the toy examples for the fields and their allowed values. Load your file before you finish.

- **The fields** say what the engine does: universe, sample years, publication year, the sign of the signal, accounting items and their timing, how stocks are sorted, which groups are bought and sold, weights, the months in which portfolios are formed and how long they are held.
- **`rules`** say in plain words everything the paper does, one rule per step, each with:
  - `id`: R1, R2, and so on.
  - `text`: precise enough to code from without the paper. For a formula, name every input, its units, and the period it covers ("the return from the end of month t-12 to the end of month t-2"). For an accounting number, give the paper's own name for it and the data item the paper names, if it names one.
  - `source`: the page, and where on it (section, table, footnote).
  - `basis`: `stated` when the paper says it in so many words, `translation` when the wording is yours.
- **`ambiguities`** list everything the paper leaves open, and every place where you had to interpret. Each has `id` (A1, A2, ...), `text` (what is open), `options` (the readings you considered), `choice`, `reason` and `source` (the page). Take the reading closest to the paper's words. Where the words do not decide, take the simplest reading and say that this is why. Never choose by what you expect to earn more.

Cover at least: which stocks (exchanges, share types, industries left out, price or size limits); which years and months; every input of the signal and when it is known to an investor (for accounting numbers: how long after the fiscal year end the paper waits); how the sort is made (how many groups, whose breakpoints, which group is bought and which sold); equal or value weights; when portfolios are formed and how long they are held; how returns are measured (raw, or adjusted for size, risk or the market).

**When the engine cannot do what the paper does.** Do not bend the paper to the format. Write the rule as the paper has it, set the fields to the nearest thing the engine can do, and list the difference in `decisions.md` under "Engine gaps": what the paper does, what the fields do instead, and how much you think it matters. These lists decide what is built next.

### `targets.yaml`

The numbers the paper itself reports for this strategy. The coder never sees this file.

```yaml
paper_id: <paper id>
version_read: published        # or: working paper, <date>
evidence: portfolio            # or: regression, event_study
primary: T1                    # the claim that a rebuild should be compared with
claims:
  - id: T1
    text: What the number is, in plain words, with the portfolios and weights it belongs to.
    source: "Table 3, p. 889"
    sample: {start: 193401, end: 198712}   # yyyymm; a paper that gives years only: January of the first, December of the last
    value: 0.0199                          # a decimal, never a percent
    unit: monthly_return                   # or: annual_return, slope
    t_statistic: 12.5                      # null when the paper gives none
    matches_spec: exact                    # exact, close or no: is this number for exactly the portfolio in spec.yaml?
    note: Anything a reader of the comparison must know.
```

Give every number of the paper that bears on the chosen strategy, not only the best one. Choose as `primary` the number that belongs most exactly to the portfolio in `spec.yaml`. If none does (for example the paper reports size-adjusted returns and the engine measures raw ones), choose the nearest, mark it `close`, and explain in `note`.

### `decisions.md`

Every choice you made, in the order you made it: what was open, what you chose, why, the page, and what you had seen at that moment (it should always be: only the paper). Then the heading "Engine gaps" with the list described above, and the heading "Data needed" with every data item the strategy uses (for accounting data, the paper's name for the item and the database item if the paper names it).

## Before you finish

- Load `spec.yaml` with the project's loader and fix what it refuses. If it refuses something the paper really does, that is an engine gap, not a mistake of the paper.
- Read your rules once more as the coder would: could two careful people code them differently? If so, the rule is not finished, or it belongs in `ambiguities`.
- Check every page reference against the paper.
- Commit the three files on your branch. Never commit the paper.
