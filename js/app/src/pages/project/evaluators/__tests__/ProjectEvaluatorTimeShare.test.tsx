import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import type { MockEnvironment } from "relay-test-utils";
import { createMockEnvironment } from "relay-test-utils";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts";
import {
  ProjectEvaluatorProjectTimeShare,
  ProjectEvaluatorTimeShareValue,
} from "@phoenix/pages/project/evaluators/ProjectEvaluatorTimeShare";
import type { EvaluationTimeShare } from "@phoenix/pages/project/metrics/resourceShare";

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
  timeShare: EvaluationTimeShare | undefined;
  isTracingEnabled?: boolean;
}) {
  act(() => {
    root.render(
      <ThemeProvider themeMode="dark">
        <ProjectEvaluatorTimeShareValue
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

describe("ProjectEvaluatorTimeShareValue", () => {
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

const TIME_RANGE_ISO_STRINGS = {
  start: "2026-12-01T00:00:00.000Z",
  end: "2026-12-08T00:00:00.000Z",
};
const TIME_RANGE = {
  start: new Date(TIME_RANGE_ISO_STRINGS.start),
  end: new Date(TIME_RANGE_ISO_STRINGS.end),
};

function renderTimeShare({
  environment,
  isTracingEnabled = true,
}: {
  environment: MockEnvironment;
  isTracingEnabled?: boolean;
}) {
  act(() => {
    root.render(
      <RelayEnvironmentProvider environment={environment}>
        <ThemeProvider themeMode="dark">
          <ProjectEvaluatorProjectTimeShare
            projectEvaluatorId="evaluator-a"
            projectId="project-1"
            timeRange={TIME_RANGE}
            isTracingEnabled={isTracingEnabled}
          />
        </ThemeProvider>
      </RelayEnvironmentProvider>
    );
  });
}

describe("ProjectEvaluatorProjectTimeShare", () => {
  it("shows the evaluator's share of its project's time over the range", async () => {
    const environment = createMockEnvironment();
    renderTimeShare({ environment });
    expect(container.querySelector('[aria-busy="true"]')).not.toBeNull();

    const operation = environment.mock.getMostRecentOperation();
    expect(operation.request.variables).toEqual({
      projectId: "project-1",
      timeRange: TIME_RANGE_ISO_STRINGS,
    });
    await act(async () => {
      environment.mock.resolve(operation, {
        data: {
          project: {
            __typename: "Project",
            id: "project-1",
            evaluationActivity: {
              excludesUntracedEvaluators: false,
              groups: [
                {
                  projectEvaluator: { id: "evaluator-a" },
                  evaluationSeconds: 30,
                },
                {
                  projectEvaluator: { id: "evaluator-b" },
                  evaluationSeconds: 90,
                },
              ],
            },
          },
        },
      });
    });
    expect(container.textContent).toBe("25%");
  });

  it("shows tracing off without reading the project's time", () => {
    const environment = createMockEnvironment();
    renderTimeShare({ environment, isTracingEnabled: false });
    expect(environment.mock.getAllOperations()).toHaveLength(0);
    expect(container.textContent?.toLowerCase()).toContain("tracing off");
  });
});
