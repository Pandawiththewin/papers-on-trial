"""Dated events: the Federal Reserve's meetings, the Bureau of Labor Statistics' releases and the phases of the moon.

An event list has the columns date and known_from, the day from which a trader could have known the date.
"""

import math
import re
from datetime import date, datetime, timedelta
from html.parser import HTMLParser

import pandas as pd

from pot.public.layout import LayoutError, Section

MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december")
MONTH = r"[A-Za-z]{3,9}\.?"
# "January 29-30", "January 31-February 1", "April/May 30-1" and "Jan/Feb 31-1", each with an optional remark in brackets.
DAYS = rf"(?P<month>{MONTH})(?:/(?P<month2>{MONTH}))? (?P<day>[0-9]{{1,2}})(?:-(?:(?P<month3>{MONTH}) )?(?P<day2>[0-9]{{1,2}}))?"
MEETING = re.compile(rf"{DAYS}\*?(?: ?\((?P<remark>[^)]*)\))?,? ?(?P<what>Meetings?|Conference Calls?)? ?-? (?P<year>[0-9]{{4}})")
ENDS_WITH_A_YEAR = re.compile(r".*[0-9].* - [0-9]{4}")
FIRST_YEAR, LAST_OLD_YEAR = 1978, 2020  # the pages by year; later years stand on the page of the calendar
CALENDAR = "fomccalendars.htm"
MEETINGS_A_YEAR = (4, 16)


def _month(name: str) -> int:
    hits = [number for number, month in enumerate(MONTHS, start=1) if month.startswith(name.lower().rstrip("."))]
    if len(hits) != 1:
        raise LayoutError("a month's name is not known")
    return hits[0]


def _last_day(found: re.Match, year: int) -> date:
    """The day a meeting ends, which is the day its decision is out."""
    month = _month(found["month3"] or found["month2"] or found["month"])
    day = int(found["day2"] or found["day"])
    if found["day2"] and not (found["month2"] or found["month3"]) and day <= int(found["day"]):
        raise LayoutError("a meeting ends before it starts")
    try:
        return date(year, month, day)
    except ValueError:
        raise LayoutError("a meeting is on a day that does not exist") from None


class _Texts(HTMLParser):
    """The text of every heading, and of every element of some classes."""

    def __init__(self, classes: tuple[str, ...]):
        super().__init__()
        self.classes, self.open, self.found = classes, [], []

    def handle_starttag(self, tag, attrs):
        names = (dict(attrs).get("class") or "").split()
        label = next((name for name in self.classes if name in names), "heading" if re.fullmatch("h[1-6]", tag) else None)
        if label:
            self.open.append((tag, label, []))

    def handle_data(self, data):
        for _, _, parts in self.open[-1:]:
            parts.append(data)

    def handle_endtag(self, tag):
        if self.open and self.open[-1][0] == tag:
            _, label, parts = self.open.pop()
            text = " ".join("".join(parts).replace("\u2013", "-").split())
            if text:
                self.found.append((label, text))


def _texts(data: bytes, *classes: str) -> list[tuple[str, str]]:
    reader = _Texts(classes)
    reader.feed(data.decode("utf-8", "replace"))
    return reader.found


def _kind(found: re.Match, what: str | None) -> str | None:
    """scheduled, unscheduled, or None for what was no meeting: a call, a vote by letter, a meeting called off."""
    remark = (found["remark"] or "").lower()
    if (what or "").lower().startswith("conference") or "vote" in remark or "cancel" in remark:
        return None
    if remark and "unscheduled" not in remark:
        raise LayoutError("a meeting carries a remark that is not known")
    return "unscheduled" if remark else "scheduled"


def _old_page(data: bytes, year: int) -> list[tuple[date, str | None]]:
    rows = []
    for label, text in _texts(data):
        if re.fullmatch(r".*Conference Calls? - [0-9]{4}", text):
            continue  # not a meeting; some headings list many days
        found = MEETING.fullmatch(text)
        if found and int(found["year"]) == year:
            kind = _kind(found, found["what"])
            rows.append((_last_day(found, year), kind))
        elif ENDS_WITH_A_YEAR.fullmatch(text):
            raise LayoutError(f"{year}: a heading looks like a meeting and cannot be read")
    return rows


def _calendar_page(data: bytes) -> list[tuple[date, str | None]]:
    rows, year, month = [], None, None
    for label, text in _texts(data, "fomc-meeting__month", "fomc-meeting__date"):
        if label == "heading" and (found := re.fullmatch(r"([0-9]{4}) FOMC Meetings", text)):
            year = int(found[1])
        elif label == "fomc-meeting__month":
            month = text
        elif label == "fomc-meeting__date":
            if year is None or month is None:
                raise LayoutError("calendar: a date stands without its year or month")
            found = MEETING.fullmatch(f"{month} {text} {year}")
            if not found:
                raise LayoutError(f"calendar of {year}: a date cannot be read")
            rows.append((_last_day(found, year), _kind(found, None)))
            month = None
    if not rows:
        raise LayoutError("calendar: no meeting was found")
    return rows


def _joined(days: list[date]) -> list[date]:
    """Meetings on neighbouring days are one, dated on its last day."""
    days = sorted(set(days))
    return [day for day, after in zip(days, [*days[1:], date.max]) if (after - day).days > 1]


def known_list(dates: list[date], planned_from: int = 0) -> pd.DataFrame:
    """Events whose dates were published ahead. Each counts as known from the first day of its year.

    The sources do not say when a date was published, and both offices fix a year's dates before the year
    starts. Before planned_from nothing was published ahead, so an event is known on its day only.
    """
    dates = sorted(set(dates))
    known = [date(day.year, 1, 1) if day.year >= planned_from else day for day in dates]
    return pd.DataFrame({"date": pd.to_datetime(dates), "known_from": pd.to_datetime(known)})


def _section(name: str, rows: pd.DataFrame) -> Section:
    return Section(name, rows.set_index("date", drop=False).rename_axis(None))


def meetings(files: dict[str, bytes]) -> dict[str, Section]:
    """Scheduled meetings, and those held at short notice. Each is dated on its last day."""
    rows = []
    for name, data in files.items():
        found = _calendar_page(data) if name == CALENDAR else _old_page(data, int(re.search(r"[0-9]{4}", name)[0]))
        rows += found
        for year in {day.year for day, _ in found} or {name}:
            count = sum(day.year == year and kind == "scheduled" for day, kind in found)
            if not MEETINGS_A_YEAR[0] <= count <= MEETINGS_A_YEAR[1]:
                raise LayoutError(f"{year}: {count} scheduled meetings")
    years = {day.year for day, _ in rows}
    if years != set(range(min(years), max(years) + 1)):
        raise LayoutError("a year has no meetings")
    scheduled = _joined([day for day, kind in rows if kind == "scheduled"])
    sudden = sorted({day for day, kind in rows if kind == "unscheduled"})
    short = pd.DataFrame({"date": pd.to_datetime(sudden), "known_from": pd.to_datetime(sudden)})
    return {"scheduled": _section("scheduled meetings", known_list(scheduled)), "unscheduled": _section("meetings at short notice", short)}


# ---- the Bureau of Labor Statistics ----

RELEASES = {"Employment Situation": "jobs", "Consumer Price Index": "cpi", "Producer Price Index": "ppi"}
RELEASE = re.compile(rf"({'|'.join(RELEASES)})(?: \(.*\))? for (?:{'|'.join(MONTHS)}) [0-9]{{4}}.*", re.IGNORECASE)
PLANNED_FROM = 1961  # the office's own file of old dates: from this year on the dates were published ahead


class _Rows(HTMLParser):
    """The cells of every row of every table."""

    def __init__(self):
        super().__init__()
        self.rows, self.cell = [], None

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.rows.append([])
        elif tag in ("td", "th") and self.rows:
            self.rows[-1].append("")
            self.cell = True

    def handle_data(self, data):
        if self.cell:
            self.rows[-1][-1] += f"{data} "

    def handle_endtag(self, tag):
        if tag in ("td", "th"):
            self.cell = None


def releases(files: dict[str, bytes]) -> dict[str, Section]:
    """The release days of the three reports, from the office's schedule of each year."""
    found = {name: [] for name in RELEASES.values()}
    for name, data in files.items():
        year, reader, counts = int(re.search(r"[0-9]{4}", name)[0]), _Rows(), dict.fromkeys(RELEASES.values(), 0)
        reader.feed(data.decode("utf-8", "replace"))
        for cells in reader.rows:
            cells = [" ".join(cell.split()) for cell in cells]
            hit = RELEASE.fullmatch(cells[-1]) if len(cells) >= 2 else None
            if not hit:
                continue
            try:
                day = datetime.strptime(cells[0], "%A, %B %d, %Y")
            except ValueError:
                raise LayoutError(f"{year}: a release day is not written weekday, month, day, year") from None
            if day.strftime("%A") != cells[0].split(",")[0] or day.year != year:
                raise LayoutError(f"{year}: a release day does not fit its weekday or its year")
            key = next(short for long, short in RELEASES.items() if long.lower() == hit[1].lower())
            found[key].append(day.date())
            counts[key] += 1
        if not all(10 <= count <= 14 for count in counts.values()):
            raise LayoutError(f"{year}: not about twelve releases of each report")
    return {key: _section(f"{key} releases", known_list(days, PLANNED_FROM)) for key, days in found.items()}


# ---- the moon ----

NEW, FULL = 0.0, 0.5
# The largest terms of the standard series for the moon's phases (J. Meeus, Astronomical Algorithms, chapter 49).
# Each row: size in days for a new and for a full moon, then how often the sun's anomaly, the moon's anomaly and the
# moon's distance from its node enter, and the power of the earth's orbit factor.
TERMS = (
    (-0.40720, -0.40614, 0, 1, 0, 0), (0.17241, 0.17302, 1, 0, 0, 1), (0.01608, 0.01614, 0, 2, 0, 0),
    (0.01039, 0.01043, 0, 0, 2, 0), (0.00739, 0.00734, -1, 1, 0, 1), (-0.00514, -0.00515, 1, 1, 0, 1),
    (0.00208, 0.00209, 2, 0, 0, 2), (-0.00111, -0.00111, 0, 1, -2, 0), (-0.00057, -0.00057, 0, 1, 2, 0),
    (0.00056, 0.00056, 1, 2, 0, 1), (-0.00042, -0.00042, 0, 3, 0, 0), (0.00042, 0.00042, 1, 0, 2, 1),
    (0.00038, 0.00038, 1, 0, -2, 1), (-0.00024, -0.00024, -1, 2, 0, 1),
)  # fmt: skip
CLOCK_DRIFT = timedelta(seconds=60)  # between the even time of the series and the clocks, 1970 to 2030, within half a minute


def moon_time(number: int, phase: float) -> datetime:
    """The moment, in universal time, of the new or full moon with this number. New moon 0 was on 6 January 2000."""
    k = number + phase
    t = k / 1236.85
    day = 2451550.09766 + 29.530588861 * k + 0.00015437 * t**2
    sun = math.radians(2.5534 + 29.10535670 * k - 0.0000014 * t**2)
    moon = math.radians(201.5643 + 385.81693528 * k + 0.0107582 * t**2)
    node = math.radians(160.7108 + 390.67050284 * k - 0.0016118 * t**2)
    orbit = 1 - 0.002516 * t - 0.0000074 * t**2
    for new, full, a, b, c, power in TERMS:
        day += (new if phase == NEW else full) * orbit**power * math.sin(a * sun + b * moon + c * node)
    return datetime(2000, 1, 1, 12) + timedelta(days=day - 2451545.0) - CLOCK_DRIFT


def moons(phase: float, first_year: int = 1960, last_year: int = 2035) -> pd.DataFrame:
    """The days of a phase, in universal time. They can be computed centuries ahead, so each is known a year before."""
    first, last = (int((year - 2000) * 12.3685) for year in (first_year, last_year + 1))
    days = [moon_time(number, phase).date() for number in range(first - 1, last + 2)]
    dates = pd.DatetimeIndex([day for day in days if first_year <= day.year <= last_year])
    return pd.DataFrame({"date": dates, "known_from": dates - pd.Timedelta(days=366)})
