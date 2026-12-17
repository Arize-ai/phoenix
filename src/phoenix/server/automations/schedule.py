"""Cron schedules for automations: validation and next-occurrence arithmetic.

Expressions are the standard five fields (minute, hour, day of month, month,
day of week), evaluated on the wall clock of the automation's time zone.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

# A leap day on a fixed weekday recurs at most every 28 years.
_MAX_SEARCH_DAYS = 366 * 28


class InvalidScheduleError(ValueError):
    """A cron expression or time zone that cannot be scheduled."""


@dataclass(frozen=True)
class _CronField:
    name: str
    minimum: int
    maximum: int


_MINUTE = _CronField(name="minute", minimum=0, maximum=59)
_HOUR = _CronField(name="hour", minimum=0, maximum=23)
_DAY_OF_MONTH = _CronField(name="day of month", minimum=1, maximum=31)
_MONTH = _CronField(name="month", minimum=1, maximum=12)
_DAY_OF_WEEK = _CronField(name="day of week", minimum=0, maximum=7)


@dataclass(frozen=True)
class CronSchedule:
    """A parsed cron expression bound to the time zone it is evaluated in."""

    minutes: frozenset[int]
    hours: frozenset[int]
    days_of_month: frozenset[int]
    months: frozenset[int]
    days_of_week: frozenset[int]
    """Cron numbering: 0 is Sunday."""
    is_day_of_month_restricted: bool
    is_day_of_week_restricted: bool
    time_zone: ZoneInfo

    def get_next_occurrence(self, *, after: datetime) -> datetime:
        """Return the first scheduled instant strictly later than ``after``, in UTC.

        Args:
            after: A timezone-aware instant.

        Raises:
            InvalidScheduleError: If the expression never matches a calendar date,
                such as February 30.
        """
        local_after = after.astimezone(self.time_zone).replace(tzinfo=None)
        sorted_hours = sorted(self.hours)
        sorted_minutes = sorted(self.minutes)
        candidate_date = local_after.date()
        for _ in range(_MAX_SEARCH_DAYS):
            if self._matches_date(candidate_date):
                for hour in sorted_hours:
                    for minute in sorted_minutes:
                        local_candidate = datetime(
                            candidate_date.year,
                            candidate_date.month,
                            candidate_date.day,
                            hour,
                            minute,
                        )
                        if local_candidate <= local_after:
                            continue
                        occurrence = local_candidate.replace(tzinfo=self.time_zone).astimezone(
                            timezone.utc
                        )
                        # A wall-clock time repeated or skipped by a DST change can
                        # map to an instant that is not after ``after``.
                        if occurrence > after:
                            return occurrence
            candidate_date += timedelta(days=1)
        raise InvalidScheduleError("The schedule never occurs.")

    def _matches_date(self, candidate_date: date) -> bool:
        if candidate_date.month not in self.months:
            return False
        matches_day_of_month = candidate_date.day in self.days_of_month
        matches_day_of_week = (candidate_date.isoweekday() % 7) in self.days_of_week
        # Standard cron: when both day fields are restricted, either may match.
        if self.is_day_of_month_restricted and self.is_day_of_week_restricted:
            return matches_day_of_month or matches_day_of_week
        return matches_day_of_month and matches_day_of_week


def parse_cron_schedule(*, cron_expression: str, time_zone: str) -> CronSchedule:
    """Parse a five-field cron expression and an IANA time zone name.

    Raises:
        InvalidScheduleError: If either value is malformed or the expression can
            never occur.
    """
    try:
        resolved_time_zone = ZoneInfo(time_zone)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise InvalidScheduleError(f"Unknown time zone: {time_zone!r}.") from exc
    fields = cron_expression.split()
    if len(fields) != 5:
        raise InvalidScheduleError(
            "A cron expression has five fields: minute, hour, day of month, month, day of week."
        )
    minute_field, hour_field, day_of_month_field, month_field, day_of_week_field = fields
    schedule = CronSchedule(
        minutes=_parse_field(minute_field, _MINUTE),
        hours=_parse_field(hour_field, _HOUR),
        days_of_month=_parse_field(day_of_month_field, _DAY_OF_MONTH),
        months=_parse_field(month_field, _MONTH),
        # Both 0 and 7 mean Sunday.
        days_of_week=frozenset(day % 7 for day in _parse_field(day_of_week_field, _DAY_OF_WEEK)),
        is_day_of_month_restricted=not day_of_month_field.startswith("*"),
        is_day_of_week_restricted=not day_of_week_field.startswith("*"),
        time_zone=resolved_time_zone,
    )
    schedule.get_next_occurrence(after=datetime.now(timezone.utc))
    return schedule


def _parse_field(expression: str, field: _CronField) -> frozenset[int]:
    values: set[int] = set()
    for term in expression.split(","):
        range_expression, separator, step_expression = term.partition("/")
        step = 1
        if separator:
            step = _parse_number(step_expression, field)
            if step < 1:
                raise InvalidScheduleError(f"The {field.name} step must be at least 1.")
        if range_expression == "*":
            start, end = field.minimum, field.maximum
        elif "-" in range_expression:
            start_expression, _, end_expression = range_expression.partition("-")
            start = _parse_number(start_expression, field)
            end = _parse_number(end_expression, field)
        else:
            start = _parse_number(range_expression, field)
            # "5/15" means "from 5, every 15".
            end = field.maximum if separator else start
        if not (field.minimum <= start <= end <= field.maximum):
            raise InvalidScheduleError(
                f"The {field.name} field accepts {field.minimum}-{field.maximum}; got {term!r}."
            )
        values.update(range(start, end + 1, step))
    return frozenset(values)


def _parse_number(expression: str, field: _CronField) -> int:
    if not (expression.isascii() and expression.isdecimal()):
        raise InvalidScheduleError(f"The {field.name} field has an invalid value: {expression!r}.")
    return int(expression)
