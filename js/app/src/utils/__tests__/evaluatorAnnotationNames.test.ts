import { describe, expect, it } from "vitest";

import {
  getEvaluatorAnnotationName,
  getEvaluatorOutputName,
} from "../evaluatorAnnotationNames";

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

describe("getEvaluatorOutputName", () => {
  it("drops the evaluator's name from an output's annotation only", () => {
    expect(
      getEvaluatorOutputName({
        evaluatorName: "judge",
        annotationName: "judge.quality",
      })
    ).toBe("quality");
    expect(
      getEvaluatorOutputName({
        evaluatorName: "judge",
        annotationName: "judge",
      })
    ).toBe("judge");
  });
});
