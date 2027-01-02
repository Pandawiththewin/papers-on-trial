# How the lists of papers were made

Status: draft, for review. Nothing here is frozen yet. Version 1 of the project covers the market list only (`protocol/scope.yaml`). The stock list, and the files `main_signals.csv`, `abstract_readings.csv`, `signal_notes.csv` and `unusable_data.csv` behind it, are not part of version 1 and not part of the freeze. The rules are in section 4 of the design; this page says how they were carried out and where a person still has to decide.

The lists come from written rules applied to inputs. No return or t-statistic was used to choose a paper or a signal: the script refuses to read those columns, and it also refuses the citation counts in the public signal table of Open Source Asset Pricing (OSAP), because that column contains errors.

## The files in `protocol/lists/`

| File | What it is | Made by |
|---|---|---|
| `stock_papers.yaml` | The 85 stock papers, the reserves in order, and every paper left out with the reason | script |
| `market_papers.yaml` | The whole-market papers, the reserves, and every candidate left out with the reason | script |
| `openalex_pull.csv`, `openalex_pull_info.yaml` | Every matched paper with its citation count, and the date of the pull | script |
| `unmatched.csv` | Papers without a certain match | script |
| `main_signals.csv` | The main signal of every stock paper and the rule that decided it | script |
| `match_decisions.csv` | Matches a person had to settle, with the reason | by hand |
| `abstract_readings.csv` | The order in which an abstract names the paper's signals | by hand |
| `market_candidates.csv` | Facts about the market candidates, from the project's survey and its check | by hand |
| `signal_notes.csv` | Warnings and notes about the data of single signals | by hand |
| `unusable_data.csv` | Signals that need data the project may not use, with the reason | by hand |

| `owner_answers.yaml` | The answers to open points of the lists, each with its reason, who decided and when | by hand |

"By hand" here means read and written down by an AI agent during the draft, not yet checked by the owner.

## Stock papers

1. **Candidates.** The papers behind OSAP's predictors: 141 entries. Two entries cite the same article in two ways, so there are 140 papers.
2. **Matching.** All works of each journal in the needed years were taken from OpenAlex. A paper is matched when exactly one work has the same first author, the same year (within one, because OpenAlex often gives the online year) and the same journal, and the other named authors do not disagree. Where several works fit, or OSAP misspells or reorders the names, the choice is in `match_decisions.csv` and the paper carries a flag. Nothing is guessed silently. A paper with no record in OpenAlex or Crossref cannot be ranked and is left out with that reason. This happened to one otherwise eligible paper, Stattman 1980 (book-to-market); the same signal family is represented in the list by Fama and French 1992.
3. **Main signal.** A signal is usable when it can be rebuilt with the project's data and OSAP grades it good or fair. A paper with one usable signal needs no reading. For the others, the order in which the abstract names the signals was written down, and the script applies the rule: the first named usable signal, alphabetical on a tie. Signals count as tied when the same words of the abstract cover them. If an abstract names none of the paper's signals, all usable ones are tied and the paper is flagged for a human look. A signal that needs data the project may not use does not count as rebuildable; so far this is only the VIX (`unusable_data.csv`), which moves Ang et al. 2006 from aggregate to idiosyncratic volatility. Where neither OpenAlex nor Crossref returns an abstract, the public abstract pages of RePEc, the publisher, SSRN and NBER may be read. If none works, a page that reproduces the abstract may be read, or the excerpts that a web search shows of library records of the article. A reading made only from such excerpts is recorded as not clear, so the paper stays flagged for a human look until someone has read the abstract page itself; the publisher's pages ask visitors to prove they are not a robot, which the project's tools do not work around. A paper for which nothing can be read is marked `pending` and no signal is chosen. `abstract_readings.csv` records the source and the date.
4. **Year.** Published in 2015 or earlier. Where OSAP and OpenAlex disagree, the later year has to pass, because the rule exists to guarantee 120 months after publication.
5. **Ranking.** By OpenAlex citations. On equal counts the earlier paper comes first, then the alphabet. Pending papers are ranked as if they were eligible.

`needs_full_daily_stock_file` says whether the main signal needs the full daily stock file, a download that the design decides on after the pilot. For a pending paper it gives an answer only when all its usable signals agree. Market papers never need that file.

## Market papers

Candidates are the papers in the project's survey of whole-market strategies. A paper is left out when:

- it proposes no strategy (an audit, a test method, or regressions only);
- it was published after 2015;
- its data cannot be had free from the original issuer under terms that allow the use;
- no readable full text was found, neither in the survey nor among the free copies OpenAlex lists;
- its rule alone shows fewer than 20 position changes after publication. For all others this screen needs data, so it is marked "to be checked on data".

"Listed, not opened" means a copy is listed somewhere but nobody has opened it yet.

The rest are ranked by OpenAlex citations, with at most three papers per family. A paper that is also in the stock list or its reserves counts there.

### Amendment: a cap of four

Decided by the lead for the owner, 2027-01-01: accepted. The list was drawn before any result, and redrawing it now would be one more choice made with knowledge of the literature.

The design's cap of three per family leaves only 13 papers, and the owner decided on 15. The added rule: when the cap leaves fewer than 15, it rises by one for all families and the ranking is applied again, until 15 are listed or the candidates run out. Here one step, to four, is enough.

| | Cap of three, as in the design | With the amendment (cap of four) |
|---|---|---|
| Listed | 13 | 15 |
| Calendar | Kamstra, Kramer and Levi 2003; Ariel 1987; Bouman and Jacobsen 2002 | the same, plus Yuan, Zheng and Zhu 2006 |
| Predictor timing | Campbell and Thompson 2008; Rapach, Strauss and Zhou 2010; Hong, Torous and Valkanov 2007 | the same, plus Driesprong, Jacobsen and Maat 2008 |
| Announcement | Lucca and Moench 2015; Savor and Wilson 2013 | the same |
| Trend | Neely et al. 2014; Faber 2007 | the same |
| Risk-managed | Barroso and Santa-Clara 2015; Asness, Frazzini and Pedersen 2012 | the same |
| Portfolio momentum | Balvers and Wu 2006 | the same |
| Reserves, in order | Driesprong et al. 2008; Kelly and Pruitt 2013; Yuan et al. 2006; McConnell and Xu 2008; Cooper et al. 2006 | Kelly and Pruitt 2013; McConnell and Xu 2008; Cooper et al. 2006 |

`market_papers.yaml` also holds both versions.

## Answering an open point

The script marks what a person must settle: a main signal that needs a human look, a rule that must still be named, the cap of four. An answer goes into `owner_answers.yaml` with the paper's id, the exact words of the point, the answer, its reason, who decided and the date. After the next `build` the point is no longer flagged, and the list shows the answer under `answered`. An answer that fits no open point stops the script, so a slip in the wording cannot pass unnoticed. An answer confirms or settles a point; to choose another main signal, change the reading in `abstract_readings.csv`.

`owner_answers.yaml` also holds the status of the market list. For the freeze it is set to `final`, and `build` is run once more.

## Replacing a paper

The rule is `protocol/no_replacement_rule.yaml`.

- **Before the freeze** a reserve may take the place of a listed market paper, only because the listed one proves ineligible before any of its data is run. Examples: a series it needs cannot be had as free public data, or no full text can be obtained. The reason goes into `market_candidates.csv` (`data_ok` or `full_text`, with its note), and `build` draws the list again by the same rules. The paper then stands under `left_out` with its reason. If the cap has to rise again to fill 15 places, the answer on the cap no longer fits and the script stops: that is a new decision.
- **After the freeze** nothing is replaced, whatever the reason.
- **A paper whose rebuild fails** is not replaced. It stays in the count of 15 as "not tested", with its reason.
- **How a strategy did** is never a reason, before or after the freeze.

## Running it again

Both input files stay outside the repository.

```
python tools/paper_lists/make_lists.py build     --signal-doc SignalDoc.csv --predictor-needs predictor_data_needs.csv
python tools/paper_lists/make_lists.py refresh   --signal-doc SignalDoc.csv --predictor-needs predictor_data_needs.csv --raw FOLDER
python tools/paper_lists/make_lists.py abstracts --signal-doc SignalDoc.csv --predictor-needs predictor_data_needs.csv --raw FOLDER
```

`build` needs no network and gives the same files every time. `refresh` asks OpenAlex again, so the counts and possibly the ranks change. `abstracts` saves the texts that have to be read. `FOLDER` holds the raw answers and must be outside the repository; abstracts are never stored here. An interrupted refresh continues from the answers already saved that day.

## Limits

- OpenAlex sometimes holds one article as two records and splits its citations. One such case was noticed and is in `match_decisions.csv`; others may exist.
- Citation counts favour old papers, and they change every day. The date of the pull is part of the list.
- Grades and data needs come from OSAP and from the project's own survey, and were not checked again here.
