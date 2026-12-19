import {
  getUsageQueryVariables,
  getUsageTimeRanges,
  parseUsageTimeRangeKey,
} from "../usageTimeRange";

describe("parseUsageTimeRangeKey", () => {
  it.each(["7d", "30d", "90d"] as const)("reads %s", (key) => {
    expect(parseUsageTimeRangeKey(key)).toBe(key);
  });

  it.each([null, "", "1y", "30"])("falls back to 30d for %s", (value) => {
    expect(parseUsageTimeRangeKey(value)).toBe("30d");
  });
});

describe("getUsageTimeRanges", () => {
  it("covers whole local days ending with today, and the same length before", () => {
    const now = new Date(2026, 11, 18, 15, 30);

    const { current, previous } = getUsageTimeRanges({ numDays: 7, now });

    expect(current.start).toEqual(new Date(2026, 11, 12));
    expect(current.end).toEqual(new Date(2026, 11, 19));
    expect(previous.start).toEqual(new Date(2026, 11, 5));
    expect(previous.end).toEqual(current.start);
  });
});

describe("getUsageQueryVariables", () => {
  it("counts spans from the start of the previous period in daily bins", () => {
    const timeRanges = getUsageTimeRanges({
      numDays: 30,
      now: new Date(2026, 11, 18, 15, 30),
    });

    const variables = getUsageQueryVariables({
      timeRanges,
      utcOffsetMinutes: -300,
    });

    expect(variables).toEqual({
      timeRange: {
        start: timeRanges.current.start.toISOString(),
        end: timeRanges.current.end.toISOString(),
      },
      spanCountTimeRange: {
        start: timeRanges.previous.start.toISOString(),
        end: timeRanges.current.end.toISOString(),
      },
      timeBinConfig: { scale: "DAY", utcOffsetMinutes: -300 },
    });
  });
});
