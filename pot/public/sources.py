"""The registry of sources: where each public file is, its terms, its layout, and the parser that reads it."""

from collections.abc import Callable
from dataclasses import dataclass

from pot.public import events, french, goyal
from pot.public.layout import Section

FRENCH = "https://mba.tuck.dartmouth.edu/pages/faculty/ken.french/"
FRENCH_TERMS = "no redistribution of the data in any form; free to download and use"
GOYAL_PAGE = "https://sites.google.com/view/agoyal145"
GOYAL_TERMS = "no terms stated on the page; treated as not to be passed on"
SHEETS = "https://docs.google.com/spreadsheets/d/"
GOVERNMENT_TERMS = "a US government page, taken to be in the public domain; its terms were not read"
FED = "https://www.federalreserve.gov/monetarypolicy/"
BLS = "https://www.bls.gov/schedule/"


@dataclass(frozen=True)
class Source:
    name: str
    title: str
    files: tuple[tuple[str, str], ...]  # the name each file is kept under, and its address
    terms: str
    page: str  # the page that describes the file and its terms
    layout: str
    parse: Callable[[dict[str, bytes]], dict[str, Section]] | None  # None: no parser yet
    missing: str = ""  # what this source does not give, in words


def _french(name: str, title: str, file: str, layout: str, parse, page: str = "data_library.html", missing: str = "") -> Source:
    return Source(name, title, ((file, f"{FRENCH}ftp/{file}"),), FRENCH_TERMS, FRENCH + page, layout, parse, missing)


def _goyal(name: str, title: str, key: str) -> Source:
    address = f"{SHEETS}{key}/export?format=xlsx"
    layout = "Excel workbook; sheets whose first column is yyyymm or yyyyq; decimals"
    return Source(name, title, ((f"{name}.xlsx", address),), GOYAL_TERMS, GOYAL_PAGE, layout, goyal.predictors)


_PORTFOLIOS = "zip with one comma-separated file; several tables; percent; -99.99 is missing"
_ALL = (
    _french("french_monthly", "Ken French: monthly market factor and bill rate", "F-F_Research_Data_Factors_CSV.zip",
            "zip with one comma-separated file; monthly, then annual; percent", french.factors("monthly")),
    _french("french_daily", "Ken French: daily market factor and bill rate", "F-F_Research_Data_Factors_daily_CSV.zip",
            "zip with one comma-separated file; daily; percent", french.factors("daily")),
    _french("french_momentum_monthly", "Ken French: ten momentum portfolios, monthly", "10_Portfolios_Prior_12_2_CSV.zip",
            _PORTFOLIOS, french.portfolios("monthly", 10)),
    _french("french_momentum_daily", "Ken French: ten momentum portfolios, daily", "10_Portfolios_Prior_12_2_Daily_CSV.zip",
            _PORTFOLIOS, french.portfolios("daily", 10), missing="the daily portfolios are formed again every day, the monthly ones every month"),
    _french("french_industries_30", "Ken French: 30 industry portfolios, monthly", "30_Industry_Portfolios_CSV.zip",
            _PORTFOLIOS, french.portfolios("monthly", 30)),
    _french("french_industries_38", "Ken French: 38 industry portfolios, monthly", "38_Industry_Portfolios_CSV.zip",
            _PORTFOLIOS, french.portfolios("monthly", 38)),
    _french("french_industries_49", "Ken French: 49 industry portfolios, monthly", "49_Industry_Portfolios_CSV.zip",
            _PORTFOLIOS, french.portfolios("monthly", 49)),
    _french("french_countries", "Ken French: stock markets of single countries, monthly, in dollars", "F-F_International_Countries.zip",
            "zip with one text file per country; columns set apart by blanks; percent", french.countries,
            "Data_Library/int_country_port_formed.html"),
    _french("french_developed_daily", "Ken French: daily market factor of the developed countries", "Developed_3_Factors_Daily_CSV.zip",
            "zip with one comma-separated file; daily; percent", french.factors("daily"),
            "Data_Library/f-f_3developed.html", "starts in July 1990"),
    _french("french_book_to_market", "Ken French: 25 portfolios by size and book-to-market, monthly", "25_Portfolios_5x5_CSV.zip",
            _PORTFOLIOS, french.book_to_market, missing="which of its tables of ratios a case needs is not settled, so no series rests on it yet"),
    _goyal("goyal", "Amit Goyal: predictors of Goyal and Welch (2008), updated", "1qwpl2R_DNujpU5YUkk8lacP1tTeMb9iJ"),
    _goyal("goyal_all", "Amit Goyal: all predictors, with the oil price change", "17mw_IpaiLFDrGnrPRQ2o1ugV5nJsZuD1"),
    Source("shiller", "Robert Shiller: prices, dividends and earnings", (), "no terms stated on the page",
           "https://shillerdata.com", "old binary Excel file", None,
           "no parser: the format needs a reader the project does not have, and the file's address changes. Goyal's file holds the same kind of series"),
    Source("fed_meetings", "Federal Reserve: meeting dates of the Open Market Committee",
           (*((f"fomchistorical{year}.htm", f"{FED}fomchistorical{year}.htm") for year in range(events.FIRST_YEAR, events.LAST_OLD_YEAR + 1)),
            (events.CALENDAR, FED + events.CALENDAR)),
           GOVERNMENT_TERMS, FED + "fomc_historical_year.htm", "web pages; one heading or one row per meeting", events.meetings,
           "no meetings before 1978; the day a schedule was announced is not given; the pages before 1981 do not say which meetings were called at short notice"),
    Source("bls_releases", "Bureau of Labor Statistics: release days of jobs, consumer prices and producer prices",
           tuple((f"schedule{year}.htm", f"{BLS}{year}/home.htm") for year in range(2000, 2027)),
           GOVERNMENT_TERMS, "https://www.bls.gov/bls/archived_sched.htm", "web pages; one table row per release", events.releases,
           "the site refuses programs (error 403 on 2027-01-01), so nothing could be downloaded; the years before 2000 stand in a PDF file that is not read"),
)  # fmt: skip
SOURCES = {source.name: source for source in _ALL}
