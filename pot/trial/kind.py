"""Tell whether a case trades single stocks or a whole market."""

from pathlib import Path

import yaml

from pot.trial.spec import need, one_of

STOCK, MARKET = "stock", "market"


def case_kind(case_dir) -> str:
    """STOCK or MARKET, from the kind field of the case's spec.yaml. Nothing else in the spec is checked."""
    raw = yaml.safe_load((Path(case_dir) / "spec.yaml").read_text(encoding="utf-8"))
    return one_of(need(raw, "kind", "spec"), (STOCK, MARKET), "kind")
