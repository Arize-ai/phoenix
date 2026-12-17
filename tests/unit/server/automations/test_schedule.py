from datetime import datetime, timezone

import pytest

from phoenix.server.automations.schedule import InvalidScheduleError, parse_cron_schedule


def _utc(year: int, month: int, day: int, hour: int = 0, minute: int = 0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=timezone.utc)


def _get_next_occurrence(
    *,
    cron_expression: str,
    after: datetime,
    time_zone: str = "UTC",
) -> datetime:
    schedule = parse_cron_schedule(cron_expression=cron_expression, time_zone=time_zone)
    return schedule.get_next_occurrence(after=after)


class TestTimeZones:
    _WEEKDAYS_AT_NINE = "0 9 * * 1-5"

    @pytest.mark.parametrize(
        "after, expected_occurrence",
        [
            pytest.param(
                _utc(2026, 1, 8, 13, 59),
                _utc(2026, 1, 8, 14, 0),
                id="standard-time-nine-is-14-utc",
            ),
            pytest.param(
                _utc(2026, 7, 9, 12, 59),
                _utc(2026, 7, 9, 13, 0),
                id="daylight-time-nine-is-13-utc",
            ),
            pytest.param(
                _utc(2026, 3, 6, 14, 0),
                _utc(2026, 3, 9, 13, 0),
                id="weekend-with-the-spring-clock-change",
            ),
            pytest.param(
                _utc(2026, 10, 30, 13, 0),
                _utc(2026, 11, 2, 14, 0),
                id="weekend-with-the-autumn-clock-change",
            ),
        ],
    )
    def test_fires_at_nine_on_the_new_york_wall_clock(
        self,
        after: datetime,
        expected_occurrence: datetime,
    ) -> None:
        assert (
            _get_next_occurrence(
                cron_expression=self._WEEKDAYS_AT_NINE,
                time_zone="America/New_York",
                after=after,
            )
            == expected_occurrence
        )

    def test_skips_the_weekend(self) -> None:
        friday_after_nine = _utc(2026, 1, 9, 9, 0)
        assert _get_next_occurrence(
            cron_expression=self._WEEKDAYS_AT_NINE,
            after=friday_after_nine,
        ) == _utc(2026, 1, 12, 9, 0)

    def test_evaluates_the_day_of_week_in_the_schedule_time_zone(self) -> None:
        # 22:00 UTC on Sunday is already 09:00 on Monday in Auckland.
        assert _get_next_occurrence(
            cron_expression=self._WEEKDAYS_AT_NINE,
            time_zone="Pacific/Auckland",
            after=_utc(2026, 6, 6, 0, 0),
        ) == _utc(2026, 6, 7, 21, 0)

    def test_returns_the_occurrence_in_utc(self) -> None:
        occurrence = _get_next_occurrence(
            cron_expression=self._WEEKDAYS_AT_NINE,
            time_zone="America/New_York",
            after=_utc(2026, 1, 8),
        )
        assert occurrence.tzinfo == timezone.utc

    def test_a_wall_clock_time_skipped_by_the_spring_clock_change_fires_once_that_day(
        self,
    ) -> None:
        # 02:30 does not exist in New York on 2026-03-08; the clock goes from 01:59 to 03:00.
        first_occurrence = _get_next_occurrence(
            cron_expression="30 2 * * *",
            time_zone="America/New_York",
            after=_utc(2026, 3, 8, 6, 0),
        )
        assert first_occurrence == _utc(2026, 3, 8, 7, 30)
        assert _get_next_occurrence(
            cron_expression="30 2 * * *",
            time_zone="America/New_York",
            after=first_occurrence,
        ) == _utc(2026, 3, 9, 6, 30)

    def test_a_wall_clock_time_repeated_by_the_autumn_clock_change_fires_once_that_day(
        self,
    ) -> None:
        # 01:30 happens twice in New York on 2026-11-01: at 05:30 and at 06:30 UTC.
        first_occurrence = _get_next_occurrence(
            cron_expression="30 1 * * *",
            time_zone="America/New_York",
            after=_utc(2026, 11, 1, 4, 0),
        )
        assert first_occurrence == _utc(2026, 11, 1, 5, 30)
        assert _get_next_occurrence(
            cron_expression="30 1 * * *",
            time_zone="America/New_York",
            after=first_occurrence,
        ) == _utc(2026, 11, 2, 6, 30)


class TestMinuteSteps:
    @pytest.mark.parametrize(
        "after, expected_occurrence",
        [
            pytest.param(_utc(2026, 1, 1, 10, 7), _utc(2026, 1, 1, 10, 15), id="mid-interval"),
            pytest.param(
                _utc(2026, 1, 1, 10, 15),
                _utc(2026, 1, 1, 10, 30),
                id="on-an-occurrence-moves-to-the-next",
            ),
            pytest.param(_utc(2026, 1, 1, 10, 50), _utc(2026, 1, 1, 11, 0), id="rolls-the-hour"),
            pytest.param(_utc(2026, 12, 31, 23, 46), _utc(2027, 1, 1, 0, 0), id="rolls-the-year"),
        ],
    )
    def test_every_fifteen_minutes(self, after: datetime, expected_occurrence: datetime) -> None:
        assert (
            _get_next_occurrence(cron_expression="*/15 * * * *", after=after) == expected_occurrence
        )

    def test_a_step_from_a_start_value_runs_to_the_end_of_the_field(self) -> None:
        schedule = parse_cron_schedule(cron_expression="5/15 * * * *", time_zone="UTC")
        assert schedule.minutes == {5, 20, 35, 50}

    def test_seconds_within_an_occurrence_minute_do_not_repeat_it(self) -> None:
        after = datetime(2026, 1, 1, 10, 15, 30, tzinfo=timezone.utc)
        assert _get_next_occurrence(cron_expression="*/15 * * * *", after=after) == _utc(
            2026, 1, 1, 10, 30
        )


class TestDayOfMonthAndDayOfWeek:
    @pytest.mark.parametrize(
        "after, expected_occurrence",
        [
            pytest.param(_utc(2026, 1, 1), _utc(2026, 1, 2), id="a-friday-that-is-not-the-13th"),
            pytest.param(_utc(2026, 1, 9), _utc(2026, 1, 13), id="a-13th-that-is-not-a-friday"),
        ],
    )
    def test_either_field_matches_when_both_are_restricted(
        self,
        after: datetime,
        expected_occurrence: datetime,
    ) -> None:
        assert _get_next_occurrence(cron_expression="0 0 13 * 5", after=after) == (
            expected_occurrence
        )

    def test_only_the_day_of_month_matches_when_the_day_of_week_is_a_wildcard(self) -> None:
        assert _get_next_occurrence(
            cron_expression="0 0 13 * *",
            after=_utc(2026, 1, 1),
        ) == _utc(2026, 1, 13)

    def test_only_the_day_of_week_matches_when_the_day_of_month_is_a_wildcard(self) -> None:
        assert _get_next_occurrence(
            cron_expression="0 0 * * 5",
            after=_utc(2026, 1, 2),
        ) == _utc(2026, 1, 9)

    @pytest.mark.parametrize("sunday", ["0", "7"])
    def test_zero_and_seven_are_both_sunday(self, sunday: str) -> None:
        assert _get_next_occurrence(
            cron_expression=f"0 0 * * {sunday}",
            after=_utc(2026, 1, 1),
        ) == _utc(2026, 1, 4)


class TestLeapDay:
    def test_february_29_waits_for_the_next_leap_year(self) -> None:
        assert _get_next_occurrence(
            cron_expression="0 0 29 2 *",
            after=_utc(2026, 1, 1),
        ) == _utc(2028, 2, 29)

    def test_february_29_moves_to_the_following_leap_year_once_it_has_passed(self) -> None:
        assert _get_next_occurrence(
            cron_expression="0 0 29 2 *",
            after=_utc(2028, 2, 29),
        ) == _utc(2032, 2, 29)


class TestInvalidSchedules:
    @pytest.mark.parametrize(
        "cron_expression",
        [
            pytest.param("", id="empty"),
            pytest.param("* * * *", id="four-fields"),
            pytest.param("* * * * * *", id="six-fields"),
            pytest.param("@daily", id="macro"),
            pytest.param("60 * * * *", id="minute-above-range"),
            pytest.param("* 24 * * *", id="hour-above-range"),
            pytest.param("* * 0 * *", id="day-of-month-below-range"),
            pytest.param("* * 32 * *", id="day-of-month-above-range"),
            pytest.param("* * * 0 *", id="month-below-range"),
            pytest.param("* * * 13 *", id="month-above-range"),
            pytest.param("* * * * 8", id="day-of-week-above-range"),
            pytest.param("*/0 * * * *", id="zero-step"),
            pytest.param("*/ * * * *", id="empty-step"),
            pytest.param("1/ * * * *", id="empty-step-after-value"),
            pytest.param("\u0661 * * * *", id="non-ascii-digit"),
            pytest.param("30-10 * * * *", id="descending-range"),
            pytest.param("-1 * * * *", id="negative-value"),
            pytest.param("1,,2 * * * *", id="empty-list-term"),
            pytest.param("a * * * *", id="letters"),
            pytest.param("* * * JAN *", id="month-name"),
            pytest.param("* * * * MON", id="day-name"),
            pytest.param("0 0 30 2 *", id="february-30-never-occurs"),
            pytest.param("0 0 31 4,6,9,11 *", id="day-31-of-30-day-months-never-occurs"),
        ],
    )
    def test_rejects_an_invalid_cron_expression(self, cron_expression: str) -> None:
        with pytest.raises(InvalidScheduleError):
            parse_cron_schedule(cron_expression=cron_expression, time_zone="UTC")

    @pytest.mark.parametrize(
        "time_zone",
        [
            pytest.param("", id="empty"),
            pytest.param("Mars/Olympus_Mons", id="unknown-name"),
            pytest.param("EST5", id="unknown-abbreviation"),
            pytest.param("../../etc/passwd", id="path-traversal"),
            pytest.param("+02:00", id="utc-offset"),
        ],
    )
    def test_rejects_an_invalid_time_zone(self, time_zone: str) -> None:
        with pytest.raises(InvalidScheduleError):
            parse_cron_schedule(cron_expression="0 9 * * *", time_zone=time_zone)

    def test_names_the_field_and_its_range_in_the_error(self) -> None:
        with pytest.raises(InvalidScheduleError, match=r"hour field accepts 0-23"):
            parse_cron_schedule(cron_expression="0 24 * * *", time_zone="UTC")
