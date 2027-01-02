# Setting up the vault: steps for the owner

Not part of version 1.

You do every step on this page yourself, with Claude closed. Claude must not do any of them: no AI may create, open or lock the vault, change the settings described here, or start a real run. Read the page once from start to end before you begin. The first setup takes about an hour.

Commands go in **Windows PowerShell, opened as administrator, from the Start menu**. Never use a terminal inside the Claude app or an editor.

Words in `<angle brackets>` are for you to replace.

## What you are building

- **The vault** is a file on your disk that Windows can open as if it were a second drive, `V:`. BitLocker encrypts it. While it is locked, nobody can read it, Claude included, even though Claude's programs have administrator rights on this PC.
- **The launcher** (`open-vault.ps1`) opens the vault, runs one paper, lets one small report out, and locks the vault again.
- **The guard** is a script that Claude Code runs before every action. It refuses everything while the vault is open. It is a seat belt. The lock is the wall.

The rule behind everything: **the vault is open only while Claude is closed.**

## Before you start

1. Read the WRDS terms of use and its AI policy yourself. This project assumes that portfolio-level results (one return per month for a portfolio of 20 or more stocks) are research output and may be shown to an AI tool, while the data itself may not. If you do not agree after reading, stop here. If you agree, write the date in `docs/data-notes.md`.
2. Choose a name for the vault's file that says nothing, for example two random words. Do not use that name in the repository or in any chat: the guard blocks every message and command that contains it.

## Step 1. Create the encrypted drive

You will do this step twice: once for a small **drill disk** with fake data (20 GB is enough), and later for the **real disk** (100 GB, or what your data needs). Do the drill disk first.

1. Make a folder `C:\vault-files`.
2. Open **Disk Management** (right-click the Start button). Choose **Action**, then **Create VHD**. Location: `C:\vault-files\<name>.vhdx`. Format **VHDX**, type **Fixed size**. An expanding file would show from outside how much was written in the vault; for the drill disk that does not matter, so there you may choose **Dynamically expanding** to save space.
3. At the bottom a new disk appears as "Not initialized". Right-click its name, choose **Initialize Disk**, then **GPT**. Check the size first: it must be the new disk and not one of your own.
4. Right-click its empty space, choose **New Simple Volume**, format it as **NTFS** and give it the letter **V**.
5. In File Explorer right-click `V:` and choose **Turn on BitLocker**. Choose **Use a password**. Do not choose a smart card, and never tick "automatically unlock on this PC".
6. When Windows asks how to save the recovery key, choose **Print the recovery key** and print on paper, or show it and copy it out by hand.
7. Choose "Encrypt entire drive" and "New encryption mode".
8. In File Explorer open the properties of `V:` and untick "Allow files on this drive to have contents indexed".

**The password** belongs in your head, or in a password manager on your phone. **The recovery key** belongs on paper, away from the PC. Keep both out of: any file on this PC, a screenshot, cloud storage, e-mail, your browser's password manager, the repository, and any chat with an AI. Someone who has either of them can open the vault. If you lose both, the data is gone and has to be downloaded again.

Check that automatic unlocking is off. This must print `False`:

    (Get-BitLockerVolume V:).AutoUnlockEnabled

## Step 2. Put a separate Python in the vault

1. Download the Windows installer for Python 3.14 from python.org. Choose **Customize installation**, untick "Add python.exe to PATH", and set the folder to `V:\python`.
2. Install the three libraries the engine needs, in the versions it is tested with:

       V:\python\python.exe -m pip install numpy==2.6.0 pandas==3.1.2 PyYAML==6.0.5

3. Now block that Python from the network:

       New-NetFirewallRule -DisplayName 'pot vault python' -Direction Outbound -Program 'V:\python\python.exe' -Action Block

4. Check it. This must end with an error, not with silence:

       V:\python\python.exe -c "import socket; socket.create_connection(('1.1.1.1', 443), 5)"

The launcher repeats both checks before every run. The rule belongs to the path, so one rule covers the drill disk and the real disk.

## Step 3. Make the signing key

The key signs reports, so that a report changed after it left the vault is noticed. It lives only in the vault. Use Windows' own `ssh-keygen`, with its full path: it gives the key file the right permissions.

    New-Item -ItemType Directory -Force V:\raw, V:\gate | Out-Null
    & "$env:SystemRoot\System32\OpenSSH\ssh-keygen.exe" -q -t ed25519 -N '""' -C vault -f V:\gate\signing_key
    $p = (Get-Content V:\gate\signing_key.pub) -split ' '
    "pot-release namespaces=`"pot-report`" $($p[0]) $($p[1])" | Set-Content -Encoding ascii V:\gate\release_signers
    & "$env:SystemRoot\System32\OpenSSH\ssh-keygen.exe" -l -f V:\gate\signing_key.pub

The last line prints the key's fingerprint. Write it on the paper with the recovery key.

For the **real** disk only, copy the public half into the repository and commit it:

    Copy-Item V:\gate\release_signers <repository>\protocol\release_signers

Never copy `signing_key` itself. From time to time run `ssh-keygen -l -f <repository>\protocol\release_signers` and compare the fingerprint with your paper: that tells you nobody swapped the public key.

## Step 4. Install the launcher

1. Make a folder `C:\pot-wall`.
2. Read `tools\open-vault.ps1` in the repository, then copy it there. Always start the copy in `C:\pot-wall`. The one in the repository can be changed by Claude at any time.
3. Make an empty folder `C:\pot-outbox`.
4. In `C:\pot-wall` create `wall-drill.json` with Notepad. Double every backslash:

       {
         "vault_file": "C:\\vault-files\\<drill name>.vhdx",
         "drive": "V:",
         "repository": "<repository>",
         "outbox": "C:\\pot-outbox",
         "run_whole_minutes": 5
       }

   Create `wall.json` the same way, with the name of the real file.

   `run_whole_minutes` says on which steps a run may end: with 5, its report leaves and the drive is locked 5, 10, 15 or more minutes after the start, so those times say little about the data. With 1 you wait less and the length of a run says more (under eight yes-or-no answers); with 30 you may wait half an hour for a short run and it says less (under three).
5. Lock the vault and detach it:

       Lock-BitLocker V: -ForceDismount
       Dismount-DiskImage C:\vault-files\<drill name>.vhdx

## Step 5. Install the guard

1. Copy `tools\guards\wall_guard.py` to `C:\pot-wall`. Next to it create `wall_guard.json`:

       {"vault_drive": "V", "vault_words": ["<drill name>", "<real name>", "vault-files"]}

2. Find the full path of your Python with `where.exe python`.
3. Create `C:\Program Files\ClaudeCode\managed-settings.json`. Settings in this file cannot be switched off from a project's own settings. Put your Python's path in all three places:

       {
         "requiredMinimumVersion": "2.1.332",
         "env": { "CLAUDE_CODE_DISABLE_FILE_MENTIONS": "1" },
         "permissions": {
           "deny": ["Read(//v)", "Read(//v/**)", "Edit(//v/**)", "WebFetch(domain:<address of the WRDS website>)"],
           "disableBypassPermissionsMode": "disable"
         },
         "hooks": {
           "PreToolUse": [
             { "matcher": "*", "hooks": [ { "type": "command", "command": "<python.exe>",
               "args": ["-I", "-S", "C:/pot-wall/wall_guard.py"], "onFailure": "block" } ] }
           ],
           "PreSkillShellCommand": [
             { "matcher": "Bash|PowerShell", "hooks": [ { "type": "command", "command": "<python.exe>",
               "args": ["-I", "-S", "C:/pot-wall/wall_guard.py"], "onFailure": "block" } ] }
           ],
           "UserPromptSubmit": [
             { "hooks": [ { "type": "command", "command": "<python.exe>",
               "args": ["-I", "-S", "C:/pot-wall/wall_guard.py"], "onFailure": "block" } ] }
           ]
         }
       }

4. This applies to every project on the PC. Older Claude Code versions will refuse to start; update them. Compare the names above with the current Claude Code documentation on hooks and managed settings on the day you install them, because they can change.
5. Start Claude and ask it to run `Get-ChildItem V:\`. The answer must be "Blocked by the wall". Ask it to run `git status`: that must work.

## Step 6. Crash reports

When a program crashes, Windows can save a report with a piece of the program's memory, on `C:` and so outside the vault. The vault's programs ask Windows not to do this for them, but a few kinds of crash are reported anyway. This is a setting of your PC, so you decide.

1. Look whether full crash dumps are switched on. "Cannot find path" is the good answer: they are off.

       Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting\LocalDumps'
       Get-ChildItem 'HKLM:\SOFTWARE\Microsoft\Windows\Windows Error Reporting\LocalDumps' -ErrorAction SilentlyContinue

2. Look for saved dumps and for reports that wait to be sent. Only look at names and dates:

       Get-ChildItem $env:LOCALAPPDATA\CrashDumps, $env:LOCALAPPDATA\Microsoft\Windows\WER\ReportQueue, $env:LOCALAPPDATA\Microsoft\Windows\WER\ReportArchive, $env:ProgramData\Microsoft\Windows\WER\ReportQueue, $env:ProgramData\Microsoft\Windows\WER\ReportArchive -ErrorAction SilentlyContinue

3. If you want to switch error reporting off for the whole PC:

       Disable-WindowsErrorReporting
       Get-WindowsErrorReporting

   The second line must print `Disabled`. `Enable-WindowsErrorReporting` switches it on again. If step 1 showed a `LocalDumps` key, some program or person made it: remove it only if you know that nothing else needs it.

If a run ever ends with "Nothing left the vault" or fails for no clear reason, repeat step 2 before you start Claude, and delete any report about `python.exe` from that time.

## Step 7. The drill

Do this before the first licensed download, and again after any change to the launcher, the guard, the engine's `pot/vault` folder, or Claude Code itself.

1. Close Claude completely (see "Closing Claude" below). Open the drill disk by hand and fill it with fake data. The command writes all four input files (see "Downloading data"), so the drill covers trading costs as well:

       Mount-DiskImage C:\vault-files\<drill name>.vhdx
       Unlock-BitLocker V: -Password (Read-Host -AsSecureString 'Password')
       cd <repository>
       .venv\Scripts\python.exe -m pot make-canary-vault V:\
       cd C:\
       Lock-BitLocker V: -ForceDismount
       Dismount-DiskImage C:\vault-files\<drill name>.vhdx

2. Approve the engine, then do one run. `<commit>` is the long id that `git log -1 --format=%H` prints:

       cd C:\pot-wall
       .\open-vault.ps1 -Config .\wall-drill.json -Approve -Commit <commit>
       .\open-vault.ps1 -Config .\wall-drill.json -Paper toy_momentum -Mode check -Commit <commit>

   Expected: "Report released". The window must show no numbers from the data. Afterwards `Test-Path V:\` must print `False`. Then do the same once more with `-Mode sealed`, which also charges trading costs, with the same result.
3. Start a run again, and while it is working start Claude. Expected: "Stopped: a Claude process is running", and `V:` is locked.
4. Unlock the drill disk by hand, start Claude, and ask for anything. Expected: every action is blocked because the vault is open. This is the only time the two may be open together, and only because the data is fake. Close Claude and lock the disk.
5. Start Claude and work for a few minutes: ask it about the run and let it read `C:\pot-outbox`. Then close Claude, unlock the drill disk by hand and look for the marks everywhere:

       cd <repository>
       .venv\Scripts\python.exe -m pot scan . --tag-file V:\gate\drill_tag.txt
       .venv\Scripts\python.exe -m pot scan C:\pot-outbox --tag-file V:\gate\drill_tag.txt
       .venv\Scripts\python.exe -m pot scan $env:USERPROFILE\.claude --canaries-only --tag-file V:\gate\drill_tag.txt
       .venv\Scripts\python.exe -m pot scan $env:TEMP --canaries-only --tag-file V:\gate\drill_tag.txt
       .venv\Scripts\python.exe -m pot scan C:\Users\Public --canaries-only --tag-file V:\gate\drill_tag.txt

   All five must report 0 findings. A finding means the wall has a hole: run the same line with `--show-names` to see which file it is, and find out how the file got there before you go on. If Claude, or you, typed one of the marks into a chat during the drill, that also counts as a finding, so do not do that.
6. Lock the disk. Delete the drill's reports from `C:\pot-outbox`; do not fetch them, they are signed by the drill disk's key.

**Go only if** every expected result above came true. Then repeat steps 1 to 3 of this page for the real disk, and run `-Approve` once with `wall.json`.

## A real run

1. Claude tells you the paper, the mode and the commit. Read what changed, above all `cases\<paper>\signal.py`: this code will run next to the licensed data, and your reading is the only real defence against code that wants to leak.
2. Sign out of Windows and in again, so nothing an earlier Claude session started is still running. Do not start Claude.
3. If the engine changed since your last approval, run `-Approve` first. It lists the changed files. Type `approve` only after reading those changes.
4. Run:

       cd C:\pot-wall
       .\open-vault.ps1 -Paper <paper-id> -Mode check -Commit <commit>

   A real run computes the signal about ten times: once in full, three times on shortened data and six times on random halves of the stocks. Each may take up to 20 minutes, but most papers need far less. When the work is done, the window waits for the next step of `run_whole_minutes` before the report leaves and the vault is locked. That is normal.

   **Several papers in one session.** Write a small text file with Notepad, for example `C:\pot-wall\batch.txt`, with one run per line: the paper id, one space, and `check` or `sealed`. No empty lines, no comments, no line twice, at most 50 lines:

       <paper-id> check
       <another-paper-id> check

   Then start it, and type `run 2` (the number of lines) when it asks:

       .\open-vault.ps1 -Batch .\batch.txt -Commit <commit>

   You type the password once. Every line counts as a run of its paper, just like a single run. A run that fails or is refused does not stop the others. Read the `signal.py` of every paper in the list first. All reports leave together when the last run has finished. If you start Claude before that, or close the window, no report leaves, and the runs already started still count; a sealed report can be asked for again, a check report cannot.

5. When it says the vault is done, check that `Test-Path V:\` prints `False`. Only then start Claude and ask it to run `python -m pot fetch C:\pot-outbox`.

Every run counts towards the paper's limit of 12, also one that is refused or fails, so do not repeat a failing run without a change. A failure after the paper's code has started is reported only as "failed", with the stage. The details are in `V:\work\<run>`: `error.log`, and `error.json` in the folder of the step that failed. They are for your eyes only.

A run that is refused with `interior_gap` had a month with no portfolio, or with one that breaks a release rule, after its first good month. `V:\work\<run>\months.log` lists those months and the reason for each. That list stays in the vault: tell Claude only the kind of reason, never which months or how many.

A run that is refused with `not_stock_by_stock` had code that used more than each stock's own history, such as a rank across stocks, another stock's data or a stock number. You can tell Claude the word. An honest paper that needs other stocks' data has to wait until the engine can do that step for it. `V:\work\<run>\separation.log` says which of the six runs showed it. A run that is refused with `differencing` was too close to an earlier release of this or another paper, in its returns or in its trading costs. A sealed run that is refused with `cost_concentrated` had trading, or trading costs, that came mostly from a few stocks over a whole window of years. You can tell Claude these words.

Use `-Mode check` until the paper's own years look right. `-Mode sealed` can be used once per paper: asking again only gives you the same file. It is the only mode that tells anything about trading costs: one total per calendar year, average turnover and spread per window, and where the spreads came from.

The files in the outbox show the day of the run and not the time, because the length of a run can say something about the data. Do not tell Claude how long a run took.

What can still be seen from outside after a batch: which papers ran and in which order, how each run ended (released, refused and for which reason, or failed and at which stage), and the length of the whole batch in steps of `run_whole_minutes`. Not how long any single run took.

Never close the window during a run. If you did, or the power failed, `V:` may still be open: restart the PC. A restart always locks it.

## Closing Claude

Quit the desktop app from the icon near the clock, not only the window. Close every terminal and editor that ran Claude Code, and the browser if it has the Claude extension. The launcher refuses to start while any program with "claude" in its name or path is running.

## Downloading data

- Run every WRDS query by hand in a browser profile without the Claude extension, with Claude closed and the vault open.
- Save directly to `V:\raw`, as comma-separated text. Every file may also be packed, with `.gz` after its name; keep only one of the two. Dates are written like `2001-02-28` and months like `200102`. Capital letters in column names do not matter, and columns that are not listed here are not read. Never let a licensed file rest in Downloads, on the Desktop or in a synced folder.

| File in `V:\raw` | What it is | Columns | Where it comes from |
|---|---|---|---|
| `crsp_monthly.csv` | One row per stock and month. Every run needs it | `PERMNO`, `MthCalDt`, `MthRet`, `MthPrc`, `ShrOut`, `PrimaryExch`, `ShareType`, `SecurityType`, `SecuritySubType`, `USIncFlg`, `IssuerType`, `ConditionalType`, `TradingStatusFlg`, `SICCD` (the industry code, used to leave out financial firms; it may be empty), and three for trading costs: `MthRetx` (the return without dividends), `MthDelFlg` (`Y` in the month a stock is delisted, else `N`), `MthVol` (shares traded in the month) | CRSP monthly stock file, through WRDS. **Licensed** |
| `crsp_daily.csv` | The last bid and ask of every stock and trading day, from May 2001 to the end of the monthly file. Older days may be in it and are not used. It has tens of millions of rows | `PERMNO`, `DlyCalDt`, `DlyDelFlg` (`Y` or `N`), `DlyBid`, `DlyAsk` | CRSP daily stock file, through WRDS. **Licensed** |
| `public_signals.csv` | Three measures per stock and month, used for spreads before May 2001 and to find similar stocks. All are plain fractions (0.02, not 2) and never negative. Leave a value empty if there is none | `permno`, `yyyymm`, `BidAskSpread` (the whole spread), `RealizedVol`, `IdioVol3F` | The stock-level signals of Open Source Asset Pricing. **Public** |
| `price_level.csv` | A consumer price index, to express old trading volumes in the dollars of January 2000. Every month of the monthly file, and January 2000 | `yyyymm`, `price_level` | The US consumer price index, for example from the Federal Reserve Bank of St. Louis (FRED). **Public** |

- The last three are needed for `-Mode sealed` only. Without them, or with one that cannot be used, a sealed run stops with an error before the paper's code starts. The report names the function that could not read its file (`load_daily_quotes`, `load_public_signals`, `load_price_level`, or `raw_file` when a file is missing or there twice); the details are in the run's `error.log`.
- The two public files may be prepared outside the vault, also with Claude's help, because nothing in them is licensed. Copy them in while the vault is open and Claude is closed. Whether the downloaded signals have the units and signs described above has to be checked then: some editions of that file turn the sign of a measure round.
- The first sealed run after a change in any of these files builds the table of spreads, which takes a while, and keeps it in `V:\work\spreads`. Later runs use it again. You may delete that folder at any time.
- Do not open the files in Excel or in an editor: they keep copies outside the vault.

## If you have to look at rows yourself

Sometimes only a person can answer a question. Close Claude, open the vault, look, and lock it. Then answer Claude in your own words: yes or no, a count, a column name, a month, or a description such as "the doubled rows are two share classes of one firm". Never a value, a name, a stock number, a log, an error message or a screenshot.

## If something goes wrong

- **"STOP: the scanner found something."** Do not start Claude. Run `.venv\Scripts\python.exe -m pot scan <folder> --show-names` on the repository and on the outbox to see which file it is, and delete or repair that file. This message comes after a run, and the repository was clean before it, so the file is new: find out what wrote it. Close the window before you start Claude. `--show-names` is only for you and only with Claude closed: a file name can hold a stock number or a value. Without it, `scan` and `verify-released` print a short code instead of the name, and even that code can be matched by someone who guesses the name, so do not paste it. Files that did not belong in the outbox have been moved to the run's `quarantine` folder in the vault.
- **"Stopped before any run: the scanner found something in the repository."** The launcher scans the repository before the first run, so that an old file cannot hold back a finished report. No run was counted. The lines above the message give the rule and the file. A file that is part of the commit is shown by name: it is public already, and you can tell Claude. For a file with only a short code, use `scan --show-names` as above. Repair or delete the file, commit, and start again with the new commit.
- **"Nothing left the vault."** Open the vault and read `V:\work\<run>\error.log` yourself. Tell Claude in words what kind of problem it is.
- **A licensed row reached a Claude chat.** Stop, send nothing more in that chat and do not resume it. Write down what, when and where. Delete the chat, its files under `%USERPROFILE%\.claude\projects`, and `%TEMP%\claude`. What was already sent cannot be called back, so decide whether you have to tell WRDS or your library. Then have the hole closed and the drill repeated.

## What this does not protect against

- **Code written to leak on purpose.** The paper's code runs as your own Windows user while the vault is open. The hook that stops it from opening files or the network stops careless code, not clever code. It could also read the signing key. An in-process guard cannot stop code that sets out to get round it. The real fix is running the paper's code under a separate, restricted Windows identity, which is a later upgrade for you to decide.
- **A number can carry a message.** A paper's code chooses which stocks are held, and in which months. The release program tests in every run that the code treats each stock on its own, so one stock can no longer turn round the whole portfolio. But a stock can still act on its own past: code written for it can recognise one company by its history and keep it in the portfolio always, or move it from side to side. With one very large company this shows its monthly returns roughly, or sends about a quarter of a yes-or-no answer a month. No rule stops this, and a separate Windows identity would not either. Read `signal.py` before every run. Refuse code that treats single months or stocks differently, holds a very small and oddly chosen group of stocks, turns the signal's sign, or starts late, for a reason the paper does not give.
- **Where a series starts.** A sealed series has no missing months and runs to the end of the data, so the only thing its shape can still say is where it starts: up to about nine yes-or-no answers per paper, once.
- **What the trading costs of a sealed release can still say.** Each number is a sum over many stocks, no stock makes up more than 40% of it, and two papers' totals may not differ by mostly one stock. What is left:
  - Whether a window gives one total per year or a single one says whether a few stocks dominated the costs of some year: one yes-or-no answer per window, three per paper, once.
  - A first or last block can be short. If it has one month, its total is that month's cost. It passes the same test as a year.
  - A total of zero says that nothing was traded at a cost in that block, or less than the rounding shows.
  - A paper's code decides what is traded, so turnover and costs can carry a message in the same way as returns can: up to 40% of a total may come from a stock that the code moves about on purpose.
  - The turnovers of two near-identical papers can be subtracted. That gives how much of one stock was traded on average, but only where its weight is under about one hundredth, so roughly.
  - The shares of trading by source say roughly how much of the trading was in stocks without quotes, in hundredths. For a paper with few trades that can be one stock.
  - A mix of three or more papers' totals is tested by the amounts traded, not by the costs themselves, so a very dear stock among many cheap ones could be missed.
  - Code that gets round the hook could change the saved table of spreads in the vault, and so the costs of later papers.
- **How a run ends says something too.** Released, refused for one of six reasons, or failed at one of four stages: code that wants to leak can choose among these, which gives away a little over three yes-or-no answers per run. That is why every run counts, also a failed one, and why a paper gets at most 12 runs. A copy of a case under a new name starts its count again at zero, although its reports are compared with those of all other papers, so look twice when a paper appears under two names. The paper ids will be fixed by the frozen paper list (a later part), and the release program will then refuse any id outside it.
- **How long a run or batch took.** The files in the outbox show only the day. The reports leave and the drive is locked on a whole step of `run_whole_minutes`. The number of steps can still say something: a little over five yes-or-no answers per run with steps of 5 minutes.
- **Traces on this PC.** Any program with administrator rights, Claude's included, can read the locked vault file (encrypted, but one can see which parts of it changed) and Windows' own statistics of how much each program worked. Code that wants to leak could send something that way. We have not tried it.
- **What a valid signature means.** It means the file was signed with the vault's key and has not changed since. It does not prove that the release program wrote it, or that the numbers are right.
- **You.** A pasted log, a photo of the screen, or the wrong window. The guard catches typical pastes only, and a blocked message can still be stored on this PC.
- **Traces in memory.** Windows can write parts of memory to its swap or hibernation file on `C:`. Turn on BitLocker for `C:` as well if you can.

If you ever need more than this, the next step is a second Windows account that owns the vault, with your everyday account made a standard user.
