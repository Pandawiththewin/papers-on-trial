# Deviations from the frozen rules

Every change to a frozen file after the freeze is written down here (design, section 13). Small calibrations between version 1.0 and version 1.1 are the one exception: the newer frozen file in `protocol/` names them.

Rules for entries:

- Entries are only ever added, at the end. An entry is never edited or removed, not even to correct it: a correction is a new entry.
- Entries are numbered 1, 2, 3 and so on, and each has a date.
- An entry names every file it is about, by its full path in this repository.
- It says what changed, why, and whether any sealed run existed before the change. A rule change after a sealed run becomes a new version, shown beside the original headline.
- An entry covers the files as they are when it is recorded. If a file changes again, that needs a new entry.

An entry has this form, with every line filled in:

    ## 1. A short title
    - Date: year-month-day
    - Files: `protocol/some_rules.yaml`, `pot/stats/some_code.py`
    - What changed: the old rule and the new one.
    - Why: the reason, and what had been seen when it was decided.
    - Sealed run before this: no (or: yes, and which papers)

After adding an entry, run `python -m pot verify-protocol --record` and commit the record it writes, `protocol/deviations_record.yaml`, together with the entry and the change. The text above the first entry is fixed at the freeze too.
