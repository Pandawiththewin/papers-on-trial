from pot.api import cumulative_return


def compute_signal(data):
    return cumulative_return(data, first_lag=11, last_lag=1)
