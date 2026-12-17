import { describe, expect, it } from "vitest";

import {
  DEFAULT_SCHEDULE,
  getCronExpressionError,
  getNextRunDate,
  toCronExpression,
  toSchedule,
} from "../scheduleUtils";

describe("toSchedule", () => {
  it("reads the top of every hour as the hourly preset", () => {
    expect(toSchedule("0 * * * *").frequency).toBe("HOURLY");
  });

  it("reads a fixed time on every day as the daily preset", () => {
    expect(toSchedule("30 14 * * *")).toMatchObject({
      frequency: "DAILY",
      time: "14:30",
    });
  });

  it("reads a fixed time from Monday to Friday as the weekdays preset", () => {
    expect(toSchedule("5 7 * * 1-5")).toMatchObject({
      frequency: "WEEKDAYS",
      time: "07:05",
    });
  });

  it("reads a fixed time on one day of the week as the weekly preset", () => {
    expect(toSchedule("15 8 * * 3")).toMatchObject({
      frequency: "WEEKLY",
      time: "08:15",
      dayOfWeek: 3,
    });
  });

  it("reads day of week 7 as Sunday", () => {
    expect(toSchedule("0 9 * * 7")).toMatchObject({
      frequency: "WEEKLY",
      dayOfWeek: 0,
    });
  });

  it("ignores surrounding and repeated whitespace", () => {
    expect(toSchedule("  0   9 * * 1-5 ")).toMatchObject({
      frequency: "WEEKDAYS",
      time: "09:00",
    });
  });

  it.each([
    { cronExpression: "*/15 9-17 * * 1-5", reason: "a step and a range" },
    { cronExpression: "5 * * * *", reason: "hourly, off the hour" },
    { cronExpression: "0 9 1 * *", reason: "a day of the month" },
    { cronExpression: "0 9 * 6 *", reason: "a month" },
    { cronExpression: "0 9 * * 1,3", reason: "a list of week days" },
    { cronExpression: "0 9 * * 2-4", reason: "a range other than 1-5" },
    { cronExpression: "0 25 * * *", reason: "an hour that is not a time" },
    { cronExpression: "0 9 * *", reason: "four fields" },
  ])(
    "keeps $cronExpression as a custom expression ($reason)",
    ({ cronExpression }) => {
      expect(toSchedule(cronExpression)).toMatchObject({
        frequency: "CUSTOM",
        cronExpression,
      });
    }
  );

  it("reads the default schedule's own expression back as the default schedule", () => {
    expect(toSchedule(DEFAULT_SCHEDULE.cronExpression)).toEqual(
      DEFAULT_SCHEDULE
    );
  });
});

describe("toCronExpression", () => {
  it.each([
    { frequency: "HOURLY", cronExpression: "0 * * * *" },
    { frequency: "DAILY", cronExpression: "30 14 * * *" },
    { frequency: "WEEKDAYS", cronExpression: "5 7 * * 1-5" },
    { frequency: "WEEKLY", cronExpression: "15 8 * * 3" },
    { frequency: "WEEKLY", cronExpression: "0 0 * * 0" },
    { frequency: "CUSTOM", cronExpression: "*/15 9-17 * * 1-5" },
    { frequency: "CUSTOM", cronExpression: "0 0 29 2 *" },
  ])(
    "round-trips $cronExpression through the $frequency schedule",
    ({ frequency, cronExpression }) => {
      const schedule = toSchedule(cronExpression);
      expect(schedule.frequency).toBe(frequency);
      expect(toCronExpression(schedule)).toBe(cronExpression);
    }
  );

  it("builds the expression of a preset from its time and day, not from a stale expression", () => {
    const weekdaysAtNine = toSchedule("0 9 * * 1-5");
    expect(
      toCronExpression({ ...weekdaysAtNine, frequency: "DAILY", time: "18:45" })
    ).toBe("45 18 * * *");
    expect(
      toCronExpression({
        ...weekdaysAtNine,
        frequency: "WEEKLY",
        time: "06:00",
        dayOfWeek: 6,
      })
    ).toBe("0 6 * * 6");
    expect(toCronExpression({ ...weekdaysAtNine, frequency: "HOURLY" })).toBe(
      "0 * * * *"
    );
  });

  it("trims a custom expression", () => {
    expect(
      toCronExpression({
        ...DEFAULT_SCHEDULE,
        frequency: "CUSTOM",
        cronExpression: "  */5 * * * *  ",
      })
    ).toBe("*/5 * * * *");
  });

  it("turns the default schedule into weekdays at nine", () => {
    expect(toCronExpression(DEFAULT_SCHEDULE)).toBe("0 9 * * 1-5");
  });
});

describe("getCronExpressionError", () => {
  it.each(["0 9 * * 1-5", "*/15 * * * *", "0 0 29 2 *", "  0 9 * * *  "])(
    "accepts %j",
    (cronExpression) => {
      expect(getCronExpressionError(cronExpression)).toBeNull();
    }
  );

  it.each(["", "0 9 * *", "0 9 * * * *", "@daily"])(
    "asks for five fields when given %j",
    (cronExpression) => {
      expect(getCronExpressionError(cronExpression)).toBe(
        "Enter five fields: minute, hour, day of month, month, day of week"
      );
    }
  );

  it.each([
    { cronExpression: "60 * * * *", reason: "a minute out of range" },
    { cronExpression: "0 24 * * *", reason: "an hour out of range" },
    { cronExpression: "0 9 * 13 *", reason: "a month out of range" },
    { cronExpression: "0 9 * * 8", reason: "a week day out of range" },
    { cronExpression: "a b c d e", reason: "letters" },
    { cronExpression: "*/0 * * * *", reason: "a zero step" },
    { cronExpression: "0 0 30 2 *", reason: "a date that never occurs" },
  ])("rejects $cronExpression ($reason)", ({ cronExpression }) => {
    expect(getCronExpressionError(cronExpression)).toEqual(expect.any(String));
  });
});

describe("getNextRunDate", () => {
  const now = new Date("2026-06-02T12:00:00Z");

  it.each([
    { timeZone: "UTC", nextRun: "2026-06-03T09:00:00.000Z" },
    { timeZone: "Asia/Tokyo", nextRun: "2026-06-03T00:00:00.000Z" },
    { timeZone: "America/Los_Angeles", nextRun: "2026-06-02T16:00:00.000Z" },
  ])("finds the next 09:00 on the $timeZone clock", ({ timeZone, nextRun }) => {
    expect(
      getNextRunDate({ cronExpression: "0 9 * * *", timeZone, now })
    ).toEqual(new Date(nextRun));
  });

  it.each([
    {
      season: "standard time",
      now: "2026-01-09T15:00:00Z",
      nextRun: "2026-01-12T14:00:00.000Z",
    },
    {
      season: "daylight saving time",
      now: "2026-07-10T15:00:00Z",
      nextRun: "2026-07-13T13:00:00.000Z",
    },
  ])(
    "follows the New York clock over a weekend in $season",
    ({ now, nextRun }) => {
      expect(
        getNextRunDate({
          cronExpression: "0 9 * * 1-5",
          timeZone: "America/New_York",
          now: new Date(now),
        })
      ).toEqual(new Date(nextRun));
    }
  );

  it("moves to the following occurrence when now is an occurrence", () => {
    expect(
      getNextRunDate({
        cronExpression: "*/15 * * * *",
        timeZone: "UTC",
        now: new Date("2026-06-02T12:15:00Z"),
      })
    ).toEqual(new Date("2026-06-02T12:30:00.000Z"));
  });

  it("returns null for an expression that cannot be scheduled", () => {
    expect(
      getNextRunDate({ cronExpression: "61 * * * *", timeZone: "UTC", now })
    ).toBeNull();
  });

  it("returns null for an unknown time zone", () => {
    expect(
      getNextRunDate({
        cronExpression: "0 9 * * *",
        timeZone: "Mars/Olympus_Mons",
        now,
      })
    ).toBeNull();
  });
});
