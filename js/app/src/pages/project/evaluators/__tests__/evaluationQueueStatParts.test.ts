import { getNetPerHour } from "../evaluationQueueStatParts";

describe("getNetPerHour", () => {
  it("is added minus completed, signed", () => {
    expect(
      getNetPerHour({
        addedPerMinute: 2,
        completedPerMinute: 1,
        removedPerMinute: 0,
      }).formatted
    ).toBe("+60");
    expect(
      getNetPerHour({
        addedPerMinute: 1,
        completedPerMinute: 2,
        removedPerMinute: 0,
      }).formatted
    ).toBe("−60");
  });

  it("counts cleared evaluations as leaving the queue", () => {
    expect(
      getNetPerHour({
        addedPerMinute: 2,
        completedPerMinute: 0.5,
        removedPerMinute: 1.5,
      })
    ).toEqual({ netPerHour: 0, formatted: "0" });
  });

  it("marks the net as a lower bound once added is at the cap", () => {
    expect(
      getNetPerHour({
        addedPerMinute: 1_000_000 / 60,
        completedPerMinute: 1_000,
        removedPerMinute: 0,
      })
    ).toEqual({ netPerHour: 940_000, formatted: "940,000+" });
  });
});
