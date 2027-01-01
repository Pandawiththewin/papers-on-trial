"""What the commands run-synth, judge-synth and battery do with a whole-market case.

Each runs the case on a made-up market that starts a few years before the
paper's own years, with an effect planted that suits the case. Every input
the spec declares and the market does not hold by itself is made up as well,
with nothing in it.
"""

from pathlib import Path

from pot.market.activity import WindowActivity, position_change_screen, window_activity
from pot.market.battery import run_market_battery
from pot.market.data import MarketData
from pot.market.engine import return_names
from pot.market.judge import market_strategy_stats
from pot.market.rules import load_market_rules
from pot.market.runner import run_market_case
from pot.market.spec import MARKET, MarketSpec, load_market_spec
from pot.stats.params import load_params
from pot.stats.se import series_stats
from pot.stats.verdict import judge, label
from pot.stats.windows import GAP, IN_SAMPLE, POST_PUB
from pot.synth.market import make_market
from pot.trial.judge import window_stats

FADING, NO_EFFECT = "fading", "none"  # the third world, "lasting", needs no special treatment
GAPS = 0.3  # share of days on which a predictor has no value, in the battery
HELP = (
    "Market cases run on a made-up market. The effect planted in it depends on the case: trend on a monthly "
    "calendar; on a daily one, turn_of_month if the case trades the market itself and volatility if it trades "
    "anything else. In judge-synth it is there in every year (lasting), until the last of the paper's own "
    "years (fading) or never (none)."
)


def planted_effect(spec: MarketSpec) -> str:
    """The made-up effect (see pot.synth.market) that a case of this shape is most likely to look for.

    Only the calendar and the traded series are known, so this is a guess. A
    case that looks for something else finds nothing even in a lasting world,
    which is why every command prints the effect it planted.
    """
    if spec.calendar == "monthly":
        return "trend"  # the other two hardly show in monthly returns
    return "turn_of_month" if spec.traded == (MARKET,) else "volatility"


def _market(spec: MarketSpec, seed: int, end_year: int, effect: str, **settings) -> MarketData:
    returns = tuple(name for name in return_names(spec) if name != MARKET)
    return make_market(
        seed,
        spec.sample_start_year - load_market_rules().null_years_before_sample,
        end_year,
        frequency=spec.calendar,
        effect=effect,
        predictors=tuple(item.name for item in spec.series if item.name not in (MARKET, "rf", *returns)),
        events=spec.events,
        returns=returns,
        **settings,
    )


def _short_market(spec: MarketSpec, seed: int, **settings) -> MarketData:
    """The years of the battery's own null markets."""
    end_year = spec.publication_year + load_market_rules().null_years_after_publication
    return _market(spec, seed, end_year, planted_effect(spec), **settings)


def _trading_line(where: str, activity: WindowActivity) -> str:
    """Turnover adds every sale and every purchase in the window, in units of the money invested.

    The break-even cost is a share of the amount traded. There is none when
    nothing was traded or the return was not positive to begin with.
    """
    turnover = activity.turnover_per_period * activity.periods if activity.periods else 0.0
    cost = f"{activity.break_even_cost:.4f}" if activity.break_even_cost > 0 else "none"
    return (
        f"trading {where}: position_changes={activity.position_changes} one_way_turnover={turnover:.2f} "
        f"break_even_one_way_cost={cost}"
    )


def run_synth(case_dir, seed: int) -> int:
    spec = load_market_spec(Path(case_dir) / "spec.yaml")
    run = run_market_case(case_dir, _short_market(spec, seed))
    stats = series_stats(run.monthly["ret_ls"], lags=load_params().newey_west_lags)
    print(f"months={stats.n} mean_monthly={stats.mean:.4f} t={stats.t_plain:.2f}")
    print(f"planted effect: {planted_effect(spec)}")
    return 0


def judge_synth(case_dir, world: str, seed: int) -> int:
    """The made-up market ends where the verdict rules end the real data, so a young paper is too early here too."""
    params, rules = load_params(), load_market_rules()
    spec = load_market_spec(Path(case_dir) / "spec.yaml")
    effect = "none" if world == NO_EFFECT else planted_effect(spec)
    effect_until = spec.sample_end_year if world == FADING else None
    run = run_market_case(case_dir, _market(spec, seed, params.data_end // 100, effect, effect_until=effect_until))
    (verdict,) = judge([market_strategy_stats(spec, run, params)], params)
    own = window_stats(spec, run.monthly, IN_SAMPLE, params)
    post = window_stats(spec, run.monthly, POST_PUB, params)
    trading = window_activity(spec, run, rules, params)
    screen = position_change_screen(spec, run, rules, params)
    print(f"verdict: {label(verdict)}")
    print(f"own years {spec.sample_start_year}-{spec.sample_end_year}: months={own.n} mean_monthly={own.mean:.4f} t={own.t_robust:.2f}")
    print(f"after publication, from {spec.publication_year + 1}: months={post.n} mean_monthly={post.mean:.4f} t={post.t_robust:.2f}")
    print(_trading_line("in the own years", trading[IN_SAMPLE]))
    print(_trading_line("in the gap", trading[GAP]))
    print(_trading_line("after publication", trading[POST_PUB]))
    print(
        f"position changes after publication: {screen.count}, at least {screen.minimum} needed: "
        f"{'pass' if screen.passed else 'FAIL'}"
    )
    print(f"planted effect: {effect}")
    return 0


def battery(case_dir, null_market: bool) -> int:
    """On a daily calendar the predictors have gaps, as a real one has that is published less often."""
    spec = load_market_spec(Path(case_dir) / "spec.yaml")
    data = _short_market(spec, seed=1, missing_share=GAPS if spec.calendar == "daily" else 0.0)
    report = run_market_battery(case_dir, data, null_market=null_market)
    print("\n".join(report.lines()))
    print(f"battery: {'pass' if report.passed else 'FAIL'}")
    return 0 if report.passed else 1
