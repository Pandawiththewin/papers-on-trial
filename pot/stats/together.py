"""Several papers side by side: one table of returns by calendar month, and the stricter check on all of them at once."""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np

from pot.data.months import month_index, month_range
from pot.stats.bootstrap import romano_wolf_decline, romano_wolf_still_works
from pot.stats.params import VerdictParams
from pot.stats.verdict import Verdict
from pot.stats.windows import GAP, IN_SAMPLE, POST_PUB, window_labels


@dataclass(frozen=True)
class PaperSeries:
    """The monthly returns one paper is judged on, and the years that set its windows."""

    months: Sequence[int]  # yyyymm
    returns: Sequence[float]
    sample_start_year: int
    sample_end_year: int
    publication_year: int


def panel(papers: list[PaperSeries]) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Returns by calendar month and paper, and for each window which of them belong to it."""
    first = min(min(paper.months) for paper in papers)
    last = max(max(paper.months) for paper in papers)
    returns = np.zeros((len(month_range(first, last)), len(papers)))
    masks = {window: np.zeros(returns.shape, dtype=bool) for window in (IN_SAMPLE, GAP, POST_PUB)}
    for column, paper in enumerate(papers):
        rows = [month_index(month) - month_index(first) for month in paper.months]
        returns[rows, column] = paper.returns
        labels = window_labels(paper.months, paper.sample_start_year, paper.sample_end_year, paper.publication_year, last)
        for window, mask in masks.items():
            mask[rows, column] = labels == window
    return returns, masks


def stricter_check(
    returns: np.ndarray, masks: dict[str, np.ndarray], verdicts: list[Verdict], params: VerdictParams
) -> list[dict[str, float]]:
    """The bootstrap's p-values by paper, for the still-works tests and for the decline tests.

    Each family is the one of the luck adjustment. A paper with too few months for the bootstrap cannot pass it.
    """
    own, post = masks[IN_SAMPLE], masks[POST_PUB]

    def enough(mask):
        return mask.sum(axis=0) >= params.bootstrap_min_resampled_months

    settings = (params.newey_west_lags, params.bootstrap_draws, params.bootstrap_mean_block_months,
                params.bootstrap_min_resampled_months, params.bootstrap_seed)  # fmt: skip
    families = (
        (np.isfinite([v.p_still_works for v in verdicts]) & enough(post), romano_wolf_still_works, (post,)),
        (np.isfinite([v.p_decline for v in verdicts]) & enough(own) & enough(post), romano_wolf_decline, (own, post)),
    )
    found = []
    for members, adjust, windows in families:
        p_values = dict.fromkeys((v.paper_id for v in verdicts), 1.0)
        if members.any():
            adjusted = adjust(returns[:, members], *(mask[:, members] for mask in windows), *settings)
            p_values.update(zip((v.paper_id for v, member in zip(verdicts, members) if member), adjusted))
        found.append(p_values)
    return found
