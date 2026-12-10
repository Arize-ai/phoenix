import type { ReactElement } from "react";
import { act, cloneElement } from "react";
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

import { ServerEvaluationChartsPanelGroup } from "../ServerEvaluationCharts";

// jsdom lays nothing out, so a responsive chart measures zero and draws no
// marks; a fixed size lets the tests read what the charts draw.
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

/** The lag chart over three bins, with one project that finished evaluations in the middle one only. */
async function renderLagChartWithOneLagBin() {
  await act(async () => {
    root.render(
      <MemoryRouter initialEntries={["/evaluators?timeRangeKey=1h"]}>
        <PreferencesProvider serverEvaluationChartKeys={["lagByProject"]}>
          <AgentProvider>
            <TimeRangeProvider>
              <RelayEnvironmentProvider environment={environment}>
                <ThemeProvider>
                  <ServerEvaluationChartsPanelGroup fetchKey="first">
                    <div />
                  </ServerEvaluationChartsPanelGroup>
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
      const end = new Date(String(operation.request.variables.timeRange.end));
      const getBinTimestamp = (minutesBeforeEnd: number) =>
        new Date(end.getTime() - minutesBeforeEnd * 60_000).toISOString();
      environment.mock.resolve(
        operation,
        MockPayloadGenerator.generate(operation, {
          EvaluationActivity: () => ({
            groups: [
              {
                project: { id: "project-1", name: "support-chatbot" },
                evaluatedCount: 3,
                failedCount: 0,
                cost: 0,
                evaluationSeconds: 1,
              },
            ],
            series: [2, 1, 0].map((minutesBeforeEnd) => ({
              timestamp: getBinTimestamp(minutesBeforeEnd),
              groups:
                minutesBeforeEnd === 1
                  ? [
                      {
                        project: { id: "project-1" },
                        evaluatedCount: 3,
                        failedCount: 0,
                        addedCount: 3,
                        lagP95Seconds: 1,
                      },
                    ]
                  : [],
            })),
          }),
        })
      );
    }
  });
}

function countYAxisTicks() {
  return container.querySelectorAll(
    ".recharts-yAxis .recharts-cartesian-axis-tick"
  ).length;
}

describe("lag p95 by project chart", () => {
  it("draws a project whose lag is known in one bin only", async () => {
    await renderLagChartWithOneLagBin();

    expect(container.querySelectorAll(".recharts-line-dot")).toHaveLength(1);
  });

  it("keeps its lag labels when the legend hides every project with lag", async () => {
    await renderLagChartWithOneLagBin();
    const tickCount = countYAxisTicks();
    expect(tickCount).toBeGreaterThan(0);

    await act(async () =>
      container
        .querySelector<HTMLButtonElement>("button[aria-pressed='true']")
        ?.click()
    );

    expect(
      container.querySelector("button[aria-pressed='false']")
    ).not.toBeNull();
    expect(countYAxisTicks()).toBe(tickCount);
  });
});
