import { describe, expect, it } from "vitest";

import { getEvaluatorAnnotationName } from "../evaluatorAnnotationNames";

describe("getEvaluatorAnnotationName", () => {
  it("matches server annotation names for single and multiple outputs", () => {
    expect(
      getEvaluatorAnnotationName({
        evaluatorName: "judge",
        outputName: "quality",
        outputCount: 1,
      })
    ).toBe("judge");
    expect(
      getEvaluatorAnnotationName({
        evaluatorName: "judge",
        outputName: "quality",
        outputCount: 2,
      })
    ).toBe("judge.quality");
  });
});
