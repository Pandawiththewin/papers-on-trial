"""Calendar arithmetic on yyyymm integers such as 199912."""


def month_index(yyyymm: int) -> int:
    """Number of months since year 0, so consecutive months differ by one."""
    year, month = divmod(int(yyyymm), 100)
    if not 1 <= month <= 12:
        raise ValueError("month part of yyyymm must be 1..12")
    return year * 12 + (month - 1)


def from_index(index: int) -> int:
    year, month0 = divmod(int(index), 12)
    return year * 100 + month0 + 1


def add_months(yyyymm: int, n: int) -> int:
    return from_index(month_index(yyyymm) + n)


def month_range(first: int, last: int) -> list[int]:
    """Every month from first to last inclusive, with no gaps."""
    return [from_index(i) for i in range(month_index(first), month_index(last) + 1)]
