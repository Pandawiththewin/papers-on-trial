"""Look-ahead bugs for whole-market cases, kept as source text so every check can be tried on them.

The functions in PLANTED are wrong on purpose. Each is written the way the
mistake is usually made, not in the way that is easiest to catch.
"""

from pathlib import Path

SPEC = """\
paper_id: planted
title: A planted case on synthetic data
kind: market
calendar: daily
series:
  - {{name: mkt, lag: 0}}
  - {{name: rf, lag: 0}}
  - {{name: dy, lag: 0}}
  - {{name: fac, lag: 0}}
  - {{name: bond, lag: 0}}
events: [fomc]
traded: {traded}
benchmark: {benchmark}
judged: {judged}
sample: {{start_year: 1965, end_year: 1970}}
publication_year: 1971
sign: 1
rules:
  - {{id: R1, text: A made-up rule., source: synthetic example, basis: stated}}
ambiguities: []
"""

HONEST = {
    "volatility_scaling": """\
def compute_weights(data):
    return 0.0001 / data.series("mkt").rolling(22).var()
""",
    "predictor_threshold": """\
def compute_weights(data):
    dy = data.series("dy").ffill()
    past = dy.expanding(250).median()
    return (dy > past).astype(float).where(past.notna())
""",
    "day_before_a_meeting": """\
from pot.market.api import days_to_event


def compute_weights(data):
    return (days_to_event(data, "fomc", ahead=1) == 0).astype(float)
""",
}

# Honest, but out of the market only on Mondays: judged on "excess" it is paid for being in the market.
USUALLY_LONG = """\
from pot.market.api import day_of_week


def compute_weights(data):
    return (day_of_week(data, ahead=1) != 0).astype(float)
"""

PLANTED = {
    "tomorrows_return": """\
def compute_weights(data):
    return (data.series("mkt").shift(-1) > 0).astype(float)
""",
    "full_sample_mean": """\
def compute_weights(data):
    x = data.series("mkt")
    recent = x.rolling(20).mean()
    return (recent > x.mean()).astype(float).where(recent.notna())
""",
    "full_sample_std": """\
def compute_weights(data):
    x = data.series("mkt")
    return x.std() / x.rolling(20).std()
""",
    "centred_average": """\
def compute_weights(data):
    x = data.series("mkt")
    average = x.rolling(21, center=True).mean()
    return (average > 0).astype(float).where(average.notna())
""",
    "average_weight_of_all_years": """\
def compute_weights(data):
    x = data.series("mkt")
    recent = x.rolling(20).mean()
    weight = (recent > 0).astype(float).where(recent.notna())
    return weight - weight.mean()
""",
    "threshold_of_all_years": """\
def compute_weights(data):
    dy = data.series("dy").ffill()
    return (dy > dy.median()).astype(float).where(dy.notna())
""",
    "back_fill": """\
def compute_weights(data):
    dy = data.series("dy").bfill()
    return dy.where(dy.notna(), 0.0)
""",
    "interpolate": """\
def compute_weights(data):
    dy = data.series("dy").interpolate()
    return dy.where(dy.notna(), 0.0)
""",
}


def write_market_case(
    source: str, out_dir, judged: str = "timing", traded: str = "mkt", benchmark: str = "mkt"
) -> Path:
    """Write a runnable daily case: this signal source with a spec that declares every made-up input.

    traded and benchmark are written into the spec as YAML text.
    """
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "spec.yaml").write_text(SPEC.format(judged=judged, traded=traded, benchmark=benchmark), encoding="utf-8")
    (out_dir / "signal.py").write_text(source, encoding="utf-8")
    return out_dir
