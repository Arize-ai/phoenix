import re
import warnings
from datetime import datetime, timedelta, timezone, tzinfo
from typing import Any, Iterator, Literal, Optional, cast

import pandas as pd
from pandas import Timestamp, to_datetime
from pandas.core.dtypes.common import (
    is_datetime64_any_dtype,
    is_numeric_dtype,
    is_object_dtype,
    is_string_dtype,
)
from typing_extensions import assert_never

_LOCAL_TIMEZONE = datetime.now(timezone.utc).astimezone().tzinfo

TimeBinUnit = Literal["minute", "hour", "day", "week", "month", "year"]

FIXED_LENGTH_TIME_BIN_UNIT_SECONDS: dict[str, int] = {
    "minute": 60,
    "hour": 3600,
    "day": 86400,
    "week": 604800,
}
"""Seconds in each fixed-length unit. Only these units allow multi-unit bins."""

_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)


def multi_unit_time_bin_params(
    unit: TimeBinUnit,
    units_per_bin: int,
    utc_offset_minutes: int,
) -> tuple[int, int]:
    """
    Return `(width_seconds, shift_seconds)` for bins of `units_per_bin` × `unit`.

    A Unix timestamp `t` falls in the bin that starts at
    `floor((t + shift) / width) * width - shift`. Bins follow local clock time
    (5-minute bins start at :00, :05, ...), and week bins start on Monday.

    Examples:
        >>> multi_unit_time_bin_params("minute", 5, 0)
        (300, 0)
        >>> multi_unit_time_bin_params("hour", 3, 330)
        (10800, 19800)
        >>> multi_unit_time_bin_params("week", 2, 0)
        (1209600, 259200)
    """
    if units_per_bin < 1:
        raise ValueError(f"units_per_bin must be at least 1, got {units_per_bin}")
    if unit not in FIXED_LENGTH_TIME_BIN_UNIT_SECONDS:
        raise ValueError(f"multi-unit bins require a fixed-length unit, got {unit!r}")
    width_seconds = units_per_bin * FIXED_LENGTH_TIME_BIN_UNIT_SECONDS[unit]
    # The epoch is a Thursday, so count weeks from the Monday before it.
    origin_seconds = -3 * FIXED_LENGTH_TIME_BIN_UNIT_SECONDS["day"] if unit == "week" else 0
    return width_seconds, utc_offset_minutes * 60 - origin_seconds


def local_now() -> datetime:
    return datetime.now(timezone.utc).astimezone(tz=_LOCAL_TIMEZONE)


def normalize_datetime(
    dt: Optional[datetime],
    tz: Optional[tzinfo] = None,
) -> Optional[datetime]:
    """
    If the input datetime is timezone-naive, it is localized to the local
    timezone unless tzinfo is specified.
    """
    if not isinstance(dt, datetime):
        return None
    if not is_timezone_aware(dt):
        dt = dt.replace(tzinfo=tz if tz else _LOCAL_TIMEZONE)
    return dt.astimezone(timezone.utc)


def _local_timezone() -> tzinfo:
    """Return the local timezone of the process, as the operating system reports it."""
    local_timezone = datetime.now().astimezone().tzinfo
    if local_timezone is None:
        return timezone.utc
    return local_timezone


_ISO8601_OFFSET_SUFFIX = re.compile(r"(?:Z|[+-]\d{2}:?\d{2})$")
"""Matches an ISO8601 timestamp string that ends in an explicit UTC offset."""


def _has_only_offset_aware_strings(timestamps: "pd.Series[Any]") -> bool:
    """
    Whether every non-missing value is a string ending in an explicit UTC offset.

    Only then is converting the column with `utc=True` free of side effects: there
    are no timezone-naive values whose meaning would change, and no non-string
    values such as numbers, which pandas reads as nanoseconds.
    """
    try:
        strings = timestamps.astype("string")
        matches_offset = strings.str.contains(_ISO8601_OFFSET_SUFFIX, regex=True, na=False)
    except (TypeError, ValueError):
        return False
    return bool((matches_offset | strings.isna()).all())


def _parse_timestamps(timestamps: "pd.Series[Any]") -> "pd.Series[Any]":
    """
    Parse a column of timestamp values into timestamps that carry a timezone.

    `to_datetime` infers one format and one UTC offset for the whole column, so a
    column mixing offsets or ISO8601 precisions raises (pandas>=2) or comes back
    as an object column (pandas<2) instead of parsing. Such a column is retried
    with `format="ISO8601"`, which resolves each value's own offset and precision,
    but only when every value is an offset-aware string, so that timezone-naive
    values keep their local meaning and numbers are not read as nanoseconds.
    Any other column keeps the error the first parse raised.
    """
    parse_error: Optional[Exception] = None
    parsed: Optional[pd.Series[Any]] = None
    try:
        with warnings.catch_warnings():
            # pandas 2.x returns an object column for mixed offsets and warns that a
            # future version will raise instead; the retry below handles that case.
            warnings.filterwarnings(
                "ignore",
                message="In a future version of pandas, parsing datetimes with mixed time zones",
                category=FutureWarning,
            )
            parsed = to_datetime(timestamps)
    except (TypeError, ValueError) as error:
        parse_error = error
    if parsed is not None and is_datetime64_any_dtype(parsed):
        return parsed
    if _has_only_offset_aware_strings(timestamps):
        try:
            return to_datetime(timestamps, utc=True, format="ISO8601")
        except (TypeError, ValueError) as error:
            parse_error = parse_error or error
    if parse_error is not None:
        raise parse_error
    raise ValueError(
        "When provided, input timestamp column must contain timestamps in a single "
        f"format and timezone, but found {timestamps.dtype} values that mix them."
    )


def normalize_timestamps(
    timestamps: "pd.Series[Any]",
) -> "pd.Series[Timestamp]":
    """
    If the input timestamps contains a Unix or datetime timestamp or ISO8601
    timestamp strings column, it is converted to UTC timezone-aware timestamp.
    If a timestamp is timezone-naive, it is localized as per local timezone
    and then converted to UTC.
    """
    if is_numeric_dtype(timestamps):
        return to_datetime(timestamps, unit="s", utc=True)
    if isinstance(timestamps.dtype, pd.DatetimeTZDtype):
        return cast("pd.Series[Timestamp]", timestamps.dt.tz_convert(timezone.utc))
    if is_datetime64_any_dtype(timestamps):
        return cast(
            "pd.Series[Timestamp]",
            timestamps.dt.tz_localize(
                datetime.now().astimezone().tzinfo,
            ).dt.tz_convert(
                timezone.utc,
            ),
        )
    if is_object_dtype(timestamps) or is_string_dtype(timestamps):
        parsed = _parse_timestamps(timestamps)
        if parsed.dt.tz is None:
            parsed = parsed.dt.tz_localize(
                _local_timezone(),
            )
        return cast(
            "pd.Series[Timestamp]",
            parsed.dt.tz_convert(
                timezone.utc,
            ),
        )
    raise ValueError(
        "When provided, input timestamp column must have numeric or datetime dtype, "
        f"but found {timestamps.dtype} instead."
    )


def floor_to_minute(dt: datetime) -> datetime:
    """Floor datetime to the minute by taking a round-trip through string
    format because there isn't always an available function to strip the
    nanoseconds if present."""
    try:
        dt_as_string = dt.astimezone(
            timezone.utc,
        ).strftime(
            MINUTE_DATETIME_FORMAT,
        )
    except ValueError:
        # NOTE: as of Python 3.8.16, pandas 1.5.3:
        # >>> isinstance(pd.NaT, datetime.datetime)
        # True
        return cast(datetime, pd.NaT)
    return datetime.strptime(
        dt_as_string,
        MINUTE_DATETIME_FORMAT,
    ).astimezone(
        timezone.utc,
    )


MINUTE_DATETIME_FORMAT = "%Y-%m-%dT%H:%M:00%z"


def right_open_time_range(
    min_time: Optional[datetime],
    max_time: Optional[datetime],
) -> tuple[Optional[datetime], Optional[datetime]]:
    """
    First adds one minute to `max_time`, because time intervals are right
    open and one minute is the smallest interval allowed, then rounds down
    the times to the nearest minute.
    """
    return (
        floor_to_minute(min_time) if min_time else None,
        floor_to_minute(max_time + timedelta(minutes=1)) if max_time else None,
    )


def is_timezone_aware(dt: datetime) -> bool:
    """
    Returns True if the datetime is timezone-aware, False otherwise.
    """
    return dt.tzinfo is not None and dt.tzinfo.utcoffset(dt) is not None


def get_timestamp_range(
    start_time: datetime,
    end_time: datetime,
    stride: TimeBinUnit = "minute",
    utc_offset_minutes: int = 0,
    units_per_bin: int = 1,
) -> Iterator[datetime]:
    """
    Generate a sequence of datetime objects at regular intervals between start and end times.

    This function creates time intervals by rounding down the start time to the nearest
    stride boundary in the specified timezone, then yielding timestamps at regular
    intervals until reaching the end time. All returned timestamps are in UTC.

    Args:
        start_time: The starting datetime (inclusive after rounding down to stride boundary).
                   Must be timezone-aware.
        end_time: The ending datetime (exclusive). Must be timezone-aware.
        stride: The interval between generated timestamps. Options:
               - "minute": Generate timestamps every minute
               - "hour": Generate timestamps every hour
               - "day": Generate timestamps every day at midnight
               - "week": Generate timestamps every week at Monday midnight
               - "month": Generate timestamps on the 1st of each month at midnight
               - "year": Generate timestamps on January 1st of each year at midnight
        utc_offset_minutes: Timezone offset in minutes from UTC. Used to determine
                           the correct stride boundaries in local time. Positive values
                           are east of UTC, negative values are west of UTC.
        units_per_bin: The number of stride units per bin. Values above 1
                  require a minute, hour, day, or week stride.

    Returns:
        Iterator of datetime objects in UTC timezone, spaced at the specified stride
        interval. The first timestamp is rounded down to the nearest stride boundary
        in the local timezone (considering utc_offset_minutes).

    Examples:
        >>> from datetime import datetime, timezone
        >>> start = datetime(2024, 1, 1, 12, 30, 45, tzinfo=timezone.utc)
        >>> end = datetime(2024, 1, 1, 12, 33, 0, tzinfo=timezone.utc)
        >>> list(get_timestamp_range(start, end, "minute"))
        [datetime.datetime(2024, 1, 1, 12, 30, tzinfo=datetime.timezone.utc),
         datetime.datetime(2024, 1, 1, 12, 31, tzinfo=datetime.timezone.utc),
         datetime.datetime(2024, 1, 1, 12, 32, tzinfo=datetime.timezone.utc)]

        >>> # Week stride rounds down to Monday (2024-01-08), then the next Monday
        >>> start = datetime(2024, 1, 10, 12, 0, tzinfo=timezone.utc)  # Wednesday
        >>> end = datetime(2024, 1, 22, 0, 0, tzinfo=timezone.utc)
        >>> list(get_timestamp_range(start, end, "week"))
        [datetime.datetime(2024, 1, 8, 0, 0, tzinfo=datetime.timezone.utc),
         datetime.datetime(2024, 1, 15, 0, 0, tzinfo=datetime.timezone.utc)]

        >>> # 5-minute bins start on a 5-minute boundary
        >>> start = datetime(2024, 1, 1, 12, 7, 30, tzinfo=timezone.utc)
        >>> end = datetime(2024, 1, 1, 12, 20, 0, tzinfo=timezone.utc)
        >>> list(get_timestamp_range(start, end, "minute", units_per_bin=5))
        [datetime.datetime(2024, 1, 1, 12, 5, tzinfo=datetime.timezone.utc),
         datetime.datetime(2024, 1, 1, 12, 10, tzinfo=datetime.timezone.utc),
         datetime.datetime(2024, 1, 1, 12, 15, tzinfo=datetime.timezone.utc)]

    Note:
        - If end_time <= start_time (after rounding), returns an empty iterator
        - Week intervals always start on Monday (weekday 0)
        - Month intervals handle variable month lengths correctly including leap years
        - The function works in local timezone for stride calculations but returns UTC
    """
    if not is_timezone_aware(start_time) or not is_timezone_aware(end_time):
        raise ValueError("start_time and end_time must be timezone-aware")

    if units_per_bin != 1:
        width_seconds, shift_seconds = multi_unit_time_bin_params(
            stride, units_per_bin, utc_offset_minutes
        )
        # Drop sub-second precision, as the SQL does.
        start_seconds = (start_time - _EPOCH) // timedelta(seconds=1)
        first_seconds = (start_seconds + shift_seconds) // width_seconds * width_seconds
        t = _EPOCH + timedelta(seconds=first_seconds - shift_seconds)
        step = timedelta(seconds=width_seconds)
        while t < end_time:
            yield t
            t += step
        return

    # Apply UTC offset to work in local timezone
    offset_delta = timedelta(minutes=utc_offset_minutes)
    local_start_time = start_time + offset_delta

    # Round down start_time to the nearest stride boundary in local timezone
    if stride == "minute":
        t = local_start_time.replace(second=0, microsecond=0)
    elif stride == "hour":
        t = local_start_time.replace(minute=0, second=0, microsecond=0)
    elif stride == "day":
        t = local_start_time.replace(hour=0, minute=0, second=0, microsecond=0)
    elif stride == "week":
        # Round down to the beginning of the week (Monday)
        days_since_monday = local_start_time.weekday()
        t = local_start_time.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(
            days=days_since_monday
        )
    elif stride == "month":
        t = local_start_time.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    elif stride == "year":
        t = local_start_time.replace(month=1, day=1, hour=0, minute=0, second=0, microsecond=0)
    else:
        assert_never(stride)

    # Convert back to UTC for comparisons and yielding
    local_end_time = end_time + offset_delta

    while t < local_end_time:
        # Yield timestamp converted back to UTC
        yield t - offset_delta
        if stride == "minute":
            t += timedelta(minutes=1)
        elif stride == "hour":
            t += timedelta(hours=1)
        elif stride == "day":
            t += timedelta(days=1)
        elif stride == "week":
            t += timedelta(weeks=1)
        elif stride == "month":
            next_month = t.month % 12 + 1
            next_year = t.year + (t.month // 12)
            t = t.replace(
                year=next_year, month=next_month, day=1, hour=0, minute=0, second=0, microsecond=0
            )
        elif stride == "year":
            t = t.replace(
                year=t.year + 1, month=1, day=1, hour=0, minute=0, second=0, microsecond=0
            )
        else:
            assert_never(stride)
