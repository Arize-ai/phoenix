import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter } from "react-router";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts";
import type { ProjectEvaluatorResultAnnotation } from "@phoenix/hooks/useProjectEvaluatorResultAnnotations";
import {
  type EvaluationRow,
  getColumns,
} from "@phoenix/pages/project/evaluators/ProjectEvaluatorEvaluations";

installTestMatchMedia();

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

describe("result cells", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  it("shows a secondary output's explanation when the primary has none", async () => {
    const row: EvaluationRow = {
      id: "evaluation-1",
      startTime: "2026-12-11T16:00:00.000Z",
      target: { __typename: "%other" },
      targetLink: null,
      evaluatorTraceId: null,
      resultsByName: new Map([
        [
          "response-review.addresses_request",
          {
            name: "response-review.addresses_request",
            label: "true",
            score: 0.9,
            explanation: null,
            annotatorKind: "LLM",
            updatedAt: "2026-12-11T16:00:00.000Z",
            decision: null,
          },
        ],
        [
          "response-review.next_action",
          {
            name: "response-review.next_action",
            label: "escalate",
            score: 0,
            explanation: "The customer asked for a refund above the limit.",
            annotatorKind: "LLM",
            updatedAt: "2026-12-11T16:00:00.000Z",
            decision: null,
          },
        ],
      ]),
    };
    const nextActionColumn = getColumns({
      evaluatorName: "response-review",
      evaluationTarget: "TRACE",
      resultAnnotations: DECISION_RESULTS,
      hasExplanations: false,
      targetPath: () => "",
      evaluatorTracePath: () => "",
    }).find((column) => column.id === "result:response-review.next_action");
    const renderCell = nextActionColumn?.cell;
    if (typeof renderCell !== "function") {
      throw new Error("The next_action column renders no cell");
    }
    act(() => {
      root.render(
        <ThemeProvider>
          <MemoryRouter>
            {renderCell({
              row: { original: row },
            } as unknown as Parameters<typeof renderCell>[0])}
          </MemoryRouter>
        </ThemeProvider>
      );
    });
    expect(document.body.textContent).not.toContain("refund above the limit");
    await userEvent.setup().tab();
    await expect
      .poll(() => document.body.textContent)
      .toContain("The customer asked for a refund above the limit.");
  });

  it("links each button to its own trace, with no Eval button when the evaluation was not traced", () => {
    const actionsColumn = getColumns({
      evaluatorName: "harmfulness",
      evaluationTarget: "TRACE",
      resultAnnotations: [{ name: "harmfulness", config: undefined }],
      hasExplanations: false,
      targetPath: (targetLink) =>
        targetLink.kind === "trace"
          ? `/evaluations/${targetLink.traceId}`
          : `/evaluations/${targetLink.sessionId}`,
      evaluatorTracePath: (traceId) => `/evaluator-traces/${traceId}`,
    }).find((column) => column.id === "actions");
    const renderCell = actionsColumn?.cell;
    if (typeof renderCell !== "function") {
      throw new Error("The actions column renders no cell");
    }
    const renderActions = (evaluatorTraceId: string | null) =>
      act(() => {
        root.render(
          <ThemeProvider>
            <MemoryRouter>
              {renderCell({
                row: {
                  original: {
                    id: "evaluation-1",
                    startTime: "2026-12-11T16:00:00.000Z",
                    target: { __typename: "%other" },
                    targetLink: { kind: "trace", traceId: "evaluated-trace" },
                    evaluatorTraceId,
                    resultsByName: new Map(),
                  } satisfies EvaluationRow,
                },
              } as unknown as Parameters<typeof renderCell>[0])}
            </MemoryRouter>
          </ThemeProvider>
        );
      });
    const listLinks = () =>
      Array.from(container.querySelectorAll("a")).map((link) => [
        link.textContent,
        link.getAttribute("href"),
      ]);

    renderActions("evaluator-trace");
    expect(listLinks()).toEqual([
      ["Trace", "/evaluations/evaluated-trace"],
      ["Eval", "/evaluator-traces/evaluator-trace"],
    ]);

    renderActions(null);
    expect(listLinks()).toEqual([["Trace", "/evaluations/evaluated-trace"]]);
  });
});
