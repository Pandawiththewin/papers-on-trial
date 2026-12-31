"""Command line: python -m pot <command>."""

import argparse

from pot.trial.runner import run_case
from pot.stats.basic import mean_tstat
from pot.synth.world import make_world


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="pot", description="Papers on Trial engine")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run-synth", help="run a case on a synthetic world")
    run.add_argument("case_dir")
    run.add_argument("--seed", type=int, default=1)
    run.add_argument("--premium-sd", type=float, default=0.01)
    args = parser.parse_args(argv)
    result = run_case(args.case_dir, make_world(seed=args.seed, premium_sd=args.premium_sd))
    mean, t, n = mean_tstat(result["ret_ls"])
    print(f"months={n} mean_monthly={mean:.4f} t={t:.2f}")
    return 0
