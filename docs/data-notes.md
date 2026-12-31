# Data notes

What free data can honestly support, checked on 2026-12-30. Each claim is marked **checked** (read on the source's own page or measured from a downloaded file) or **not checked** (from search results or memory, to be confirmed before relying on it).

## The short answer

With free data alone, most stock-picking papers **cannot be rebuilt from scratch**. Rebuilding one needs monthly returns for every US stock, including the ones that later went bust or were bought out. That history comes from CRSP, which is licensed, and no free substitute was found.

So the 100 papers fall into evidence levels:

| Level | What we do ourselves | Papers it fits | Data |
|---|---|---|---|
| **A. Rebuilt from raw data** | Everything: signal, portfolio, returns | Strategies that trade whole markets or asset classes: market timing, trend following on indices, calendar effects | Free index, rate and macro series |
| **B. Rebuilt from building blocks** | The trading rule, applied to portfolios someone else formed | Rules that trade industries or factors, such as industry momentum or factor timing | Ken French's portfolio returns |
| **C. Evaluated, not rebuilt** | The out-of-sample test, cost adjustment and statistics, on returns others computed | Stock-picking papers: value, momentum, accruals and the like | Open Source Asset Pricing portfolio returns |
| **D. Rebuilt from licensed data** | Everything, for stock-picking papers | Any paper in level C | CRSP and Compustat through a university WRDS subscription |

Level C alone covers more than 100 papers: Open Source Asset Pricing documents 212 predictors from 141 distinct papers. Level D is not free data in the open sense, but it may cost nothing: see [University access](#university-access-to-crsp-and-compustat). How many papers fit levels A and B has not been counted yet; it depends on which papers are chosen.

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
- **Index and macro series** for level A: FRED, Robert Shiller's long-run market data, Goyal and Welch's predictor data. Coverage and terms to confirm paper by paper.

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

## Rules for this repo

- Raw data is downloaded at run time into `data/`, which git ignores.
- Nothing from Ken French's library or WRDS is committed or republished. WRDS data is kept in a folder outside this repo.
- Open Source Asset Pricing data may be redistributed with credit, but is still fetched from its pinned release, not copied here.
- Papers are linked, not stored.
