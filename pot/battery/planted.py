"""Ten canonical look-ahead bugs, kept as source text so every check can be tried on them.

These functions are wrong on purpose. Each is written the way the mistake
is usually made, not in the way that is easiest to catch.
"""

import shutil
from pathlib import Path

HONEST = """\
def compute_signal(data):
    ret = data.wide("mthret")
    return ret.rolling(6).sum()
"""

PLANTED = {
    "next_month_return": """\
def compute_signal(data):
    return data.wide("mthret").shift(-1)
""",
    "forward_window": """\
def compute_signal(data):
    ret = data.wide("mthret")
    return ret.rolling(3).sum().shift(-3)
""",
    "full_sample_mean": """\
def compute_signal(data):
    ret = data.wide("mthret")
    return (ret - ret.mean()).rolling(6).sum()
""",
    "full_sample_std": """\
def compute_signal(data):
    ret = data.wide("mthret")
    return ret.rolling(6).sum() / ret.std()
""",
    "back_fill": """\
def compute_signal(data):
    ret = data.wide("mthret").bfill()
    return ret.rolling(6).sum()
""",
    "centred_window": """\
def compute_signal(data):
    ret = data.wide("mthret")
    return ret.rolling(5, center=True).mean()
""",
    "last_price": """\
def compute_signal(data):
    price = data.wide("mthprc")
    return price / price.ffill().iloc[-1]
""",
    "survivors_only": """\
def compute_signal(data):
    ret = data.wide("mthret")
    alive = ret.iloc[-1].notna()
    return ret.rolling(6).sum().loc[:, alive]
""",
    "full_sample_winsorise": """\
def compute_signal(data):
    ret = data.wide("mthret")
    low, high = ret.stack().quantile([0.01, 0.99])
    return ret.clip(low, high).rolling(6).sum()
""",
    "interpolate": """\
def compute_signal(data):
    ret = data.wide("mthret").interpolate()
    return ret.rolling(6).sum()
""",
}


def write_case(source: str, template_dir, out_dir) -> Path:
    """Write a runnable case: this signal source with the template case's spec."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    shutil.copy(Path(template_dir) / "spec.yaml", out_dir / "spec.yaml")
    (out_dir / "signal.py").write_text(source, encoding="utf-8")
    return out_dir
