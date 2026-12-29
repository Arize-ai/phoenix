from datetime import timedelta
from random import uniform
from typing import Optional

RETRY_DELAYS: tuple[timedelta, ...] = (
    timedelta(seconds=5),
    timedelta(minutes=5),
    timedelta(minutes=30),
    timedelta(hours=2),
    timedelta(hours=5),
    timedelta(hours=10),
    *(timedelta(hours=14),) * 4,
)

MAX_ATTEMPTS = 1 + len(RETRY_DELAYS)

_JITTER = 0.1


def compute_retry_delay(*, num_attempts: int) -> Optional[timedelta]:
    """Returns the wait before the next attempt of a delivery after its attempt numbered
    `num_attempts` failed, or None when no retry is left."""
    if num_attempts >= MAX_ATTEMPTS:
        return None
    return RETRY_DELAYS[num_attempts - 1] * uniform(1 - _JITTER, 1 + _JITTER)
