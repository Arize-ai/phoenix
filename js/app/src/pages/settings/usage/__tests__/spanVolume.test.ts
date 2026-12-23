import { createDateFormatter } from "@phoenix/utils/timeFormatUtils";

import {
  getSpanVolumeBinMidpoint,
  getSpanVolumeChangeText,
  summarizeSpanVolume,
} from "../spanVolume";

describe("summarizeSpanVolume", () => {
  it("splits the series at the start of the current period", () => {
    const summary = summarizeSpanVolume({
      currentStart: new Date("2026-12-03T00:00:00Z"),
      data: [
        { timestamp: "2026-12-04T00:00:00+00:00", totalCount: 40 },
        { timestamp: "2026-12-01T00:00:00+00:00", totalCount: 10 },
        { timestamp: "2026-12-02T00:00:00+00:00", totalCount: null },
        { timestamp: "2026-12-03T00:00:00+00:00", totalCount: null },
      ],
    });

    expect(summary).toEqual({
      dailySpans: [
        { timestamp: Date.parse("2026-12-03T00:00:00Z"), numSpans: 0 },
        { timestamp: Date.parse("2026-12-04T00:00:00Z"), numSpans: 40 },
      ],
      numSpans: 40,
      numSpansBefore: 10,
    });
  });

  it("keeps the first day in the current period across a daylight saving change", () => {
    // Local midnight on March 3 is 05:00 UTC before the change, while the
    // daily bins use the offset after it and start at 04:00 UTC.
    const summary = summarizeSpanVolume({
      currentStart: new Date("2026-03-03T05:00:00Z"),
      data: [
        { timestamp: "2026-03-02T04:00:00+00:00", totalCount: 10 },
        { timestamp: "2026-03-03T04:00:00+00:00", totalCount: 20 },
        { timestamp: "2026-03-04T04:00:00+00:00", totalCount: 30 },
      ],
    });

    expect(summary.dailySpans.map(({ numSpans }) => numSpans)).toEqual([
      20, 30,
    ]);
    expect(summary.numSpansBefore).toBe(10);
  });
});

describe("getSpanVolumeBinMidpoint", () => {
  it("falls on the day the bin reports across a daylight saving change", () => {
    // The bins use the offset after the change, so the bin of March 3 starts
    // at 04:00 UTC, which is 23:00 on March 2 in New York before the change.
    const binStartTimestamp = Date.parse("2026-03-03T04:00:00Z");
    const formatDate = createDateFormatter({
      locale: "en-US",
      timeZone: "America/New_York",
    });

    expect(formatDate(new Date(binStartTimestamp))).toBe("Mar 2, 2026");
    expect(formatDate(getSpanVolumeBinMidpoint(binStartTimestamp))).toBe(
      "Mar 3, 2026"
    );
  });
});

describe("getSpanVolumeChangeText", () => {
  it.each([
    [4_300_000, 1_900_000, "up from 1.9M the 30 days before"],
    [1_000, 2_500, "down from 2.5K the 30 days before"],
    [10, 10, "the same as the 30 days before"],
    [10, 0, "none the 30 days before"],
  ])("describes %d spans after %d", (numSpans, numSpansBefore, expected) => {
    expect(
      getSpanVolumeChangeText({ numSpans, numSpansBefore, numDays: 30 })
    ).toBe(expected);
  });
});
