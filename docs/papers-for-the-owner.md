# Papers the owner has to save by hand

The project's tools do not get past a page that asks for a login, a payment or proof of not being a robot, and most older articles sit behind one. For those papers the owner opens the page in his own browser and saves the file. This page lists what is waiting. The librarian's rules are in `docs/roles/librarian.md`.

## How

1. Open the first page listed for the paper in an ordinary browser.
2. If the paper can be read there, save the PDF under the name in the table, inside the project folder. The `papers` folder is ignored by git, so nothing you save there is ever published.
3. Tell the AI which papers you saved. It checks each file (right paper, all pages), records where it came from, and the readers start.

A copy that anyone may read (an author's page, SSRN, an article the publisher has made free) is the safe choice. A copy you can open only because your library pays for it comes with the library's and the publisher's terms, and some of those forbid loading the text into AI tools. That is yours to check, as it was for the stock data. If a paper can only be had that way and the terms forbid it, say so: the paper is then replaced by the next one on the list, and the site says why.

## The ten pilot papers

Found and saved by the librarian: `jegadeesh1990` and `jegadeesh1993` (the published articles, from the author's own page), `novymarx2013` (the author's working paper of June 2012) and `piotroski2000` (a later reprint by the author's school).

Waiting for the owner:

| Paper | Save as | Where to look, best first | What the librarian saw |
|---|---|---|---|
| Fama and French 1992 | `papers/fama1992/paper.pdf` | https://onlinelibrary.wiley.com/doi/10.1111/j.1540-6261.1992.tb04398.x then https://www.jstor.org/stable/2329112 | Listed as free to read at the publisher. Both pages answered the tools with a robot check |
| Banz 1981 | `papers/banz1981/paper.pdf` | https://doi.org/10.1016/0304-405x(81)90018-0 | The publisher's page refused the tools. No working paper found |
| Sloan 1996 | `papers/sloan1996/paper.pdf` | https://ssrn.com/abstract=2598 then https://doi.org/10.2308/tar-9608042309 then JSTOR, by title | Listed as free on SSRN. All three answered the tools with a robot check |
| Cooper, Gulen and Schill 2008 | `papers/cooper2008/paper.pdf` | https://papers.ssrn.com/sol3/papers.cfm?abstract_id=760967 then https://doi.org/10.1111/j.1540-6261.2008.01370.x | The working paper is listed as free on SSRN, the article is not free. Robot checks |
| Ariel 1987 | `papers/ariel1987/paper.pdf` | https://dspace.mit.edu/handle/1721.1/48463 then https://doi.org/10.1016/0304-405x(87)90066-3 | A working paper of 1983, revised 1984, at the author's institution, probably free. Robot check on the file |
| Faber 2007 | `papers/faber2007/paper.pdf` | https://doi.org/10.3905/jwm.2007.674809 | Needs the text as published in 2007. The journal's page asks for a login. The author's page and SSRN offer a 2013 update, which a reader must not see because it reports later years; the librarian set that file aside |

Worth having as well, because only another version was found: the published article of `novymarx2013` (https://doi.org/10.1016/j.jfineco.2013.01.003) and of `piotroski2000` (https://www.jstor.org/stable/2672906, or https://papers.ssrn.com/sol3/papers.cfm?abstract_id=249455). Save them as `papers/<paper id>/published.pdf`, not over the file that is there.
