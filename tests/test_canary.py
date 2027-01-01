import pandas as pd
import pytest

from pot.data.contract import MONTHLY_COLUMNS
from pot.synth.canary import (
    CANARY_WORD,
    DAILY_FILE,
    PRICES_FILE,
    SIGNALS_FILE,
    canary_cost_tables,
    canary_table,
    marks_from_text,
    marks_to_text,
    new_marks,
    write_canary_vault,
)


def test_every_identifier_and_value_is_marked():
    marks = new_marks()
    table = canary_table(marks, n_stocks=30, n_months=24)
    for column in ("PERMNO", "MthRet", "MthRetx", "MthPrc", "MthVol", "Ticker", "CUSIP", "IssuerNm"):
        assert table[column].astype(str).str.contains(marks.pattern()).all(), column


def test_the_layout_is_the_real_one():
    table = canary_table(new_marks(), n_stocks=5, n_months=24)
    lower = {name.lower() for name in table.columns}
    assert set(MONTHLY_COLUMNS) - {"yyyymm"} <= lower
    assert "mthcaldt" in lower
    assert table["MthCalDt"].str.fullmatch(r"\d{4}-\d{2}-\d{2}").all()
    assert (pd.to_datetime(table["MthCalDt"]).dt.is_month_end).all()


def test_every_value_in_the_cost_files_is_marked_too():
    marks = new_marks()
    options = {"n_stocks": 30, "n_months": 24, "premium_sd": 0.02}
    tables = canary_cost_tables(marks, quotes_from=196406, **options)
    marked = {
        DAILY_FILE: ["PERMNO", "DlyPrc", "DlyBid", "DlyAsk", "Ticker"],
        SIGNALS_FILE: ["permno", "BidAskSpread", "RealizedVol", "IdioVol3F"],
        PRICES_FILE: ["price_level"],
    }
    assert set(tables) == set(marked)
    for name, columns in marked.items():
        for column in columns:
            text = tables[name][column].astype(str)
            assert text[text != ""].str.contains(marks.pattern()).all(), (name, column)
    stocks = set(canary_table(marks, **options)["PERMNO"])
    assert set(tables[DAILY_FILE]["PERMNO"]) <= stocks and set(tables[SIGNALS_FILE]["permno"]) <= stocks
    assert tables[DAILY_FILE]["DlyCalDt"].min() == "1964-06-01"
    # The made-up file ends before quotes are used: it is there and has no rows.
    assert len(canary_cost_tables(marks, **options)[DAILY_FILE]) == 0


def test_marks_are_fresh_each_time_and_can_be_saved():
    marks = new_marks()
    assert marks != new_marks()
    assert marks_from_text(marks_to_text(marks)) == marks
    with pytest.raises(ValueError):
        marks_from_text("a b c")


def test_a_canary_vault_never_overwrites_a_monthly_file(tmp_path):
    marks = new_marks()
    path = write_canary_vault(tmp_path, marks, n_stocks=5, n_months=24)
    assert CANARY_WORD in path.read_text(encoding="utf-8")
    with pytest.raises(FileExistsError):
        write_canary_vault(tmp_path, marks, n_stocks=5, n_months=24)
