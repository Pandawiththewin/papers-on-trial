"""Command line: python -m pot <command>."""

import argparse
from pathlib import Path

from pot import site_data
from pot.battery.null_world import null_accounts
from pot.battery.run import BatteryReport, run_battery
from pot.costs.model import card_phrases
from pot.costs.rules import load_cost_rules
from pot.costs.table import SpreadInputs, build_spread_table
from pot.costs.turnover import cost_summary
from pot.market import commands as market_commands
from pot.market.real_commands import add_market_run_commands
from pot.market.together import is_market_path, market_problems
from pot.protocol.commands import add_commands as add_protocol_commands
from pot.public.commands import add_public_data_command
from pot.stats.params import load_params
from pot.stats.se import series_stats
from pot.stats.verdict import judge, label
from pot.stats.windows import IN_SAMPLE, POST_PUB
from pot.synth import accounts_effect
from pot.synth.daily import make_daily_quotes
from pot.synth.public_signals import make_price_level, make_public_signals
from pot.synth.world import make_world
from pot.trial.check_case import CaseCheck, FreezeError, check_case, freeze_case
from pot.trial.compare_readings import run_compare_readings
from pot.trial.judge import strategy_stats, window_stats
from pot.trial.kind import MARKET, case_kind
from pot.trial.runner import charge_costs, net_series, run_case, run_case_detail
from pot.trial.sensitivity import cost_sensitivity
from pot.trial.spec import load_spec
from pot.synth.canary import marks_from_text, new_marks, write_canary_vault
from pot.vault.fetch import fetch, released_problems
from pot.vault.scan import describe_line, scan_tree


def _stock_world(spec, seed: int, premium_sd: float, premium_until: int | None = None, **size):
    """A made-up panel, and the accounts for a case that declares some. The effect is then in what the accounts say."""
    if spec.accounts is None:
        return make_world(seed=seed, premium_sd=premium_sd, premium_until=premium_until, **size), None
    world = make_world(seed=seed, **size)
    accounts = null_accounts(world, seed, spec.accounts)
    return accounts_effect.plant_accounts_effect(world, accounts, premium_sd, premium_until), accounts


def _effect_lines(spec, premium_sd: float) -> list[str]:
    if spec.accounts is None:
        return []
    return [f"planted effect: {accounts_effect.EFFECT if premium_sd else 'none'}"]


def _run_synth(args) -> int:
    if case_kind(args.case_dir) == MARKET:
        return market_commands.run_synth(args.case_dir, args.seed)
    spec = load_spec(Path(args.case_dir) / "spec.yaml")
    result = run_case(args.case_dir, *_stock_world(spec, args.seed, args.premium_sd))
    stats = series_stats(result["ret_ls"], lags=load_params().newey_west_lags)
    print(f"months={stats.n} mean_monthly={stats.mean:.4f} t={stats.t_plain:.2f}")
    for line in _effect_lines(spec, args.premium_sd):
        print(line)
    return 0


def _synth_costs(run, world, seed: int, params):
    """The net series of a run on a made-up world, and the lines that describe its costs."""
    rules = load_cost_rules()
    late = world[world["yyyymm"] >= rules.quote_era_start]
    daily = make_daily_quotes(late, seed + 1, delisting_rows=True).daily if len(late) else None
    inputs = SpreadInputs(daily, make_public_signals(world, seed), make_price_level(world["yyyymm"].unique()))
    spreads = build_spread_table(world, inputs, rules)
    result = charge_costs(run, world, spreads, rules)
    summary = cost_summary(result.monthly)
    shares = card_phrases(result.trades, spreads.source)
    other = cost_sensitivity(
        run.spec, run.monthly, lambda scale: net_series(charge_costs(run, world, spreads, rules, scale)), params
    )
    return net_series(result), [
        f"turnover a month, one way: long {summary['avg_turnover_long']:.1%}, short {summary['avg_turnover_short']:.1%}",
        f"cost a month: {summary['avg_monthly_cost']:.2%}",
        f"average spread paid: {summary['avg_spread_paid']:.2%}",
        "spreads: " + ", ".join(f"{phrase} {share:.0%}" for phrase, share in shares.items()),
        f"at half cost: {other.labels[0.5]}; at double cost: {other.labels[2.0]}; changes: {'yes' if other.changes else 'no'}",
    ]


def _judge_synth(args) -> int:
    if case_kind(args.case_dir) == MARKET:
        return market_commands.judge_synth(args.case_dir, args.world, args.seed)
    params = load_params()
    spec = load_spec(Path(args.case_dir) / "spec.yaml")
    premium_sd = 0.0 if args.world == "none" else 0.02
    premium_until = spec.sample_end_year * 100 + 12 if args.world == "fading" else None
    world, accounts = _stock_world(spec, args.seed, premium_sd, premium_until, n_months=600)
    run = run_case_detail(args.case_dir, world, accounts)
    net, cost_lines = _synth_costs(run, world, args.seed, params) if args.costs else (None, [])
    (verdict,) = judge([strategy_stats(spec, run.monthly, net, params)], params)
    judged = run.monthly if net is None else net
    own = window_stats(spec, judged, IN_SAMPLE, params)
    post = window_stats(spec, judged, POST_PUB, params)
    print(f"verdict: {label(verdict)}")
    print(f"own years {spec.sample_start_year}-{spec.sample_end_year}: months={own.n} mean_monthly={own.mean:.4f} t={own.t_robust:.2f}")
    print(f"after publication, from {spec.publication_year + 1}: months={post.n} mean_monthly={post.mean:.4f} t={post.t_robust:.2f}")
    for line in cost_lines + _effect_lines(spec, premium_sd):
        print(line)
    return 0


def _battery_report(case_dir, null_world: bool = True) -> BatteryReport:
    """Every look-ahead check on a case of either kind, on synthetic data."""
    if case_kind(case_dir) == MARKET:
        return market_commands.battery_report(case_dir, null_market=null_world)
    world, accounts = _stock_world(load_spec(Path(case_dir) / "spec.yaml"), seed=1, premium_sd=0.01)
    return run_battery(case_dir, world, null_world=null_world, accounts=accounts)


def _battery(args) -> int:
    report = _battery_report(args.case_dir, null_world=not args.skip_null_world)
    print("\n".join(report.lines()))
    print(f"battery: {'pass' if report.passed else 'FAIL'}")
    return 0 if report.passed else 1


def _print_gates(case_dir, check: CaseCheck) -> None:
    print(f"case {Path(case_dir).name}: {'rules and code' if check.has_code else 'rules only'}")
    for gate in check.gates:
        print(gate.line())


def _check_case(args) -> int:
    check = check_case(args.case_dir, None if args.quick else _battery_report, args.code_only)
    _print_gates(args.case_dir, check)
    modes = ["code only"] * args.code_only + ["rules only"] * (not check.has_code)
    print(f"check-case: {'pass' if check.passed else 'FAIL'}" + (f" ({', '.join(modes)})" if modes else ""))
    return 0 if check.passed else 1


def _freeze_case(args) -> int:
    try:
        check = freeze_case(args.case_dir, _battery_report)
    except FreezeError as error:
        if error.check is not None:
            _print_gates(args.case_dir, error.check)
        print(f"freeze-case: refused, {error}")
        return 1
    _print_gates(args.case_dir, check)
    print("freeze-case: wrote frozen.yaml")
    return 0


def _fetch(args) -> int:
    outcomes = fetch(args.outbox, args.repository)
    for outcome in outcomes:
        print(f"report {outcome.number}: {outcome.status}" + (f" ({outcome.path})" if outcome.path else ""))
    print(f"reports: {len(outcomes)}, refused: {sum(not outcome.good for outcome in outcomes)}")
    return 0 if all(outcome.good for outcome in outcomes) else 1


def _verify_released(args) -> int:
    # The vault's own check knows stock reports only, so the market records are taken out of it and checked by their own rules.
    problems = [problem for problem in released_problems(args.repository) if not is_market_path(problem[0])]
    problems += market_problems(args.repository)
    for number, (path, problem) in enumerate(problems, start=1):
        print(describe_line(number, problem, 1, path, args.show_names))
    print(f"released results: {len(problems)} problems")
    return 1 if problems else 0


def _scan(args) -> int:
    marks = marks_from_text(Path(args.tag_file).read_text(encoding="ascii")) if args.tag_file else None
    findings = scan_tree(args.folder, marks, canaries_only=args.canaries_only)
    for number, finding in enumerate(findings, start=1):
        print(describe_line(number, finding.rule, finding.count, finding.path, args.show_names))
    print(f"findings: {len(findings)}")
    return 1 if findings else 0


def _make_canary_vault(args) -> int:
    write_canary_vault(args.folder, new_marks())
    print("wrote the fake files (monthly, daily quotes, public signals, price level) and the drill's tag")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pot", description="Papers on Trial engine")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run-synth", help="run a case on a synthetic world and print its average return")
    run.add_argument("case_dir")
    run.add_argument("--seed", type=int, default=1)
    run.add_argument("--premium-sd", type=float, default=0.01, help="stock cases only")
    run.set_defaults(handler=_run_synth)

    verdict = commands.add_parser("judge-synth", help="run a case on a long synthetic world and print its verdict")
    verdict.add_argument("case_dir")
    verdict.add_argument("--world", choices=("lasting", "fading", "none"), default="lasting",
                         help="lasting: the effect never stops. fading: it stops when the paper's sample ends. none: no effect")
    verdict.add_argument("--seed", type=int, default=1)
    verdict.add_argument("--costs", action="store_true", help="judge after trading costs, on made-up spreads")
    verdict.set_defaults(handler=_judge_synth)

    battery = commands.add_parser("battery", help="run the look-ahead checks on a case, using synthetic data")
    battery.add_argument("case_dir")
    battery.add_argument("--skip-null-world", action="store_true", help="leave out the slowest check")
    battery.set_defaults(handler=_battery)

    check = commands.add_parser("check-case", help="check all files of a case: the rules, the paper's numbers, the decisions, the code")
    check.add_argument("case_dir")
    check.add_argument("--quick", action="store_true", help="leave out the slow parts: the look-ahead battery and the case's own tests")
    check.add_argument("--code-only", action="store_true", help="for the coder: fail if a file that holds what the paper found is there")
    check.set_defaults(handler=_check_case)

    freeze = commands.add_parser("freeze-case", help="record the hashes of a case that passes check-case, in frozen.yaml")
    freeze.add_argument("case_dir")
    freeze.set_defaults(handler=_freeze_case)

    compare = commands.add_parser("compare-readings", help="compare readings/a and readings/b of a case and write agreement.yaml")
    compare.add_argument("case_dir")
    compare.set_defaults(handler=lambda args: run_compare_readings(args.case_dir))
    add_protocol_commands(commands)
    add_public_data_command(commands)
    add_market_run_commands(commands, _battery_report)

    get = commands.add_parser("fetch", help="check signed reports in the outbox and copy them to results/released")
    get.add_argument("outbox")
    get.add_argument("--repository", default=".")
    get.set_defaults(handler=_fetch)

    show_names = "also print file names, which can hold data: for the owner, with Claude closed"
    verify = commands.add_parser("verify-released", help="re-check every report in results/released")
    verify.add_argument("--repository", default=".")
    verify.add_argument("--show-names", action="store_true", help=show_names)
    verify.set_defaults(handler=_verify_released)

    site = commands.add_parser("site-data", help="write the files the site reads, from results/released, cases and the list in protocol/scope.yaml")
    site.add_argument("--repository", default=".")
    site.add_argument("--as-of", help="the date the site shows, yyyy-mm-dd; left out: that of the latest release")
    site.set_defaults(handler=site_data.command)

    scan = commands.add_parser("scan", help="look for licensed-looking content; prints rule names and counts")
    scan.add_argument("folder")
    scan.add_argument("--tag-file", help="also look for the marks of one drill")
    scan.add_argument("--canaries-only", action="store_true", help="skip the rules for real-looking rows")
    scan.add_argument("--show-names", action="store_true", help=show_names)
    scan.set_defaults(handler=_scan)

    canary = commands.add_parser("make-canary-vault", help="fill a folder with fake licensed data for the drill")
    canary.add_argument("folder")
    canary.set_defaults(handler=_make_canary_vault)

    run.epilog = verdict.epilog = battery.epilog = f"{market_commands.HELP} {accounts_effect.HELP}"
    args = parser.parse_args(argv)
    return args.handler(args)
