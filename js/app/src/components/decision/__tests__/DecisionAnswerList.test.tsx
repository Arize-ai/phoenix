import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { DecisionAnswerList } from "../DecisionAnswerList";
import { normalizeDecisionAnswers } from "../decisionAnswers";

describe("DecisionAnswerList", () => {
  let container: HTMLDivElement;
  let root: Root;
  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });
  afterEach(async () => {
    await act(async () => root.unmount());
    container.remove();
  });

  it("shows each scale level with its description", async () => {
    const answers = normalizeDecisionAnswers({
      answers: {
        churn_risk: {
          type: "scale",
          expected_level: 0.8,
          probabilities: [0.3, 0.6, 0.1],
        },
      },
      questions: [
        {
          id: "question-1",
          name: "churn_risk",
          type: "scale",
          instructions: "How likely is the customer to leave?",
          choices: [],
          levels: [
            { id: "level-0", label: "0", description: "No sign of trouble." },
            { id: "level-1", label: "1", description: "Mild frustration." },
            { id: "level-2", label: "2", description: "" },
          ],
          predicate: { trueDescription: "", falseDescription: "" },
        },
      ],
    });
    await act(async () => {
      root.render(<DecisionAnswerList answers={answers} />);
    });
    const levels = container.querySelector(
      '[aria-label="churn_risk scale levels"]'
    );
    expect(levels?.textContent).toBe(
      "0No sign of trouble.30%1Mild frustration.60%210%"
    );
  });
});
