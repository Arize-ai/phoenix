import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts";
import { ProjectEvaluatorTimeShareCell } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTimeShareCell";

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

function renderCell({
  timeShare,
  isTracingEnabled = true,
}: {
  timeShare: { seconds: number; share: number } | undefined;
  isTracingEnabled?: boolean;
}) {
  act(() => {
    root.render(
      <ThemeProvider themeMode="dark">
        <ProjectEvaluatorTimeShareCell
          timeShare={timeShare}
          isTracingEnabled={isTracingEnabled}
          excludesUntracedEvaluators={false}
          scope="project"
        />
      </ThemeProvider>
    );
  });
  return container.textContent;
}

describe("ProjectEvaluatorTimeShareCell", () => {
  it("shows the evaluator's share of evaluation time in the range", () => {
    expect(renderCell({ timeShare: { seconds: 30, share: 0.25 } })).toBe("25%");
  });

  it("shows -- when the evaluator recorded no time in the range", () => {
    expect(renderCell({ timeShare: undefined })).toBe("--");
  });

  it("says tracing is off rather than showing a share", () => {
    expect(
      renderCell({
        timeShare: { seconds: 30, share: 0.25 },
        isTracingEnabled: false,
      })
    ).toBe("tracing off");
  });
});
