import { getLabelSegments } from "../ProjectEvaluatorTopLabelsPanel";

const getLabelColors = (labels: ReadonlyArray<string>) =>
  labels.map((label) => `color of ${label}`);

describe("getLabelSegments", () => {
  it("lists labels by frequency, then the results that aren't one label", () => {
    const segments = getLabelSegments({
      distribution: {
        evaluatedCount: 20,
        labelCounts: [
          { label: "polite", isOther: false, count: 3 },
          { label: "unused", isOther: false, count: 0 },
          { label: "rude", isOther: false, count: 9 },
          { label: "Other", isOther: true, count: 6 },
        ],
      },
      getLabelColors,
    });

    expect(
      segments.map(({ label, name, count }) => ({ label, name, count }))
    ).toEqual([
      { label: "rude", name: "rude", count: 9 },
      { label: "polite", name: "polite", count: 3 },
      { label: null, name: "Other labels (grouped)", count: 6 },
      { label: null, name: "(no label)", count: 2 },
    ]);
    expect(segments[0].color).toBe("color of rude");
  });

  it("has nothing to show when no result has a label", () => {
    expect(
      getLabelSegments({
        distribution: { evaluatedCount: 5, labelCounts: [] },
        getLabelColors,
      })
    ).toEqual([]);
  });
});
