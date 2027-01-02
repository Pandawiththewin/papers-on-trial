"""python -m pot market-run, market-not-tested and market-judge-all: real runs of whole-market cases."""

from pot.market.realrun import REPOSITORY, RunRefused, check_run, record_not_tested, sealed_run
from pot.market.record import CHECK, CHECKS_FAILED, DATA_MISSING, MAX_CHECKS, NOT_TESTED, OTHER, SEALED
from pot.market.together import judge_all
from pot.stats.verdict import LABELS

CASE_RUNS = {CHECK: check_run, SEALED: sealed_run}


def add_market_run_commands(commands, battery) -> None:
    """battery: the look-ahead battery on made-up data, which check-case needs."""
    run = commands.add_parser("market-run", help="run a frozen market case on the public data, and write its public record")
    run.add_argument("case_dir")
    run.add_argument("--run", choices=tuple(CASE_RUNS), required=True,
                     help=f"check: the paper's own years only, at most {MAX_CHECKS} times. sealed: every year, once")  # fmt: skip
    run.add_argument("--folder", help="where the public files are; left out: data/public")
    run.add_argument("--practice", action="store_true", help="for tests: on made-up source files; the record counts for nothing")
    run.set_defaults(handler=lambda args: _market_run(args, battery))

    closed = commands.add_parser("market-not-tested", help="record that a listed market paper is not tested, and why")
    closed.add_argument("paper_id")
    closed.add_argument("--why", choices=(CHECKS_FAILED, DATA_MISSING, OTHER), required=True)
    closed.add_argument("--reason", required=True, help="one plain sentence; the site shows it")
    closed.set_defaults(handler=_not_tested)

    together = commands.add_parser("market-judge-all", help="judge the market papers together, once each of them is finished")
    together.set_defaults(handler=_judge_all)


def _refused(name: str, error: RunRefused) -> int:
    print(f"{name}: refused, {error}")
    return 1


def _market_run(args, battery) -> int:
    try:
        record = CASE_RUNS[args.run](args.case_dir, public_folder=args.folder, practice=args.practice, battery=battery)
    except RunRefused as error:
        return _refused("market-run", error)
    if args.practice:
        print("PRACTICE on made-up files. This is no result.")
    if record["kind"] == NOT_TESTED:
        print(f"market-run: not tested. {record['reason']}")
        return 1
    for source in record["sources"]:
        print(f"source {source['source']}/{source['file']}: the copy downloaded {source['downloaded']}, sha256 {source['sha256']}")
    print(f"built on: {', '.join(record['built_on'])}")
    windows = {"own": record["own"]} if record["kind"] == CHECK else record["windows"]
    for name, window in windows.items():
        print(f"{name}: months={window['months']} mean_monthly={_shown(window['mean'], 4)} t={_shown(window['t_plain'], 2)}")
    comparison = record["comparison"]
    print(f"against the paper: {comparison['verdict']} ({comparison['reason']})")
    if record["kind"] == CHECK:
        print(f"market-run: check run {record['number']} of {MAX_CHECKS} {'passed' if record['passed'] else 'did not pass'}")
        return 0 if record["passed"] else 1
    print("market-run: sealed. The outcome comes from all papers together: site-data, and market-judge-all at the end")
    return 0


def _shown(value: float | None, decimals: int) -> str:
    return "too few months" if value is None else f"{value:.{decimals}f}"


def _not_tested(args) -> int:
    try:
        record_not_tested(args.paper_id, args.why, args.reason)
    except RunRefused as error:
        return _refused("market-not-tested", error)
    print(f"market-not-tested: recorded for {args.paper_id}")
    return 0


def _judge_all(args) -> int:
    try:
        record = judge_all(REPOSITORY)
    except RunRefused as error:
        return _refused("market-judge-all", error)
    for row in record["results"]:
        print(f"{row['paper_id']}: {LABELS[row['outcome']]}{' (robust)' if row['robust'] else ''}")
    print(f"market-judge-all: {len(record['results'])} papers judged, {len(record['records']) - len(record['results'])} not tested")
    return 0

