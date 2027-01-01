def compute_signal(data):
    market_value = data.wide("mthprc") * data.wide("shrout") / 1000  # millions, as the income is
    return data.accounts("ibq") / market_value
