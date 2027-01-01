"""Sealed runs with trading costs, through the whole release program. Messages of failing asserts never hold a marked value."""

import dataclasses
import shutil

import pandas as pd
import pytest

from pot.costs.rules import load_cost_rules
from pot.costs.table import SpreadInputs, build_spread_table
from pot.data.contract import ContractError
from pot.synth.canary import new_marks, write_canary_vault
from pot.trial.runner import charge_costs, run_case_detail
from pot.vault import differencing, spreads
from pot.vault.fetch import COPIED, fetch, monthly_returns, verify_released
from pot.vault.inputs import load_crsp_monthly, load_daily_quotes, load_price_level, load_public_signals
from pot.vault.report import from_bytes
from pot.vault.run import EXIT_ERROR_REPORT, EXIT_NOTHING_LEFT, EXIT_REFUSED, EXIT_RELEASED, RunConfig, run_vault

RULES = dataclasses.replace(load_cost_rules(), quote_era_start=197501)  # as in the made-up setups, see vault_world.py
COST_FILES = ("crsp_daily.csv", "public_signals.csv", "price_level.csv")


def report_of(world, number=1):
    return from_bytes((world.outbox / f"r-20270203-{number:03d}.json").read_bytes())


def marked(world) -> int:
    """Marks outside the vault and in the reports that wait in it."""
    staged = [path.read_bytes().decode("latin-1") for path in world.vault.glob("work/*/staged/*")]
    return len(world.leaks()) + sum(world.marks.pattern().search(text) is not None for text in staged)


def test_a_sealed_run_tells_the_engines_costs(world_copy, tmp_path):
    world = world_copy("sealed", tmp_path)
    report = report_of(world)
    panel = load_crsp_monthly(world.vault)
    inputs = SpreadInputs(load_daily_quotes(world.vault, 197501), load_public_signals(world.vault), load_price_level(world.vault))
    table = build_spread_table(panel, inputs, RULES)
    run = run_case_detail("cases/toy_momentum", panel)
    monthly = charge_costs(run, panel, table, RULES).monthly.set_index("yyyymm")
    cost = (monthly["tc_long"] + monthly["tc_short"]).loc[196501:]
    assert [(block["first_month"], block["months"]) for block in report["costs"]["blocks"]] == [
        *((year * 100 + 1, 12) for year in range(1965, 1976)), (197601, 4)
    ]  # fmt: skip
    for block, (_, mine) in zip(report["costs"]["blocks"], cost.groupby(cost.index // 100)):
        assert abs(block["cost"] - mine.sum()) <= 0.00005 + 1e-12
    own = report["costs"]["windows"]["own"]
    assert abs(own["turnover_long"] - monthly.loc[196501:197512, "to_long"].mean()) <= 0.00005 + 1e-12
    assert report["costs"]["windows"]["gap"] is None and report["costs"]["windows"]["post"] is None
    assert all(report["costs"]["sources"][name] > 0 for name in ("quotes", "estimated", "filled"))
    assert marked(world) == 0
    # And the way out: fetched, checked again, and read for the judge.
    assert [outcome.status for outcome in fetch(world.outbox, world.repository)] == [COPIED]
    assert verify_released(world.repository) == []
    result = world.repository / "results" / "released" / "toy_momentum" / "result.json"
    net = monthly_returns(from_bytes(result.read_bytes())).set_index("yyyymm")["ret_ls"]
    assert abs(net.loc[:197512].mean() - monthly.loc[196501:197512, "ret_net"].mean()) < 0.00006


def test_a_check_run_needs_no_cost_files_and_says_nothing_about_costs(world_copy, tmp_path):
    world = world_copy("fresh", tmp_path)
    for name in COST_FILES:
        (world.vault / "raw" / name).unlink()
    assert world.run("check") == EXIT_RELEASED
    assert "costs" not in report_of(world)
    assert not (world.vault / "work" / "spreads").exists()


def rewrite(change):
    """change(table) edits a file as text and gives it back."""

    def apply(path):
        change(pd.read_csv(path, dtype=str, keep_default_na=False)).to_csv(path, index=False)

    return apply


def put(column, value):
    return rewrite(lambda table: table.assign(**{column: [*table[column][:-1], value]}))


BAD_INPUTS = {  # what is wrong: the file, how, and the function that the report names
    "no daily file": ("crsp_daily.csv", lambda path: path.unlink(), "raw_file"),
    "two daily files": ("crsp_daily.csv", lambda path: shutil.copy(path, f"{path}.gz"), "raw_file"),
    "no public signals": ("public_signals.csv", lambda path: path.unlink(), "raw_file"),
    "no price level": ("price_level.csv", lambda path: path.unlink(), "raw_file"),
    "a column is missing": ("public_signals.csv", rewrite(lambda table: table.drop(columns="RealizedVol")), "load_public_signals"),
    "a word among the quotes": ("crsp_daily.csv", put("DlyBid", "MARK"), "load_daily_quotes"),
    "a date in another style": ("crsp_daily.csv", put("DlyCalDt", "31/12/1975"), "load_daily_quotes"),
    "no date": ("crsp_daily.csv", put("DlyCalDt", ""), "load_daily_quotes"),
    "a word among the prices": ("price_level.csv", put("price_level", "MARK"), "load_price_level"),
    "a month twice": ("price_level.csv", put("yyyymm", "197001"), "load_price_level"),
    "the daily file stops early": ("crsp_daily.csv", rewrite(lambda t: t[t["DlyCalDt"] < "1976-01"]), "_check_quote_months"),
    "an unknown delisting flag": ("crsp_monthly.csv", put("MthDelFlg", "MARK"), "spread_table"),
    "an unknown flag in the daily file": ("crsp_daily.csv", put("DlyDelFlg", "MARK"), "_validate"),
    "percent instead of decimals": (
        "public_signals.csv", rewrite(lambda t: t.assign(BidAskSpread="9" + t["BidAskSpread"])), "check_decimal"),
    "a month without a price level": ("price_level.csv", rewrite(lambda table: table[table["yyyymm"] != "197001"]), "_deflator"),
}  # fmt: skip


@pytest.fixture(scope="module")
def bad_inputs(at_once, world_copy, tmp_path_factory):
    worlds = {name: world_copy("fresh", tmp_path_factory.mktemp("input")) for name in BAD_INPUTS}

    def work(name):
        world, (file, change, _) = worlds[name], BAD_INPUTS[name]
        path = world.vault / "raw" / file
        change(path)
        if path.exists():
            path.write_text(path.read_text(encoding="utf-8").replace("MARK", world.marks.tag), encoding="utf-8")
        return world, world.run("sealed")

    return at_once(work, worlds)


@pytest.mark.parametrize("name", BAD_INPUTS)
def test_a_bad_cost_file_is_found_before_the_papers_code_runs(bad_inputs, name):
    world, code = bad_inputs[name]
    assert code == EXIT_ERROR_REPORT
    error = report_of(world)["error"]
    assert (error["stage"], error["function"], error["child_exit"]) == ("load", BAD_INPUTS[name][2], "not_run")
    assert error["error_class"] in ("ContractError", "QuoteError", "ValueError")
    assert not (world.work() / "signal.log").exists()
    assert not list(world.vault.glob("work/spreads/*"))
    assert marked(world) == 0


def make_one_stock_dear(world) -> float:
    """Give a stock that is always listed a spread of a quarter of its price. Returns its number of shares: code can know it by that."""
    monthly = pd.read_csv(world.vault / "raw" / "crsp_monthly.csv", dtype=str)
    monthly = monthly[(monthly["ShareType"] == "NS") & (monthly["PrimaryExch"] == "N")]
    stock = monthly["PERMNO"].value_counts().index[0]
    path = world.vault / "raw" / "public_signals.csv"
    signals = pd.read_csv(path, dtype=str, keep_default_na=False)
    signals.loc[signals["permno"] == stock, "BidAskSpread"] = f"0.2500{world.marks.digits}"
    signals.to_csv(path, index=False)
    return float(monthly.loc[monthly["PERMNO"] == stock, "ShrOut"].iloc[0])


@pytest.fixture(scope="module")
def sealed_ends(at_once, world_copy, tmp_path_factory):
    """Ends of a sealed run other than a release."""
    worlds = {name: world_copy("fresh", tmp_path_factory.mktemp("end")) for name in ("one stock", "late error", "no key")}

    def work(name):
        world = worlds[name]
        if name == "one stock":
            world.set_spec("n_quantiles: 3", "n_quantiles: 5")
            world.set_signal(
                "x = data.wide('shrout').copy()\n    "
                f"target = (x - {make_one_stock_dear(world)!r}).abs() < 0.001\n    "
                "turn = [1e9 if month % 2 else -1e9 for month in range(len(x))]\n    "
                "return x.mask(target, x.mul(0.0).add(turn, axis=0))"
            )
        if name == "late error":
            world.set_signal("raise ValueError(data.wide('mthret').to_string())")
        if name == "no key":
            (world.vault / "gate" / "signing_key").unlink()
        return world, world.run("sealed")

    return at_once(work, worlds)


def test_one_stock_moved_from_side_to_side_is_refused(sealed_ends):
    """The attack: nothing else trades much, so a year's total cost is mostly that stock's spread. Its returns stay hidden."""
    world, code = sealed_ends["one stock"]
    assert code == EXIT_REFUSED
    report = report_of(world)
    assert report["refusal"] == "cost_concentrated"
    assert "costs" not in report and "series" not in report
    assert marked(world) == 0


def test_other_ends_of_a_sealed_run_leak_nothing(sealed_ends):
    world, code = sealed_ends["late error"]
    assert code == EXIT_ERROR_REPORT
    assert report_of(world)["error"] == {"stage": "signal", "error_class": "failed_after_paper_code"}
    assert marked(world) == 0
    world, code = sealed_ends["no key"]
    assert code == EXIT_NOTHING_LEFT
    assert not world.outbox.exists()
    assert marked(world) == 0


def test_a_sealed_run_is_compared_with_the_costs_of_earlier_ones(world_copy, tmp_path, monkeypatch):
    """The comparison itself is tested in test_vault_differencing.py: here, that its answer counts."""
    world = world_copy("sealed", tmp_path)
    world.add_paper("other_paper")
    world.set_signal("return data.wide('shrout')", paper="other_paper")
    seen = []

    def exposes(new, earlier, rules):
        seen.append((len(new.blocks), [len(release.blocks) for release in earlier]))
        return True

    monkeypatch.setattr(differencing, "costs_expose_a_stock", exposes)
    config = RunConfig(world.vault, world.source, "other_paper", "sealed", "r-20270203-002", "a" * 40, "b" * 64)
    assert run_vault(config) == EXIT_REFUSED
    assert from_bytes((world.work(2) / "staged" / "r-20270203-002.json").read_bytes())["refusal"] == "differencing"
    assert seen == [(12, [12])]


# --- The saved table ---------------------------------------------------------------------------------------------


@pytest.fixture(scope="module")
def small(tmp_path_factory):
    """A small vault, a source with the rules and one engine file, and the table built from them."""
    root = tmp_path_factory.mktemp("small")
    write_canary_vault(root / "vault", new_marks(), quotes_from=196401, n_stocks=40, n_months=24)
    (root / "source" / "pot").mkdir(parents=True)
    (root / "source" / "pot" / "engine.py").write_text("x = 1\n", encoding="utf-8")
    (root / "source" / "protocol").mkdir()
    (root / "source" / "protocol" / "cost_rules.yaml").write_text("version: draft\n", encoding="utf-8")
    return root


EARLY = dataclasses.replace(RULES, quote_era_start=196401)


def table_of(root):
    return spreads.spread_table(root / "vault", root / "source", load_crsp_monthly(root / "vault"), EARLY)


def saved(root):
    return sorted(path.name for path in (root / "vault" / "work" / "spreads").iterdir())


@pytest.fixture
def place(small, tmp_path):
    shutil.copytree(small, tmp_path, dirs_exist_ok=True)
    return tmp_path


def test_the_table_is_built_once_and_read_back_exactly(place, monkeypatch):
    built = table_of(place)
    assert set(built.source.stack().unique()) >= {"quotes", "estimated"}
    (name,) = saved(place)
    monkeypatch.setattr(spreads, "build_spread_table", None)
    again = table_of(place)
    pd.testing.assert_frame_equal(again.half, built.half, check_names=False)
    pd.testing.assert_frame_equal(again.source.fillna("-"), built.source.fillna("-"), check_names=False)
    assert saved(place) == [name]


@pytest.mark.parametrize("file", ["vault/raw/crsp_monthly.csv", *(f"vault/raw/{name}" for name in COST_FILES),
                                  "source/protocol/cost_rules.yaml", "source/pot/engine.py"])  # fmt: skip
def test_a_change_in_anything_it_came_from_builds_a_new_table(place, file):
    table_of(place)
    (name,) = saved(place)
    with open(place / file, "a", encoding="utf-8") as opened:
        opened.write("\n")
    table_of(place)
    (other,) = saved(place)  # the old one is gone
    assert other != name


def test_a_damaged_table_is_built_again(place):
    table = table_of(place)
    (name,) = saved(place)
    (place / "vault" / "work" / "spreads" / name).write_bytes(b"PK half a file")
    pd.testing.assert_frame_equal(table_of(place).half, table.half)


def test_a_daily_file_without_rows_is_fine_when_no_month_needs_quotes(place):
    path = place / "vault" / "raw" / "crsp_daily.csv"
    path.write_text(path.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    with pytest.raises(ContractError, match="no quotes at all in 12 months"):
        table_of(place)
    late = dataclasses.replace(EARLY, quote_era_start=200105)
    table = spreads.spread_table(place / "vault", place / "source", load_crsp_monthly(place / "vault"), late)
    assert "quotes" not in set(table.source.stack().unique())


def test_only_the_months_with_quotes_are_read_and_repeated_text_is_kept_once(place):
    daily = load_daily_quotes(place / "vault", 196407)
    assert list(daily.columns) == ["permno", "dlycaldt", "dlydelflg", "dlybid", "dlyask"]
    assert daily["dlycaldt"].min() == pd.Timestamp("1964-07-01")
    assert isinstance(daily["dlydelflg"].dtype, pd.CategoricalDtype)
