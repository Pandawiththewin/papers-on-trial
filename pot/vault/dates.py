"""File times that show the day of a run and nothing finer.

How long a run takes depends on the paper's code, so the time a report was
written could carry a value.
"""

import os
from datetime import datetime, timezone


def midnight(run_id: str) -> float:
    """Midnight UTC of a run's date, from an id like r-20270203-001."""
    return datetime.strptime(run_id.split("-")[1], "%Y%m%d").replace(tzinfo=timezone.utc).timestamp()


def hide_time(path, run_id: str) -> None:
    """Set the modified and accessed times. The creation time needs Windows itself: tools/open-vault.ps1 sets it."""
    os.utime(path, (midnight(run_id), midnight(run_id)))
