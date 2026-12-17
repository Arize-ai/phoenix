import { describe, expect, it } from "vitest";

import { formatRunDuration, getRunHeadline } from "../automationRunFormat";

describe("getRunHeadline", () => {
  it("takes the text of the first markdown heading", () => {
    expect(
      getRunHeadline(
        "## Error rate doubled overnight\n\nTimeouts in the payment step.\n\n## Next step\nRoll back."
      )
    ).toBe("Error rate doubled overnight");
  });

  it("prefers a heading over text that comes before it", () => {
    expect(
      getRunHeadline("I looked at 240 traces.\n\n### Latency is up 30%")
    ).toBe("Latency is up 30%");
  });

  it.each(["#", "##", "###", "####", "#####", "######"])(
    "reads a level %s heading",
    (marker) => {
      expect(getRunHeadline(`${marker} All clear`)).toBe("All clear");
    }
  );

  it("removes emphasis and code markers from the heading", () => {
    expect(getRunHeadline("## **Timeouts** in `checkout`, *again*")).toBe(
      "Timeouts in checkout, again"
    );
  });

  it("keeps underscores inside names", () => {
    expect(
      getRunHeadline("## _Errors_ doubled in checkout_service (llm_call spans)")
    ).toBe("Errors doubled in checkout_service (llm_call spans)");
  });

  it("falls back to the first non-empty line when there is no heading", () => {
    expect(
      getRunHeadline("\n\n  Nothing notable since the last run.  \nDetails.")
    ).toBe("Nothing notable since the last run.");
  });

  it("does not read a hash without a following space as a heading", () => {
    expect(getRunHeadline("#1 issue: timeouts\n\nMore detail.")).toBe(
      "#1 issue: timeouts"
    );
  });

  it.each([null, undefined, "", "   \n\n  "])(
    "returns null for %j",
    (summary) => {
      expect(getRunHeadline(summary)).toBeNull();
    }
  );
});

describe("formatRunDuration", () => {
  const startedAt = "2026-06-02T09:00:00.000Z";

  it.each([
    { finishedAt: "2026-06-02T09:00:00.000Z", duration: "0s" },
    { finishedAt: "2026-06-02T09:00:42.000Z", duration: "42s" },
    { finishedAt: "2026-06-02T09:00:59.400Z", duration: "59s" },
    { finishedAt: "2026-06-02T09:01:00.000Z", duration: "1m 00s" },
    { finishedAt: "2026-06-02T09:03:05.000Z", duration: "3m 05s" },
    { finishedAt: "2026-06-02T09:10:00.000Z", duration: "10m 00s" },
  ])(
    "formats a run that finished at $finishedAt as $duration",
    ({ finishedAt, duration }) => {
      expect(formatRunDuration({ startedAt, finishedAt })).toBe(duration);
    }
  );

  it("rounds to the nearest second across the minute boundary", () => {
    expect(
      formatRunDuration({ startedAt, finishedAt: "2026-06-02T09:00:59.600Z" })
    ).toBe("1m 00s");
  });

  it.each([null, undefined])(
    "measures a run that has not finished (finishedAt %j) up to now",
    (finishedAt) => {
      expect(
        formatRunDuration({
          startedAt,
          finishedAt,
          now: Date.parse("2026-06-02T09:01:30.000Z"),
        })
      ).toBe("1m 30s");
    }
  );

  it("ignores now once the run has finished", () => {
    expect(
      formatRunDuration({
        startedAt,
        finishedAt: "2026-06-02T09:00:42.000Z",
        now: Date.parse("2026-06-02T12:00:00.000Z"),
      })
    ).toBe("42s");
  });

  it("does not go negative when the end precedes the start", () => {
    expect(
      formatRunDuration({ startedAt, finishedAt: "2026-06-02T08:59:58.000Z" })
    ).toBe("0s");
  });
});
