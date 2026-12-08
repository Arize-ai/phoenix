import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter } from "react-router";
import { Environment, Network, RecordSource, Store } from "relay-runtime";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { createStreamingMultipartResponse } from "@phoenix/__tests__/multipartResponse";
import type * as DateTimeModule from "@phoenix/components/datetime";
import { PreferencesProvider, ThemeProvider } from "@phoenix/contexts";

installTestMatchMedia();

const authFetchMock = vi.hoisted(() => vi.fn());

vi.mock("@phoenix/authFetch", () => ({
  authFetch: authFetchMock,
}));

// A hoisted declaration read at call time, since `vi.mock` runs above the
// constants.
function getTimeRangeContext() {
  const start = new Date("2026-12-01T00:00:00.000Z");
  const end = new Date("2026-12-08T00:00:00.000Z");
  return {
    timeRange: { timeRangeKey: "custom", start, end },
    timeRangeISOStrings: { start: start.toISOString(), end: end.toISOString() },
    timeRangeNow: end.getTime(),
  };
}

vi.mock("@phoenix/components/datetime", async (importOriginal) => ({
  ...(await importOriginal<typeof DateTimeModule>()),
  useTimeRange: getTimeRangeContext,
}));

vi.mock("@phoenix/pages/project/metrics/useClosedTimeRange", () => ({
  useClosedTimeRange: () => {
    const { timeRange } = getTimeRangeContext();
    return { start: timeRange.start, end: timeRange.end };
  },
}));

import ProjectEvaluatorsTabTableQueryNode from "@phoenix/pages/evaluators/project-evaluators/__generated__/ProjectEvaluatorsTabTableQuery.graphql";
import { ProjectEvaluatorsTabTable } from "@phoenix/pages/evaluators/project-evaluators/ProjectEvaluatorsTabTable";
import { ProjectEvaluatorsTabTableProvider } from "@phoenix/pages/evaluators/project-evaluators/ProjectEvaluatorsTabTableContext";
import { fetchRelay } from "@phoenix/RelayEnvironment";

const TIME_SHARES_DEFER_LABEL = [
  ...(ProjectEvaluatorsTabTableQueryNode.params.text ?? "").matchAll(
    /@defer\(label: "([^"]+)"\)/g
  ),
]
  .map((match) => match[1])
  .find((label) =>
    label.includes("$defer$ProjectEvaluatorsTabTable_timeShares")
  );

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  authFetchMock.mockReset();
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
  localStorage.clear();
});

function makeEvaluatorNode({
  index,
  tracingEnabled,
}: {
  index: number;
  tracingEnabled: boolean;
}) {
  return {
    id: `ProjectEvaluator:${index}`,
    name: `evaluator-${index}`,
    enabled: true,
    evaluationTarget: "SPAN",
    filterCondition: null,
    samplingRate: 1,
    evaluationDelaySeconds: 0,
    project: { id: "Project:1", name: "project-1" },
    evaluator: {
      __typename: "BuiltInEvaluator",
      kind: "BUILTIN",
      id: `Evaluator:${index}`,
    },
    runSummary: {
      status: "HEALTHY",
      allArrivalsDeclined: false,
      lastRunAt: null,
      queuedCount: 0,
      runningCount: 0,
      evaluatedCount: 0,
      failedCount: 0,
      clearedCount: 0,
      oldestWaitingOrRetryingAt: null,
    },
    tracingEnabled,
    failureSummary: {
      failedCount: 0,
      evaluatedCount: 0,
      failureRate: null,
      lastFailedAt: null,
      lastError: null,
    },
    lag: { p50Seconds: null, p95Seconds: null, p99Seconds: null },
    tracedEvaluationCount: 0,
    costSummary: null,
  };
}

/** The rows, with evaluator 1 traced and evaluator 2 not, and the shares to follow. */
function makeRowsPart() {
  return {
    data: {
      evaluationQueue: { queuedCount: 0 },
      projectEvaluators: {
        edges: [
          { node: makeEvaluatorNode({ index: 1, tracingEnabled: true }) },
          { node: makeEvaluatorNode({ index: 2, tracingEnabled: false }) },
        ],
      },
    },
    hasNext: true,
    pending: [{ id: "time-shares", path: [], label: TIME_SHARES_DEFER_LABEL }],
  };
}

function makeTimeSharesPart() {
  return {
    hasNext: false,
    incremental: [
      {
        id: "time-shares",
        data: {
          evaluationActivity: {
            excludesUntracedEvaluators: true,
            groups: [
              {
                id: "EvaluationActivityGroup:1",
                projectEvaluator: { id: "ProjectEvaluator:1" },
                evaluationSeconds: 30,
              },
              {
                id: "EvaluationActivityGroup:3",
                projectEvaluator: { id: "ProjectEvaluator:3" },
                evaluationSeconds: 10,
              },
            ],
          },
        },
      },
    ],
    completed: [{ id: "time-shares" }],
  };
}

async function settle() {
  await act(async () => {
    for (let turn = 0; turn < 10; turn++) {
      await new Promise((resolve) => setTimeout(resolve, 0));
    }
  });
}

function renderTable() {
  const environment = new Environment({
    network: Network.create(fetchRelay),
    store: new Store(new RecordSource()),
  });
  act(() => {
    root.render(
      <ThemeProvider themeMode="light">
        <PreferencesProvider>
          <RelayEnvironmentProvider environment={environment}>
            <MemoryRouter>
              <ProjectEvaluatorsTabTableProvider>
                <Suspense fallback={<div>loading rows</div>}>
                  <ProjectEvaluatorsTabTable
                    filter=""
                    fetchKey={0}
                    sorting={[]}
                    onSortingChange={() => {}}
                    onEvaluatorsDeleted={() => {}}
                  />
                </Suspense>
              </ProjectEvaluatorsTabTableProvider>
            </MemoryRouter>
          </RelayEnvironmentProvider>
        </PreferencesProvider>
      </ThemeProvider>
    );
  });
}

/** What each row's server time share cell shows, by evaluator name. */
function readTimeShareCells() {
  const headers = [...container.querySelectorAll("thead th")];
  const nameColumn = headers.findIndex(
    (header) => header.textContent === "name"
  );
  const timeShareColumn = headers.findIndex((header) =>
    header.textContent?.includes("server time share")
  );
  return Object.fromEntries(
    [...container.querySelectorAll("tbody tr")].map((row) => {
      const cells = row.querySelectorAll("td");
      const timeShareCell = cells[timeShareColumn];
      const timeShare = timeShareCell?.querySelector(
        '[aria-label="Loading time share"]'
      )
        ? "loading"
        : (timeShareCell?.textContent ?? "");
      return [cells[nameColumn]?.textContent ?? "", timeShare];
    })
  );
}

describe("ProjectEvaluatorsTabTable server time share", () => {
  it("shows the rows before the time shares, then fills them in", async () => {
    expect(TIME_SHARES_DEFER_LABEL).toBeDefined();
    const stream = createStreamingMultipartResponse();
    authFetchMock.mockResolvedValueOnce(stream.response);
    renderTable();
    stream.sendPart(makeRowsPart());
    await settle();

    expect(readTimeShareCells()).toEqual({
      "evaluator-1": "loading",
      "evaluator-2": "tracing off",
    });

    stream.sendPart(makeTimeSharesPart());
    stream.end();
    await settle();

    expect(readTimeShareCells()).toEqual({
      "evaluator-1": "75%",
      "evaluator-2": "tracing off",
    });
  });
});
