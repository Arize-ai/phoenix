import { describe, expect, it } from "vitest";

import type { ProjectEvaluatorResultAnnotation } from "@phoenix/hooks/useProjectEvaluatorResultAnnotations";
import { getColumns } from "@phoenix/pages/project/evaluators/ProjectEvaluatorEvaluations";

const DECISION_RESULTS: ProjectEvaluatorResultAnnotation[] = [
  { name: "response-review.addresses_request", config: undefined },
  { name: "response-review.next_action", config: undefined },
  { name: "response-review.risk", config: undefined },
];

function listHeaders({
  evaluatorName,
  resultAnnotations,
  hasExplanations,
}: {
  evaluatorName: string;
  resultAnnotations: ReadonlyArray<ProjectEvaluatorResultAnnotation>;
  hasExplanations: boolean;
}) {
  return getColumns({
    evaluatorName,
    evaluationTarget: "TRACE",
    resultAnnotations,
    hasExplanations,
    targetPath: () => "",
    evaluatorTracePath: () => "",
  }).map((column) => column.header);
}

describe("getColumns", () => {
  it("names each result of a multi-output evaluator by its output alone", () => {
    expect(
      listHeaders({
        evaluatorName: "response-review",
        resultAnnotations: DECISION_RESULTS,
        hasExplanations: false,
      })
    ).toEqual([
      "addresses_request",
      "next_action",
      "risk",
      "trace",
      "trace start",
      "",
    ]);
  });

  it("names a single-output evaluator's result after the evaluator", () => {
    expect(
      listHeaders({
        evaluatorName: "harmfulness",
        resultAnnotations: [{ name: "harmfulness", config: undefined }],
        hasExplanations: true,
      })
    ).toEqual(["harmfulness", "explanation", "trace", "trace start", ""]);
  });

  it("shows the explanation after the primary result only when a result has one", () => {
    expect(
      listHeaders({
        evaluatorName: "response-review",
        resultAnnotations: DECISION_RESULTS,
        hasExplanations: true,
      }).slice(0, 2)
    ).toEqual(["addresses_request", "explanation"]);
    expect(
      listHeaders({
        evaluatorName: "harmfulness",
        resultAnnotations: [{ name: "harmfulness", config: undefined }],
        hasExplanations: false,
      })
    ).not.toContain("explanation");
  });
});
