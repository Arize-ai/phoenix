import { getSpanVolumeChangeText, summarizeSpanVolume } from "../spanVolume";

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
