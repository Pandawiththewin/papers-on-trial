"""Command line: python -m pot <command>."""

import argparse
from pathlib import Path

from pot.battery.run import run_battery
from pot.stats.params import load_params
from pot.stats.se import series_stats
from pot.stats.verdict import judge, label
from pot.stats.windows import IN_SAMPLE, POST_PUB
from pot.synth.world import make_world
from pot.trial.judge import strategy_stats, window_stats
from pot.trial.runner import run_case
from pot.trial.spec import load_spec


def _run_synth(args) -> int:
    result = run_case(args.case_dir, make_world(seed=args.seed, premium_sd=args.premium_sd))
    stats = series_stats(result["ret_ls"], lags=load_params().newey_west_lags)
    print(f"months={stats.n} mean_monthly={stats.mean:.4f} t={stats.t_plain:.2f}")
    return 0


def _judge_synth(args) -> int:
    params = load_params()
    spec = load_spec(Path(args.case_dir) / "spec.yaml")
    premium_sd = 0.0 if args.world == "none" else 0.02
    premium_until = spec.sample_end_year * 100 + 12 if args.world == "fading" else None
    world = make_world(seed=args.seed, n_months=600, premium_sd=premium_sd, premium_until=premium_until)
    returns = run_case(args.case_dir, world)
    (verdict,) = judge([strategy_stats(spec, returns, None, params)], params)
    own = window_stats(spec, returns, IN_SAMPLE, params)
    post = window_stats(spec, returns, POST_PUB, params)
    print(f"verdict: {label(verdict)}")
    print(f"own years {spec.sample_start_year}-{spec.sample_end_year}: months={own.n} mean_monthly={own.mean:.4f} t={own.t_robust:.2f}")
    print(f"after publication, from {spec.publication_year + 1}: months={post.n} mean_monthly={post.mean:.4f} t={post.t_robust:.2f}")
    return 0


def _battery(args) -> int:
    report = run_battery(args.case_dir, make_world(seed=1, premium_sd=0.01), null_world=not args.skip_null_world)
    print("\n".join(report.lines()))
    print(f"battery: {'pass' if report.passed else 'FAIL'}")
    return 0 if report.passed else 1


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pot", description="Papers on Trial engine")
    commands = parser.add_subparsers(dest="command", required=True)

    run = commands.add_parser("run-synth", help="run a case on a synthetic world and print its average return")
    run.add_argument("case_dir")
    run.add_argument("--seed", type=int, default=1)
    run.add_argument("--premium-sd", type=float, default=0.01)
    run.set_defaults(handler=_run_synth)

    verdict = commands.add_parser("judge-synth", help="run a case on a long synthetic world and print its verdict")
    verdict.add_argument("case_dir")
    verdict.add_argument("--world", choices=("lasting", "fading", "none"), default="lasting",
                         help="lasting: the effect never stops. fading: it stops when the paper's sample ends. none: no effect")
    verdict.add_argument("--seed", type=int, default=1)
    verdict.set_defaults(handler=_judge_synth)

    battery = commands.add_parser("battery", help="run the look-ahead checks on a case, using synthetic data")
    battery.add_argument("case_dir")
    battery.add_argument("--skip-null-world", action="store_true", help="leave out the slowest check")
    battery.set_defaults(handler=_battery)

    args = parser.parse_args(argv)
    return args.handler(args)
