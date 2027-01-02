"""Lucca and Moench, the pre-FOMC announcement drift: the version with daily closes (R7). The rule R6, which needs
prices within the day, is not built.

days_to_event of pot.market.api is not used: it moves an event on a closed day to the next trading day, which would
break R8 and R5.
"""

import pandas as pd

# R5: the one date that is dropped by name.
DROPPED = "1996-03-26"


def compute_weights(data):
    calendar = data.calendar
    # R2, R3: the asset is mkt, already in excess of the riskless rate. Only dates are read, never its values.
    # R8: 0, not empty, on every date on which nothing below sets a 1.
    weights = pd.Series(0.0, index=calendar)
    # R4: the scheduled meetings only, one statement day each. R9: no date is restricted.
    for statement_day, known_from in data.events("fomc").itertuples(index=False):
        # R5: the dropped meeting. R8: a day on which the market is closed gives nothing and is not moved.
        if statement_day == pd.Timestamp(DROPPED) or statement_day not in calendar:
            continue
        row = calendar.get_loc(statement_day)
        # R8: the first date of the data has no day t before it.
        if row == 0:
            continue
        # R1, R7: day t is the trading day before the statement day; its weight earns close t to close t+1.
        day_t = calendar[row - 1]
        # R4: known at the close of day t, a meeting made known on day t itself included.
        if known_from <= day_t:
            weights[day_t] = 1.0  # R8: 1 and never more, also for a day listed twice
    return weights
