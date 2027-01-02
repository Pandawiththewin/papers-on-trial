# The website

A static site (Next.js, exported as plain files) that shows the scoreboard and a page for each of the 15 papers of version 1 (`protocol/scope.yaml`). It reads only the files in `data/`, which are described in `DATA.md`. `python -m pot site-data`, run in the main folder of the repository, writes them from what the project publishes. So far no paper has a result, and the site says how far each has come.

For building the site there is also made-up data in `demo-data/`. Every one of its files says so, and so does every page made from it.

Requires Node 22 or later. Run everything in this folder.

    npm ci               install
    npm run demo-data    write the demo data again (always the same numbers)
    npm test             run the tests
    npm run build        check every data file and write the site to out/
    npm run typecheck    check the types
    npm run preview      show out/ at http://localhost:4173 until you press Ctrl+C

`npm run dev` shows changes while you edit.

To see the site with the demo data, set `SITE_DATA=demo` for `npm run dev` or `npm run build`, for example `SITE_DATA=demo npm run dev`. In PowerShell: `$env:SITE_DATA = "demo"; npm run dev`, and `Remove-Item Env:SITE_DATA` to go back.

To serve the site from a folder of a domain, set `SITE_BASE_PATH` for both the build and the preview, for example `SITE_BASE_PATH=/papers-on-trial npm run build`. In PowerShell: `$env:SITE_BASE_PATH = "/papers-on-trial"; npm run build`.

In Git Bash on Windows, also set `MSYS2_ENV_CONV_EXCL=SITE_BASE_PATH`, or the value is rewritten into a Windows path.

`npm run demo-data` deletes the files in `demo-data/` and writes them again. It refuses to run if the scoreboard there is not marked as made up, and it never touches `data/`.

Nothing here publishes the site. Publishing is a separate step that the owner decides on.

## Where things are

- `app/`: the pages. `components/`: the scoreboard and the charts, drawn as SVG.
- `lib/contract.ts`: the data types and the parser. `lib/words.ts`: the fixed words for outcomes, evidence levels and checks.
- The guide page shows `docs/how-it-works.md` of the main folder. `lib/markdown.ts` reads headings, paragraphs, lists, bold, code and web links, and nothing else, so the guide uses no tables.
- `tools/`: the demo data generator, the clean-up step of the build and the preview server.
