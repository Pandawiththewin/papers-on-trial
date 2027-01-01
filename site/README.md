# The website

A static site (Next.js, exported as plain files) that shows the scoreboard and a card per paper. It reads only the files in `data/`, which are described in `DATA.md`. At the moment they are made up, and every page says so; the notice goes away only when the files themselves say `"fake": false`.

Requires Node 22 or later. Run everything in this folder.

    npm ci               install
    npm run data         write the demo data again (always the same numbers)
    npm test             run the tests
    npm run build        check every data file and write the site to out/
    npm run typecheck    check the types
    npm run preview      show out/ at http://localhost:4173 until you press Ctrl+C

`npm run dev` shows changes while you edit.

To serve the site from a folder of a domain, set `SITE_BASE_PATH` for both the build and the preview, for example `SITE_BASE_PATH=/papers-on-trial npm run build`. In PowerShell: `$env:SITE_BASE_PATH = "/papers-on-trial"; npm run build`.

In Git Bash on Windows, also set `MSYS2_ENV_CONV_EXCL=SITE_BASE_PATH`, or the value is rewritten into a Windows path.

`npm run data` deletes the demo files and writes them again. It refuses to run if the scoreboard is not marked as made up.

Nothing here publishes the site. Publishing is a separate step that the owner decides on.

## Where things are

- `app/`: the pages. `components/`: the scoreboard and the charts, drawn as SVG.
- `lib/contract.ts`: the data types and the parser. `lib/words.ts`: the fixed words for outcomes, evidence levels and checks.
- `content/guide.md`: the text of the guide page.
- `tools/`: the demo data generator, the clean-up step of the build and the preview server.
