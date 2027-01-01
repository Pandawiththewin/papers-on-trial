# Papers the owner has to save by hand

The project's tools stop at a page that asks for a login, a payment or proof of not being a robot. Many older articles sit behind such a page. For those papers the owner opens the page in his own browser and saves the file. This page lists the papers that are still missing. The librarian's rules are in `docs/roles/librarian.md`.

Version 1 of the project is the 15 whole-market strategies of `protocol/lists/market_papers.yaml`. The librarian has found a copy of 8 of them, and of all 3 reserves. The other 7 are below.

## How

1. Open the first page listed for the paper in an ordinary browser.
2. Check that it offers the version named below. If the paper can be read there, save the PDF under the name given, inside the project folder. The `papers` folder is ignored by git, so nothing you save there is ever published.
3. Tell the AI which papers you saved. It checks each file (right paper, all pages), records where it came from, and the readers start.

A copy that anyone may read (an author's page, SSRN, a university's repository) is the safe choice. A copy you can open only because your library pays for it comes with the library's and the publisher's terms. Some of those forbid loading the text into AI tools, and that is yours to check. If a paper can only be had that way and the terms forbid it, say so. The paper is then replaced by the next one on the list, and the site says why.

## The papers

"Listed as free" means that the OpenAlex catalogue says so. The tools tried one SSRN page, met a robot check, and left the other SSRN pages alone, as the rules ask.

### `faber2007`

- Paper: M. T. Faber (2007), A Quantitative Approach to Tactical Asset Allocation, Journal of Wealth Management 9(4), 69-79.
- Wanted: the article of 2007, or the working paper of 2006 to early 2007. Not the updates of 2009 and 2013. They report later years, which a reader must not see.
- Where: https://doi.org/10.3905/jwm.2007.674809 (the journal, asks for a login). https://ssrn.com/abstract=962461 is the paper's page on SSRN, but the file there is probably the update of 2013, so look at its first page before you save it.
- Save as: `papers/faber2007/paper.pdf`. Leave the file `held-2013-update.pdf` in that folder alone.

### `ariel1987`

- Paper: R. A. Ariel (1987), A Monthly Effect in Stock Returns, Journal of Financial Economics 18(1), 161-174.
- Wanted: the article, or the working paper of MIT's Sloan School from 1983, revised in 1984.
- Where: https://dspace.mit.edu/handle/1721.1/48463 (the working paper, the page opens and the file asks for proof of not being a robot). Then https://doi.org/10.1016/0304-405x(87)90066-3 (the article, not listed as free).
- Save as: `papers/ariel1987/paper.pdf`

### `barroso2015`

- Paper: P. Barroso and P. Santa-Clara (2015), Momentum Has Its Moments, Journal of Financial Economics 116(1), 111-120.
- Wanted: the article, or the latest working paper from before it.
- Where: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=2041429 (the working paper, listed as free). Then https://doi.org/10.1016/j.jfineco.2014.11.010 (the article, not listed as free).
- Save as: `papers/barroso2015/paper.pdf`

### `bouman2002`

- Paper: S. Bouman and B. Jacobsen (2002), The Halloween Indicator, "Sell in May and Go Away": Another Puzzle, American Economic Review 92(5), 1618-1635.
- Wanted: the article, or the latest working paper from before it.
- Where: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=76248 (the working paper, listed as free). Then https://www.aeaweb.org/articles?id=10.1257/000282802762024683 (the article's page opens, the file asks for proof of not being a robot).
- Save as: `papers/bouman2002/paper.pdf`

### `rapach2010`

- Paper: D. E. Rapach, J. K. Strauss and G. Zhou (2010), Out-of-Sample Equity Premium Prediction: Combination Forecasts and Links to the Real Economy, Review of Financial Studies 23(2), 821-862.
- Wanted: the article, or the latest working paper from before it.
- Where: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=1257858 (the working paper, listed as free). Then https://doi.org/10.1093/rfs/hhp063 (the article, robot check, not listed as free).
- Save as: `papers/rapach2010/paper.pdf`

### `hong2007`

- Paper: H. Hong, W. Torous and R. Valkanov (2007), Do Industries Lead Stock Markets?, Journal of Financial Economics 83(2), 367-396.
- Wanted: the article, or the latest working paper from before it. The copy in the university repository is from November 2002, so the one on SSRN is better if it is newer.
- Where: https://papers.ssrn.com/sol3/papers.cfm?abstract_id=326422 (a working paper, listed as free). Then https://escholarship.org/uc/item/6x49x543 (the version of 2002 at the University of California, listed as free, the file was refused to the tools).
- Save as: `papers/hong2007/paper.pdf`

### `balvers2006`

- Paper: R. J. Balvers and Y. Wu (2006), Momentum and Mean Reversion Across National Equity Markets, Journal of Empirical Finance 13(1), 24-48.
- Wanted: the article. No free version under this title was found.
- Where: https://doi.org/10.1016/j.jempfin.2005.05.001 (the article, not listed as free). A paper of May 2002 by the same authors has another title and may be an early form of this one: https://www.aof.org.hk/uploads/publication/298/ub_full_0_2_37_wp200211_text.pdf. The tools could not check that site's certificate and did not open it. Save that one only as `papers/balvers2006/early-version.pdf`, so that it can be compared first.
- Save as: `papers/balvers2006/paper.pdf`
