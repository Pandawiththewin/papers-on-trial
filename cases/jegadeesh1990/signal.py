def compute_signal(data):
    # R1, R3: the file's own monthly return, dividends included, as it stands.
    # R4, R5: the row of month t is the return of month t alone, with no shift.
    # R6: a stock has a signal wherever it has a return, and nothing is blanked.
    return data.wide("mthret")
