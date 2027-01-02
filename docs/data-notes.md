# Data notes

What free data can honestly support, checked on 2026-12-30. Each claim is marked **checked** (read on the source's own page or measured from a downloaded file) or **not checked** (from search results or memory, to be confirmed before relying on it).

## The short answer

Version 1 of the project is 15 strategies for whole markets, on free public data only. For these the free data is enough to rebuild the rule that decides when to hold what. It is not enough to rebuild the returns: those were computed by others, mostly Ken French. So no strategy of version 1 is rebuilt from scratch. The section [The sources of the whole-market papers](#the-sources-of-the-whole-market-papers) lists what is used. The sections on Open Source Asset Pricing, on EDGAR, on free prices of delisted stocks, on university access and on the CRSP file were written for stock-picking papers, which are not part of version 1.

With free data alone, most stock-picking papers **cannot be rebuilt from scratch**. Rebuilding one needs monthly returns for every US stock, including the ones that later went bust or were bought out. That history comes from CRSP, which is licensed, and no free substitute was found.

The survey of 2026-12-30, made when stock-picking papers were still planned, sorted papers into evidence levels. All 15 papers of version 1 are at level B:

| Level | What we do ourselves | Papers it fits | Data |
|---|---|---|---|
| **A. Rebuilt from raw data** | Everything: signal, portfolio, returns | None of version 1: free market series are returns that someone else computed | |
| **B. Rule rebuilt on public returns** | The trading rule, applied to returns someone else computed | Strategies that trade whole markets, countries or ready-made portfolios | Ken French's returns, Goyal's predictor data |
| **C. Evaluated, not rebuilt** | The out-of-sample test, cost adjustment and statistics, on returns others computed | Stock-picking papers: value, momentum, accruals and the like | Open Source Asset Pricing portfolio returns |
| **D. Rebuilt from licensed data** | Everything, for stock-picking papers | Any paper in level C | CRSP and Compustat through a university WRDS subscription |

Level C alone covers more than 100 papers: Open Source Asset Pricing documents 212 predictors from 141 distinct papers. Level D is not free data in the open sense, but it may cost nothing: see [University access](#university-access-to-crsp-and-compustat).

## Open Source Asset Pricing (Chen and Zimmermann)

- **Source:** [openassetpricing.com/data](https://www.openassetpricing.com/data/), files on [Hugging Face](https://huggingface.co/datasets/OpenSourceAP/CrossSection). No account needed. **Checked.**
- **Release:** October 2026 (`Data-Release-2026.10`, code v2.1.0). Every earlier release back to May 2020 is kept as its own branch. **Checked.**
- **Licence:** data CC BY 4.0, which allows reuse and redistribution with credit; the authors ask users to cite Chen and Zimmermann (2022), *Critical Finance Review* 11(2). The code that builds it is GPL-2.0. **Checked.**

What is in it:

- **Portfolio returns for 212 predictors**, monthly and daily, built the way each original paper did, plus alternative builds (deciles, quintiles, value-weighted, liquidity screens, different holding periods). **Checked.**
- **Firm-level signals** for 209 predictors, one value per stock per month, keyed by CRSP's stock id (`permno`), in a 1.9 GB file. **Checked** from the file listing; the file itself was not downloaded.
- **`SignalDoc.csv`**: for each signal, the paper, journal, publication year, the paper's sample years, the result it reported, and how closely the reproduction matches. **Checked.**
- **114 placebos**: signals the original papers did not show to predict returns. Useful as a baseline for what luck looks like. **Checked** from the README.

Measured from `SignalDoc.csv` and `PredictorLSretWide.parquet`:

- 212 predictors from 141 distinct papers, published 1973 to 2016 (median 2006).
- Long-short returns run January 1926 to December 2025.
- 201 of the 212 have at least 10 years of data after publication. The median is 19 years.
- 12 stop early because their source data stopped: seven option-based signals (January 2023), three governance signals (2007), `PatentsRD` (2008) and `ProbInformedTrading` (2013).
- The authors grade their own reproductions: 158 good, 39 fair, 7 distant, 8 lacking data.
- 184 of the 212 are equal-weighted, as in the original papers. Equal weighting leans on small, illiquid stocks, where trading costs bite hardest.

Gaps:

- **No stock returns or prices.** The free signal file says what each stock's signal was, not what the stock then earned, so portfolios cannot be formed from it without CRSP.
- `Price`, `Size` and `STreversal` are left out of the free signal file because they are close to raw CRSP data.
- No paper published after 2016.
- No turnover figures, so trading costs cannot be worked out from the portfolio returns alone. The July 2020 release lists trading-cost portfolios (`PortCosts/`); their contents are **not checked**.
- Revisions between releases are real: 26 of 212 predictors changed noticeably in this release, mostly from bug fixes. Pin one release and say which.

## Ken French's data library

- **Source:** [Ken French data library](https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/data_library.html). **Checked.**
- **Contents:** Fama-French factors (monthly, weekly, daily); portfolios sorted on size, book-to-market, profitability, investment, earnings/price, cash flow/price, dividend yield, past returns, accruals, beta, share issues and variance; industry portfolios in 5 to 49 groups; developed-market and regional factors. **Checked** from the page's file list.
- **Coverage:** US series from 1926; exact start and end dates per file are **not checked**.
- **Licence:** use is allowed "as academics would", for summary statistics, charts and figures. The page states: "We do not allow redistribution of the data in any form". **Checked.**
- **What that means here:** download at run time, never commit or republish the files. Charts and summary numbers built from them are allowed.
- **Gap:** these are finished portfolios built from CRSP, so anything using them is level B at best.

## The sources of the whole-market papers

Looked at on 2027-01-01. These feed the 15 whole-market papers of version 1. `python -m pot public-data list` names every series and the source it comes from. `python -m pot public-data check` downloads the files into `data/public/`, which git ignores, and prints facts about them only: size, columns, first and last date. It prints no value.

| Source | What is taken from it | First and last date found | Terms |
|---|---|---|---|
| Ken French's data library | the US market and bill rate (monthly and daily), ten momentum portfolios, 30, 38 and 49 industries, 21 countries, the market of the developed countries | US market 1926-07 to 2026-10; countries 1975-01 to 2025-12; developed countries from 1990-07-02 | No redistribution in any form (see above). **Checked.** |
| Amit Goyal's predictor data, two online tables linked from his page | dividends, earnings, rates, yields, inflation, share issues, long-bond returns, the oil price, investment over capital | most from the 1920s, all to 2025-12 | No licence was found on the page, so the data is treated as not ours to pass on. **Checked** that the page names none. |
| Federal Reserve, pages on past and coming meetings | the last day of each meeting of the Open Market Committee, scheduled or held at short notice | 1978-01-17 to 2027-11-17 | A US government page, taken to be in the public domain. Its terms were not read. **Not checked.** |
| Bureau of Labor Statistics, release calendars | release days of the jobs report, consumer prices and producer prices | nothing | The site refused the program (error 403). The project does not work around that, so these dates are missing. |
| The moon | days of new and full moon, 1960 to 2035 | computed, not downloaded | none |

The project fetches nothing from FRED, the data service of the Federal Reserve Bank of St. Louis, because its terms do not allow its content to be stored. One public file the project does use, Goyal's, states that some of its recent values come from FRED and Bloomberg.

Things to know before relying on them:

- **Short-notice meetings.** The Fed's pages for 1978 to 1980 do not say which meetings were called at short notice, so for those years all meetings count as scheduled.
- **When a meeting was known.** Scheduled meetings are treated as known from 1 January of their year. That is an assumption of this project.
- **When a number was known.** Earnings, inflation and investment are published after the period they cover. `public-data list` gives the delay a rules file should allow for. A run prints a notice when a case allows for less, but does not stop.
- **Predictors made with later data.** Some columns of Goyal's files are worked out with the whole record, so an early value holds later information. The project offers none of them.
- **Changing sources.** Goyal's page says that the source of some series changed in recent years.

### Why no return series of a whole-market paper is published

A rule that moves in and out of the market earns the market's own return in every month it is in. A published monthly series would therefore repeat Ken French's figures in those months, and he does not allow that. So the public record of a run holds averages over whole windows, and sums over blocks of five years or more. It also names whose returns the result is built on: the timing rule is this project's work, the returns are not.

### Repeating a run

Anyone can download the same files and run the same code, but may not get exactly the same numbers. French and Goyal revise their files, old versions are not kept at the same address, and this project may not hand out its copy. Each record therefore gives the day of the download and the file's SHA-256, a fingerprint that changes with any change of the file. With the same fingerprint the numbers must be the same. With another one, small differences are expected.

`python -m pot public-data compare` downloads the files again, says which ones changed, and keeps none of them. The copy in use is never replaced silently: a run stops when a file is not the one that was downloaded.

## SEC EDGAR

- **Source:** [EDGAR APIs](https://www.sec.gov/search-filings/edgar-application-programming-interfaces) and [Financial Statement Data Sets](https://www.sec.gov/data/financial-statement-data-sets). **Not checked** first-hand: the facts below come from search results of the SEC's pages.
- **Contents:** company financial statement figures as filed, through a per-company API, a nightly bulk file and quarterly data sets. No key or account.
- **Coverage:** from about 2009, when the SEC began requiring machine-readable (XBRL) filings. Smaller companies phased in later.
- **Good point:** filings are dated, so it is known when each number became public, and companies that later vanished are still there.
- **Gaps:** no prices or returns. Nothing usable before 2009, while most papers' samples start decades earlier. Company-chosen tags make figures inconsistent across firms.
- **Access rules:** the SEC asks automated clients to identify themselves and limits request rates. The exact limit and the reuse terms are **not checked**.

## Free prices that include delisted stocks

None found. **Not checked** beyond search results.

- Free price sources such as Yahoo Finance and Stooq mostly carry stocks that still trade. A test built on them only ever buys survivors, which flatters most strategies.
- Free lists of delisted companies exist, but they give names and dates, not prices.
- Survivorship-free sets (CRSP, Norgate, Sharadar) are paid.
- Some free-tier APIs are reported to keep delisted tickers. They need an account and usually forbid redistribution; none was tested.

EDGAR fundamentals plus free prices would give a stock-level test only from 2009, only on survivors. That is not a faithful rebuild of any paper and should not be labelled as one.

## Sources worth checking next

All **not checked**.

- **Global Factor Data** (Jensen, Kelly and Pedersen, jkpfactors.com): returns for 153 factors in 93 countries. A second, independent set of computed returns; licence not found.
- **Hou, Xue and Zhang q-factor library** (global-q.org) and the **AQR data library**: more computed factor returns, each with its own terms.
- **Robert Shiller's long-run market data.** Not used: the project cannot read its file format, and Goyal's file holds the same kind of series.

## University access to CRSP and Compustat

Checked 2026-12-30 inside a logged-in WRDS session at the author's university, on WRDS's product list and on the query forms themselves.

**Correction:** an earlier version of this section said monthly stock returns were not available. That was a misreading. On WRDS, "CRSP Stock (Annual)" means the full stock database *refreshed once a year*, not yearly data.

**Subscribed, and relevant here:**

- `crsp_a_stock`: CRSP US Stock, annual update. Daily and monthly stock files, delisting information, distributions, names. The Monthly Stock File query form opens, and its default date range ends 2025-12-31. **Checked.**
- `comp_na_daily_all`: Compustat North America. The Fundamentals Annual form itself has not been opened yet: **not checked**.
- `comp_segments_hist_daily` (Compustat historical segments), `ff_all` (Fama-French factors), `cboe_all` (VIX), `frb_all` (Federal Reserve rates), `contrib_global_factor` (Jensen, Kelly and Pedersen's Global Factor Data). Listed as subscribed; contents **not checked**.

**Not subscribed:**

- `crsp_m_stock` and `crsp_q_stock`: the same stock database refreshed monthly or quarterly. Not needed.
- `crsp_a_ccm`: the CRSP/Compustat Merged link table. Stocks have to be matched to their accounts another way (CUSIP), and the match checked.
- CRSP index files, analyst forecasts (IBES), institutional holdings (13F), option prices (OptionMetrics), intraday trades (TAQ).

**What this means:** papers that need only CRSP prices and Compustat accounts can be rebuilt from raw data (level D). By Open Source Asset Pricing's own data categories that is at most 103 of its 141 papers; the true count will be lower once each paper's exact needs are checked. Papers built on analyst forecasts, institutional holdings or options cannot be rebuilt here and stay at level C.

### Conditions attached to WRDS data

Read on WRDS's Terms of Use (last updated 2026-08-25) and its AI policy page.

- **Academic, non-commercial research only.**
- **No automation of the website.** Scripting the login or the running of queries is not permitted, so every download is run by hand by the account holder.
- **No licensed data in AI tools.** WRDS's AI policy prohibits loading data retrieved from WRDS into LLMs and other generative AI tools. A few vendors make exceptions for protected enterprise tools; CRSP is not among them. So the AI assistant used to build this project must never read licensed rows: code is written and tested on made-up data, runs on the real data locally, and only aggregate results (portfolio returns, summary statistics) are ever shown to the AI or published.
- **No sharing or posting of the data itself.**
- **Required credit line** in anything prepared with WRDS: "Wharton Research Data Services (WRDS) was used in preparing [this project]. This service and the data available thereon constitute valuable intellectual property and trade secrets of WRDS and/or its third-party suppliers."

## What the CRSP monthly file held in the late 1980s

Looked up on 2027-01-01 for the first pilot paper, which says only that its returns come from the CRSP monthly returns file ending in December 1987 and names no exchange. A point like this is a fact about the data, not a reading of the paper, so the project settles it from documentation (`docs/roles/settling.md`).

- **Where each market's data begin.** NYSE from 31 December 1925; AMEX monthly from 31 July 1962; NASDAQ monthly from 29 December 1972. From Harvard Business School's Baker Library page "CRSP Historical Coverage". **Checked** (page read twice, by two separate fetches).
- **Two files, not one.** A software manual's page on CRSP stock files (SAS Institute, copyright 1999) names two primary stock files, the NYSE/AMEX file and the NASDAQ file, each in a daily and a monthly form. **Checked** (page read twice). That this was already the arrangement at the end of the 1980s is inferred from it, not stated.
- **When the files were joined.** CRSP's own 1997 guides to the stock and index files are reported to say that the AMEX data were combined with the NYSE monthly file into a NYSE/AMEX monthly file, and that the NASDAQ file was first released in 1987 and later merged in. These were seen only as search excerpts, and one CRSP history page that is no longer online is reported to give 1984 for NASDAQ. **Not checked.**
- **Kinds of security.** Later CRSP documentation is reported to list more than ordinary common shares in the stock files (certificates, depositary receipts, closed-end funds, real-estate trusts and others). **Not checked**, and nothing was found for the 1987 edition.
- **Not found:** any CRSP manual from 1986 to 1989, the year AMEX stocks entered the monthly file, and the year the NASDAQ file was merged in.

What this means for a paper of that time that names only "the CRSP monthly returns file": stocks of the New York and American exchanges is the likelier reading, because NASDAQ stocks sat in a separate file. A file with New York stocks alone is not ruled out. Such a paper is therefore run on New York and American exchange stocks, with New York stocks alone declared beforehand as a check to run beside it. Anyone who has a CRSP stock file guide of 1987 or 1988 could settle it.

## Rules for this repo

- Raw data is downloaded at run time into `data/`, which git ignores.
- Nothing from Ken French's library or WRDS is committed or republished. WRDS data is kept in a folder outside this repo.
- Open Source Asset Pricing data may be redistributed with credit, but is still fetched from its pinned release, not copied here.
- Papers are linked, not stored.
