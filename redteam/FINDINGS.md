# Red-team of "the wall" — findings

Independent review, made-up data only. The launcher's real mode was never run
(no `-DryRun` omitted, no drive mounted/unlocked/locked). All probing ran against
the engine in this worktree (`import pot` pinned to the worktree by
`redteam/conftest.py`; the only diffs vs `main` are under `docs/` and
`protocol/lists/`, so the wall code under test is byte-identical to `main`).

**All three findings are fixed** (the lines marked "Fixed" below). The demonstrations
that stood beside this file are gone; regression tests under `tests/` assert the fixed
behaviour. The text below is otherwise the reviewer's, written before the fixes.

## Summary judgement

The wall is strong. I could not get a single made-up "licensed" value out through
a report, an error/refusal path, a file name/time, the console, the outbox, or the
repository, in any success, refusal, crash, batch, or hostile-file case I tried.
The closed schema and the outside reader are airtight; the signature/fetch path
rejects every malformed or foreign-key file; the separation test reliably catches
cross-stock signals; the differencing rule is internally consistent with its
"recover a stock to a percentage point" goal. The residual risks the design already
documents (determined in-process code; the self-held / self-moving single stock;
the few-bits-per-run end/length channels) remain the real exposure and are not
closed by code — they need the separate restricted Windows account.

What I found is three low-severity issues: one honest-code **false refusal**, one
schema **hardening gap** (not currently reachable), and one release-time **scan
coupling** that can wedge the pipeline without any leak. None blocks a drill on
made-up data. None, on its own, leaks a licensed value.

---

## 1. Confirmed findings (most serious first)

### F1 — Separation test falsely refuses an honest signal when the panel can't be halved
- **Fixed in 0d0e6a0:** checked when the file is loaded, before any paper code runs, and reported as the input problem
  `CannotBeHalved`; trouble while drawing halves later keeps that word. Tests: `test_a_file_that_cannot_be_split_is_an_input_problem`,
  `test_trouble_while_drawing_the_halves_is_never_the_papers_fault` (`tests/test_vault_run.py`).
- **Goal:** 2 (and a false refusal). Not a leak.
- **What happens:** `pot.battery.separate._draw` requires *both* random halves to
  reach the panel's first and last month. If an endpoint month holds a single
  stock (or the panel has <4 stocks, or no split spans both endpoints), `_draw`
  raises `ValueError` after 1000 tries. In the vault, `pot.vault.run._check_separate`
  does **not** wrap the `half_panels` generator in its `try/except` (only the
  `_run_signal`/`count_moved` body is wrapped), so the error propagates to
  `run_vault`, where the current stage is still `"lookahead"` (a LATE stage) →
  the run is reported as `error` / `error_class="failed_after_paper_code"`,
  `stage="lookahead"`.
- **Effect:** an honest, strictly per-stock paper (e.g. plain momentum) is failed,
  releases nothing, spends one of its 12 runs, and is told "failed after paper
  code" at "lookahead" — a misleading label (it is neither the paper's code nor a
  look-ahead problem). No value leaks.
- **Runs needed / honest-trigger:** one; yes, honest code triggers it. Trigger is an
  unusual-but-legal data shape. Dense CRSP won't hit it; a sparse/niche universe or
  an oddly bounded download (one stock alive in the first or last month) will.
- **Test:** `redteam/test_separation_halving_false_refusal.py` (passes on a normal
  panel; raises on the single-stock-endpoint panel). Vault-level outcome confirmed
  separately: exit 11, `{"stage":"lookahead","error_class":"failed_after_paper_code"}`,
  0 leaks.
- **Smallest fix:** treat "cannot be halved" as *not-applicable / skip* for an
  otherwise honest per-stock signal rather than a failure — e.g. draw halves that
  need only span the months each stock actually covers, or require endpoint-spanning
  only where feasible — and wrap the `half_panels` iteration in `_check_separate`'s
  `except` so a harness-side `ValueError` can never be mislabelled
  `failed_after_paper_code`.

### F2 — Closed schema accepts negative zero (`-0.0`)
- **Fixed in a225fee:** the schema refuses it for every number. Test:
  `test_a_negative_zero_is_refused_wherever_a_number_is_allowed` (`tests/test_vault_report.py`).
- **Goal:** 1 (defense-in-depth). **Not currently reachable** — reported as hardening.
- **What happens:** `pot.vault.report._number` accepts `-0.0` (`round(-0.0,4)==-0.0`,
  `abs(-0.0)<=limit`), so `to_bytes` emits the distinct token `-0.0` and `from_bytes`
  round-trips it. `-0.0` vs `0.0` is a 1-bit (sign) channel visible in the JSON.
- **Why it is not a leak today:** every released number is normalised with `+ 0.0`
  upstream in `pot.vault.release` (`_rounded`, and the series' `.round(4) + 0.0`),
  which collapses `-0.0`→`0.0` before the schema sees it. The gate closes the bit;
  the schema does not.
- **Why it still matters:** the schema is the stated "only shape in which anything
  leaves", and `pot fetch` re-runs it *outside* the vault. Any future field or code
  path that reaches the schema without the `+ 0.0` normalisation would leak the sign
  bit unnoticed.
- **Runs needed / honest-trigger:** n/a (not reachable now).
- **Test:** `redteam/test_schema_accepts_negative_zero.py`.
- **Smallest fix:** in `_number`, also reject negative zero
  (`math.copysign(1.0, value) > 0 or value != 0.0`), matching the gate's normalisation.

### F3 — Release-time repo scan couples every release to the whole repository
- **Fixed in d01648e:** the repository is also scanned before the first run, and a finding stops the session there (exit code 14)
  before a run is counted. The scan at the end still covers everything; what it finds is new. Tests:
  `test_a_finding_that_was_there_before_stops_the_session_before_a_run_is_spent` (`tests/test_vault_run.py`),
  `test_a_finding_in_the_repository_stops_it_before_a_run_is_spent` (`tests/test_launcher.py`).
- **Goal:** 4-adjacent (robustness / availability). Not a leak.
- **What happens:** `pot.vault.run._send` ends with `scan_tree(repository, marks)`.
  On a real (non-drill) vault `_marks(vault)` is `None`, so the generic content
  rules (printed-table, cusips, identifier-header rows, data-file) run over the
  **entire public repository**. Any single hit → `_send` returns `EXIT_SCAN_FINDING`
  (12) → launcher prints "STOP: the scanner found something … Do not start Claude"
  and **no report leaves**, even though nothing licensed is involved.
- **Effect:** release availability is tied to the cleanliness of the whole, growing
  repo (docs, the `protocol/lists/*.csv` paper lists, future fixtures). One pasted
  pandas repr footer in a markdown note, or three check-digit-valid CUSIP-looking
  tokens in a data note, wedges the pipeline for the owner mid-run. (Repo is clean
  today; CI runs `pot scan .`.)
- **Runs needed / honest-trigger:** one; triggered by an ordinary commit, not by a
  paper.
- **Test:** `redteam/test_send_repo_scan_fragility.py` (a benign `[ N rows x M columns ]`
  note yields a `printed-table` finding).
- **Smallest fix:** scope the release-time scan to what the run produced (the outbox
  files it just wrote + `results/released/`); leave repo-wide cleanliness to CI.

---

## 2. False refusals (honest patterns/shapes wrongly refused)

- **F1 above** is the main one: a single stock in the panel's first/last month (or
  <4 stocks, or no endpoint-spanning split) fails the separation helper for any
  honest signal.
- Not a new bug, but worth the owner's eye: two *honest* papers whose sealed series
  differ in only a few stocks in a single month, or mostly by one large company, are
  refused `differencing` (the design already flags this). The separation rule also
  permanently blocks any honest paper that genuinely needs a cross-sectional step
  (industry average, cross-sectional rank) until the engine supports it — by design,
  but it will refuse real papers.

## 3. Suspicions I could not prove (and what I could not test within the limits)

- **`differencing._together_expose` for 3+ releases.** I confirmed the pairwise path
  and simple triples catch single-stock exposure, and that `min_recovery_error=0.01`
  makes "readable" equivalent to "recoverable to ~1%", so the single-release and
  pairwise bounds are consistent with the stated 1-percentage-point goal. I did **not**
  exhaustively search the eigenvalue/`max_combined_share`/`combined_share_gain` logic
  for a numerically crafted mix that isolates a stock >95% yet slips the thresholds.
  Unproven; worth a dedicated numeric fuzz.
- **Documented residuals not widened.** The self-held value-weighted stock (~25% of a
  side), the self-moving stock (~¼ bit/month), and the run-end (~3 bits) / run-length
  (~5 bits) channels are real and acknowledged; I did not try to amplify them. On
  feasible numbers of papers they do not reach "one stock to a percentage point."
- **Launcher/guard live behaviour.** Read and reasoned only (no `-DryRun` omission, no
  install). The process-name detection (`Test-ClaudeRunning` matching `claude`) and
  the guard's text matching are the known soft spots; a Claude process with no
  "claude" in name/path/command line, and guard-evading spellings such as `\\.\V:\`,
  are plausible bypasses I could not exercise safely. These are explicitly accepted
  residuals (the locked drive is the boundary).
- **Windows filesystem exotica at scale.** I reasoned through symlink/junction/ADS/
  reserved-name/case-insensitive paths for the child hook (blocked via
  `realpath`+`normcase`) and the git export (count + `export-ignore/subst` scan), and
  found them handled, but did not run a live filesystem fuzz of the hook on this host.

## 4. What I attacked that held (one line each)

- Report closed schema: NaN/inf/1e308/denormal/out-of-range/over-precise numbers all rejected.
- Outside reader `from_bytes`: trailing space, `\uXXXX` escapes, exponent/`+`/leading-zero numbers, `1.0` for an int field, CRLF, and duplicate keys all rejected (exact-bytes round trip).
- `fetch` vs hostile outbox: rogue-key signature, a `.sig` for another file, oversize (>1 MB), and a paper with no case — all rejected; only the legitimate report copied, nothing written outside `results/released/`.
- Error/refusal paths: pandas/KeyError messages quoting values never leave; late stages collapse to `failed_after_paper_code`+stage; the schema re-validates before any bytes leave (a non-conforming sanitised field → nothing leaves).
- Separation detection: cross-sectional signals (`axis=1` mean-subtract, cross-sectional rank) caught 6/6; honest per-stock ops (rolling mean/std, ewm, pct_change, cumsum, time-demean, time-zscore, time-rank, log-momentum) pass with exact equality.
- Released reports do not trip the scanner's generic rules (JSON `indent=1` keeps each value on its own line; returns rounded to 4 dp drop the canary digits).
- Sample-end boundary: no end-gap false refusal — the portfolio is labelled by its return month, which reaches the cut month.
- Child hook: reads outside the allowed folders, and symlink/ADS escapes, are blocked (`realpath` resolves the target before the inside-check); `ctypes`/`subprocess`/`sqlite3`/`mmap`/`winreg` and the four native file/connection modules are blocked.
- Launcher export: `export-ignore`/`export-subst` caught by file-count + `.gitattributes` content scan; a stray top-level `.py`/`.pyc`/`.pyd`/`.so` or package makes the release program refuse to import; the lock file covers all of `pot/` and `protocol/`.
- Batch / cross-paper ledger: within a batch, run *n* sees run *n-1*'s ledger entry (differencing across the session works); every run (incl. refused/failed) is recorded before anything else, so `max_runs_per_paper` cannot be undercounted; source state is re-hashed between batch runs.

## 5. Overall judgement

Safe to take to the owner's drill on made-up data: yes. Across success, refusal,
crash, batch and hostile-file paths I found no route for a marked value to reach the
outbox, the repository, a file name/time, or the console, and the one honest-code
false refusal (F1) fails closed with no leak. Before any licensed file goes behind
the wall, fix F1 (so honest sparse-endpoint papers are not silently failed and
mislabelled) and F3 (so an unrelated repo file cannot wedge releases), and harden F2
for defense-in-depth. But the decisive item is unchanged from the design's own notes:
the in-process hook is a net, not a wall — a determined signal file can still encode a
little per run and, with value weights, trace one self-selected large stock. If that
matters for the real licence, run the paper's code under the separate restricted
Windows account before the first sealed run; code review of each `signal.py` remains
the primary defence the wall cannot provide.
