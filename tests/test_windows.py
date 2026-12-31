from pot.stats.windows import AFTER, BEFORE, GAP, IN_SAMPLE, POST_PUB, window_labels


def test_boundaries_follow_calendar_years():
    months = [196412, 196501, 197512, 197601, 197612, 197701, 202512, 202601]
    labels = window_labels(months, sample_start_year=1965, sample_end_year=1975, publication_year=1976, data_end=202512)
    assert labels.tolist() == [BEFORE, IN_SAMPLE, IN_SAMPLE, GAP, GAP, POST_PUB, POST_PUB, AFTER]


def test_no_gap_when_the_sample_ends_in_the_publication_year():
    labels = window_labels([199012, 199101], sample_start_year=1970, sample_end_year=1990, publication_year=1990, data_end=202512)
    assert labels.tolist() == [IN_SAMPLE, POST_PUB]


def test_data_end_cuts_off_mid_year():
    labels = window_labels([202506, 202507], sample_start_year=1970, sample_end_year=1990, publication_year=1992, data_end=202506)
    assert labels.tolist() == [POST_PUB, AFTER]
