import { describe, expect, it } from "vitest";

import {
  ONE_DAY_MS,
  ONE_HOUR_MS,
  ONE_MINUTE_MS,
} from "@phoenix/constants/timeConstants";

import {
  createDateFormatter,
  createFullTimeFormatter,
  createRelativeShortFormatter,
  createRelativeTimeFormatter,
  createShortTimeFormatter,
  createTimeRangeFormatter,
  formatElapsedShort,
  getLocaleDateFormatPattern,
} from "../timeFormatUtils";

describe("timeFormatUtils", () => {
  const LOCALE = "en-US";
  const TIMEZONE = "UTC";

  describe("createFullTimeFormatter", () => {
    it.each([
      {
        date: new Date("2023-09-04T15:30:45Z"),
        expected: "09/04/2023, 03:30:45 PM",
      },
      {
        date: new Date("2023-09-04T00:00:00Z"),
        expected: "09/04/2023, 12:00:00 AM",
      },
      {
        date: new Date("2023-09-04T12:00:00Z"),
        expected: "09/04/2023, 12:00:00 PM",
      },
      {
        date: new Date("2024-02-29T10:15:30Z"),
        expected: "02/29/2024, 10:15:30 AM",
      },
      {
        date: new Date("2023-12-31T23:59:59Z"),
        expected: "12/31/2023, 11:59:59 PM",
      },
      {
        date: new Date("2023-01-01T00:00:00Z"),
        expected: "01/01/2023, 12:00:00 AM",
      },
    ])("should format $date as $expected", ({ date, expected }) => {
      const formatter = createFullTimeFormatter({
        locale: LOCALE,
        timeZone: TIMEZONE,
      });
      expect(formatter(date)).toBe(expected);
    });

    it("should respect different timezones", () => {
      const date = new Date("2023-09-04T15:30:45Z");
      const utcFormatter = createFullTimeFormatter({
        locale: LOCALE,
        timeZone: "UTC",
      });
      const estFormatter = createFullTimeFormatter({
        locale: LOCALE,
        timeZone: "America/New_York",
      });

      expect(utcFormatter(date)).toBe("09/04/2023, 03:30:45 PM");
      expect(estFormatter(date)).toBe("09/04/2023, 11:30:45 AM");
    });

    it.each([
      {
        locale: "en-US",
        expected: "09/04/2023, 03:30:45 PM",
      },
      {
        locale: "en-GB",
        expected: "04/09/2023, 03:30:45 pm",
      },
      {
        locale: "de-DE",
        expected: "04.09.2023, 03:30:45 PM",
      },
      {
        locale: "fr-FR",
        expected: "04/09/2023 03:30:45 PM",
      },
      {
        locale: "ja-JP",
        expected: "2023/09/04 午後03:30:45",
      },
    ])(
      "should format date according to $locale locale",
      ({ locale, expected }) => {
        const date = new Date("2023-09-04T15:30:45Z");
        const formatter = createFullTimeFormatter({
          locale,
          timeZone: TIMEZONE,
        });

        expect(formatter(date)).toBe(expected);
      }
    );
  });

  describe("createShortTimeFormatter", () => {
    it.each([
      {
        date: new Date("2023-09-04T15:30:45Z"),
        expected: "03:30 PM",
      },
      {
        date: new Date("2023-09-04T00:00:00Z"),
        expected: "12:00 AM",
      },
      {
        date: new Date("2023-09-04T12:00:00Z"),
        expected: "12:00 PM",
      },
      {
        date: new Date("2023-09-04T23:59:59Z"),
        expected: "11:59 PM",
      },
      {
        date: new Date("2023-09-04T01:15:00Z"),
        expected: "01:15 AM",
      },
    ])("should format $date as $expected", ({ date, expected }) => {
      const formatter = createShortTimeFormatter({
        locale: LOCALE,
        timeZone: TIMEZONE,
      });
      expect(formatter(date)).toBe(expected);
    });

    it("should respect different timezones", () => {
      const date = new Date("2023-09-04T15:30:00Z");
      const utcFormatter = createShortTimeFormatter({
        locale: LOCALE,
        timeZone: "UTC",
      });
      const estFormatter = createShortTimeFormatter({
        locale: LOCALE,
        timeZone: "America/New_York",
      });

      expect(utcFormatter(date)).toBe("03:30 PM");
      expect(estFormatter(date)).toBe("11:30 AM");
    });
  });

  describe("createDateFormatter", () => {
    it.each([
      {
        date: new Date("2099-01-01T00:00:00Z"),
        expected: "Jan 1, 2099",
      },
      {
        date: new Date("2023-09-04T23:59:59Z"),
        expected: "Sep 4, 2023",
      },
    ])("should format $date as $expected", ({ date, expected }) => {
      const formatter = createDateFormatter({
        locale: LOCALE,
        timeZone: TIMEZONE,
      });
      expect(formatter(date)).toBe(expected);
    });

    it("should respect different timezones", () => {
      const date = new Date("2099-01-01T00:00:00Z");
      const estFormatter = createDateFormatter({
        locale: LOCALE,
        timeZone: "America/New_York",
      });
      expect(estFormatter(date)).toBe("Dec 31, 2098");
    });
  });

  describe("createTimeRangeFormatter", () => {
    it.each([
      {
        name: "complete range",
        start: new Date("2023-09-04T10:00:00Z"),
        end: new Date("2023-09-04T15:00:00Z"),
        expected: "09/04/2023, 10:00 AM - 09/04/2023, 03:00 PM",
      },
      {
        name: "open-ended range with only start",
        start: new Date("2023-09-04T10:00:00Z"),
        end: null,
        expected: "From 09/04/2023, 10:00 AM",
      },
      {
        name: "open-ended range with only end",
        start: null,
        end: new Date("2023-09-04T15:00:00Z"),
        expected: "Until 09/04/2023, 03:00 PM",
      },
      {
        name: "unbounded range",
        start: null,
        end: null,
        expected: "All Time",
      },
    ])("should format $name correctly", ({ start, end, expected }) => {
      const formatter = createTimeRangeFormatter({
        locale: LOCALE,
        timeZone: TIMEZONE,
      });
      expect(formatter({ start, end })).toBe(expected);
    });
  });

  describe("createRelativeTimeFormatter", () => {
    const baseDate = new Date("2026-03-24T20:00:00Z");

    it("uses the display timezone day and time of day", () => {
      const formatter = createRelativeTimeFormatter({
        locale: "en-US",
        timeZone: "UTC",
      });
      expect(
        formatter({ date: new Date("2026-03-24T11:31:00Z"), baseDate })
      ).toBe("today at 11:31 AM");
    });

    it("computes the day bucket in the display timezone, not the runtime timezone", () => {
      const instant = new Date("2026-03-24T02:30:00Z");
      const utcFormatter = createRelativeTimeFormatter({
        locale: "en-US",
        timeZone: "UTC",
      });
      const losAngelesFormatter = createRelativeTimeFormatter({
        locale: "en-US",
        timeZone: "America/Los_Angeles",
      });
      const baseDate = new Date("2026-03-24T20:00:00Z");
      expect(utcFormatter({ date: instant, baseDate })).toBe(
        "today at 2:30 AM"
      );
      expect(losAngelesFormatter({ date: instant, baseDate })).toBe(
        "yesterday at 7:30 PM"
      );
    });

    it("formats an older date relative to the display timezone", () => {
      const formatter = createRelativeTimeFormatter({
        locale: "en-US",
        timeZone: "UTC",
      });
      expect(
        formatter({ date: new Date("2026-03-19T10:00:00Z"), baseDate })
      ).toBe("last Thursday at 10:00 AM");
    });
  });

  describe("createRelativeShortFormatter", () => {
    const NOW = new Date("2026-03-24T14:30:00Z").getTime();
    const formatter = createRelativeShortFormatter({
      locale: "en-US",
      timeZone: "UTC",
    });

    it("returns an empty string for timestamp 0", () => {
      expect(formatter({ timestamp: 0, now: NOW })).toBe("");
    });

    it("returns the display timezone clock time for ages under 6 hours", () => {
      const fiveMinutesAgo = NOW - 5 * ONE_MINUTE_MS;
      expect(formatter({ timestamp: fiveMinutesAgo, now: NOW })).toBe(
        "2:25 PM"
      );
    });

    it("formats the time of day in the display timezone, not the runtime one", () => {
      const losAngelesFormatter = createRelativeShortFormatter({
        locale: "en-US",
        timeZone: "America/Los_Angeles",
      });
      const fiveMinutesAgo = NOW - 5 * ONE_MINUTE_MS;
      expect(losAngelesFormatter({ timestamp: fiveMinutesAgo, now: NOW })).toBe(
        "7:25 AM"
      );
    });

    it("returns hours at exactly the 6-hour boundary", () => {
      const sixHoursAgo = NOW - 6 * ONE_HOUR_MS;
      expect(formatter({ timestamp: sixHoursAgo, now: NOW })).toBe("6h");
    });

    it("returns whole hours between 6 and 24 hours", () => {
      expect(formatter({ timestamp: NOW - 8 * ONE_HOUR_MS, now: NOW })).toBe(
        "8h"
      );
      expect(formatter({ timestamp: NOW - 12 * ONE_HOUR_MS, now: NOW })).toBe(
        "12h"
      );
      expect(formatter({ timestamp: NOW - 23 * ONE_HOUR_MS, now: NOW })).toBe(
        "23h"
      );
    });

    it("returns days at exactly the 24-hour boundary", () => {
      const oneDayAgo = NOW - ONE_DAY_MS;
      expect(formatter({ timestamp: oneDayAgo, now: NOW })).toBe("1d");
    });

    it("returns whole days beyond 24 hours", () => {
      expect(formatter({ timestamp: NOW - 2 * ONE_DAY_MS, now: NOW })).toBe(
        "2d"
      );
      expect(formatter({ timestamp: NOW - 30 * ONE_DAY_MS, now: NOW })).toBe(
        "30d"
      );
    });

    it("truncates partial hours and days (does not round)", () => {
      const hourOffset = 8 * ONE_HOUR_MS + 59 * ONE_MINUTE_MS;
      expect(formatter({ timestamp: NOW - hourOffset, now: NOW })).toBe("8h");
      const dayOffset = 2 * ONE_DAY_MS + 23 * ONE_HOUR_MS;
      expect(formatter({ timestamp: NOW - dayOffset, now: NOW })).toBe("2d");
    });
  });

  describe("getLocaleDateFormatPattern", () => {
    it.each([
      {
        locale: "en-US",
        expected: "mm/dd/yyyy",
      },
      {
        locale: "en-GB",
        expected: "dd/mm/yyyy",
      },
      {
        locale: "de-DE",
        expected: "dd.mm.yyyy",
      },
      {
        locale: "fr-FR",
        expected: "dd/mm/yyyy",
      },
      {
        locale: "ja-JP",
        expected: "yyyy/mm/dd",
      },
    ])("should format $locale as $expected", ({ locale, expected }) => {
      const pattern = getLocaleDateFormatPattern(locale);
      expect(pattern).toBe(expected);
    });

    it("should return consistent pattern for the same locale", () => {
      const pattern1 = getLocaleDateFormatPattern("en-US");
      const pattern2 = getLocaleDateFormatPattern("en-US");

      expect(pattern1).toBe(pattern2);
    });
  });

  describe("formatElapsedShort", () => {
    it("shows the largest whole unit elapsed", () => {
      const now = Date.parse("2026-10-01T12:00:00Z");
      expect(formatElapsedShort({ since: "2026-10-01T11:59:30Z", now })).toBe(
        "<1m"
      );
      expect(formatElapsedShort({ since: "2026-10-01T11:48:00Z", now })).toBe(
        "12m"
      );
      expect(formatElapsedShort({ since: "2026-10-01T09:00:00Z", now })).toBe(
        "3h"
      );
      expect(formatElapsedShort({ since: "2026-09-29T11:00:00Z", now })).toBe(
        "2d"
      );
    });
  });
});
