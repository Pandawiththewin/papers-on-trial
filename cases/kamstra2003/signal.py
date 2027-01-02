"""Swedish or Australian stocks by the season, from the calendar alone (rules of spec.yaml)."""

import pandas as pd

from pot.market.api import month_of_year

# R2, R4: the rows (month t, deciding month t+1) that hold Sweden. The moves are made at the month ends
# nearest to the equinoxes, the end of September and the end of March.
NORTH_ROWS = (9, 10, 11, 12, 1, 2)


def compute_weights(data):
    # R5: only the calendar is used, so every row has a weight, from the first to the last.
    month = month_of_year(data)  # R4: the row's own month, not the next one
    north = month.isin(NORTH_ROWS).astype(float)  # R2, R4
    # R1: two markets. R3: all of the money in one of them, no cash, borrowing or short position.
    # R6 (the 50/50 comparison) is carried out by the engine, from benchmark and judged in spec.yaml.
    return pd.DataFrame({"country_Sweden": north, "country_Austrlia": 1.0 - north})
