import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts";
import type { ProjectEvaluatorRunStatus } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorsTable_row.graphql";
import { ProjectEvaluatorStatusCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorStatusCell";

installTestMatchMedia();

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

function renderStatusCell(status: ProjectEvaluatorRunStatus) {
  act(() => {
    root.render(
      <ThemeProvider themeMode="dark">
        <ProjectEvaluatorStatusCell
          projectEvaluator={{
            evaluationTarget: "SPAN",
            filterCondition: "",
            samplingRate: 1,
            evaluationDelaySeconds: 0,
            evaluator: { kind: "LLM" },
            runSummary: {
              status,
              allArrivalsDeclined: false,
              lastRunAt: null,
              queuedCount: 0,
              evaluatedCount: 0,
              failedCount: 0,
              clearedCount: 0,
              oldestWaitingOrRetryingAt: null,
            },
          }}
        />
      </ThemeProvider>
    );
  });
}

describe("ProjectEvaluatorStatusCell", () => {
  it("draws a healthy evaluator as a quiet token", () => {
    renderStatusCell("HEALTHY");
    const token = container.querySelector("[data-quiet]");
    expect(token?.textContent).toBe("Healthy");
    expect(token?.getAttribute("role")).toBe("button");
  });

  it.each(["ERROR", "DEGRADED", "STARTING", "NEVER_RUN", "DISABLED"] as const)(
    "draws %s as a colored token",
    (status) => {
      renderStatusCell(status);
      expect(container.querySelector(".token__text")).not.toBeNull();
      expect(container.querySelector("[data-quiet]")).toBeNull();
    }
  );
});
