from datetime import datetime, timezone, tzinfo
from typing import Optional


def normalize_datetime(
    dt: Optional[datetime],
    tz: Optional[tzinfo] = None,
) -> Optional[datetime]:
    """Normalize a datetime to UTC timezone.

    If the input datetime is timezone-naive, it is localized to the local
    timezone unless ``tz`` is specified.

    Args:
        dt (Optional[datetime]): The datetime to normalize.
        tz (Optional[tzinfo]): Optional timezone to use for naive datetimes.
            Defaults to the local timezone for ``dt`` if not provided.

    Returns:
        Optional[datetime]: The normalized datetime in UTC, or None if input is None.
    """
    if not isinstance(dt, datetime):
        return None
    if dt.tzinfo is None or dt.tzinfo.utcoffset(dt) is None:
        local_tz = tz
        if local_tz is None:
            try:
                # Copy into a plain datetime because a naive pandas Timestamp rejects astimezone().
                local_tz = datetime.combine(dt.date(), dt.time()).astimezone().tzinfo
            except (OverflowError, OSError, ValueError):
                # The OS cannot resolve historical offsets for some dates (e.g. datetime.min,
                # or pre-1970 dates on Windows); fall back to the current local offset.
                local_tz = datetime.now(timezone.utc).astimezone().tzinfo
        dt = dt.replace(tzinfo=local_tz)
    try:
        return dt.astimezone(timezone.utc)
    except OverflowError:
        offset = dt.utcoffset()
        if offset is not None and offset.total_seconds() > 0:
            return datetime.min.replace(tzinfo=timezone.utc)
        return datetime.max.replace(tzinfo=timezone.utc)
