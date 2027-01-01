def compute_signal(data):
    now = data.accounts("at")
    before = data.accounts("at", months_ago=12)
    return (now / before - 1).where(before > 0)
