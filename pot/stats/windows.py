"""Which window each month belongs to: the paper's own years, the gap, or after publication."""

import numpy as np

BEFORE = "before"
IN_SAMPLE = "in_sample"
GAP = "gap"
POST_PUB = "post_pub"
AFTER = "after"


def window_labels(months, sample_start_year: int, sample_end_year: int, publication_year: int, data_end: int) -> np.ndarray:
    """Label each yyyymm month by the calendar year in which its return is earned.

    in_sample: sample_start_year..sample_end_year. gap: after that, up to and
    including the publication year. post_pub: later years, through data_end.
    Months before the sample are "before"; months past data_end are "after".
    """
    months = np.asarray(months, dtype=np.int64)
    year = months // 100
    labels = np.full(len(months), POST_PUB, dtype=object)
    labels[year <= publication_year] = GAP
    labels[year <= sample_end_year] = IN_SAMPLE
    labels[year < sample_start_year] = BEFORE
    labels[months > data_end] = AFTER
    return labels
