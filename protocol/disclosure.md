# Disclosure: results seen before the rules were frozen

Status: draft. This page lists published results that were seen while the rules and lists were being written. It names what was seen, never the numbers.

## Seen while the paper lists were drafted (2026-12-31)

- **What.** An AI agent printed the first rows of two input tables to learn their layout: OSAP's signal table and the project's table of data needs per paper. The rows included the columns `Return`, `T-Stat`, `Evidence Summary`, `Predictability in OP` and OSAP's citation counts, for about ten signals of eight papers.
- **When.** At the start of the work, before any list or main-signal decision existed.
- **Possible effect.** Seven of the eight papers have a single signal or no usable one, so there was nothing to choose. One, Abarbanell and Bushee 1998, has three usable signals. Its main signal is the one its abstract names first.
- **How the choices were made.** Every choice between several signals was made from the paper's abstract by the written rule. No return, t-statistic or OSAP citation count was used. The script that builds the lists refuses to read those columns.
- **Also seen.** Some abstracts state results in their text. The project's survey of market papers quotes returns and Sharpe ratios from some papers, and reports from later studies. None of this was used to screen or rank a paper.

## Seen while the reading step was tried (2027-01-01)

- **What.** The first version of the reader's instructions showed an example of a file of a paper's own numbers. The AI that wrote the instructions filled the example from memory, and the figures turned out to be real ones of the first paper read with those instructions (Jegadeesh 1990): the return and t-statistic of its main portfolio, its sample months and a page number. Both readers of that paper saw the example before they opened the paper. One of them reported it.
- **Possible effect.** That the two readers agree on this paper's main number and sample is not independent evidence. Their rules were written with no example to lean on.
- **Also.** The first readers had to find their paper on the web. Search results showed one of them a one-line description, from later work, of the signal of the paper it was looking for (Sloan 1996). That reader found no copy it was allowed to use and wrote nothing. Another reader opened the first part of `docs/data-notes.md`, which says how another project weights its portfolios and gives that project's name for this paper's signal, with no recipe and no result.
- **What was changed.** The example now carries invented figures. Readers no longer use the web: a separate agent, the librarian, fetches the papers and never says what they contain. The reader's page now lists what may be read, and the rest of the repository is off limits.

## Seen during the design research

Still to be filled in from the research notes.
