import type { ReactElement } from "react";
import { act, cloneElement, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import type * as PhoenixChart from "@phoenix/components/chart";
import { TimeRangeProvider } from "@phoenix/components/datetime";
import { PreferencesProvider, ThemeProvider } from "@phoenix/contexts";
import { AgentProvider } from "@phoenix/contexts/AgentContext";
import { useClosedTimeRange } from "@phoenix/pages/project/metrics/useClosedTimeRange";

import { ProjectEvaluatorEvaluationsTimeSeries } from "../ProjectEvaluatorEvaluationsTimeSeries";

// jsdom lays nothing out, so a responsive chart measures zero and draws no
// marks; a fixed size lets the tests read what the chart draws.
vi.mock("@phoenix/components/chart", async (importOriginal) => ({
  ...(await importOriginal<typeof PhoenixChart>()),
  ChartResponsiveContainer: ({ children }: { children: ReactElement }) =>
    cloneElement(children as ReactElement<{ width: number; height: number }>, {
      width: 400,
      height: 200,
    }),
}));

installTestMatchMedia();
installTestStorage();

const PROJECT_ID = "UHJvamVjdDox";
const PROJECT_EVALUATOR_ID = "UHJvamVjdEV2YWx1YXRvcjox";

let container: HTMLDivElement;
let root: Root;
let environment: ReturnType<typeof createMockEnvironment>;

beforeEach(() => {
  environment = createMockEnvironment();
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

function EvaluationsChart() {
  const timeRange = useClosedTimeRange();
  return (
    <Suspense fallback={<div>loading</div>}>
      <ProjectEvaluatorEvaluationsTimeSeries
        projectEvaluatorId={PROJECT_EVALUATOR_ID}
        timeRange={timeRange}
      />
    </Suspense>
  );
}

/** The chart over one bin in which the evaluator finished these evaluations. */
async function renderChart(counts: {
  evaluatedCount: number;
  failedCount: number;
}) {
  await act(async () => {
    root.render(
      <MemoryRouter
        initialEntries={[`/projects/${PROJECT_ID}/evaluators?timeRangeKey=1h`]}
      >
        <PreferencesProvider>
          <AgentProvider>
            <TimeRangeProvider>
              <RelayEnvironmentProvider environment={environment}>
                <ThemeProvider>
                  <EvaluationsChart />
                </ThemeProvider>
              </RelayEnvironmentProvider>
            </TimeRangeProvider>
          </AgentProvider>
        </PreferencesProvider>
      </MemoryRouter>
    );
  });
  await act(async () => {
    for (const operation of environment.mock.getAllOperations()) {
      environment.mock.resolve(
        operation,
        MockPayloadGenerator.generate(operation, {
          Node: () => ({
            __typename: "ProjectEvaluator",
            id: operation.request.variables.projectEvaluatorId,
          }),
          EvaluationCountTimeSeries: () => ({
            data: [
              {
                timestamp: String(operation.request.variables.timeRange.start),
                ...counts,
              },
            ],
          }),
        })
      );
    }
  });
}

function isChartEmpty() {
  return (
    container
      .querySelector(".chart-empty-state-overlay")
      ?.getAttribute("data-empty") === "true"
  );
}

describe("ProjectEvaluatorEvaluationsTimeSeries", () => {
  it("charts the evaluator's evaluated and failed evaluations", async () => {
    await renderChart({ evaluatedCount: 49, failedCount: 0 });

    expect(isChartEmpty()).toBe(false);
    expect(
      [...container.querySelectorAll(".recharts-legend-item-text")].map(
        (item) => item.textContent
      )
    ).toEqual(["evaluated", "failed"]);
  });

  it("is empty when no evaluation finished", async () => {
    await renderChart({ evaluatedCount: 0, failedCount: 0 });

    expect(isChartEmpty()).toBe(true);
  });
});
