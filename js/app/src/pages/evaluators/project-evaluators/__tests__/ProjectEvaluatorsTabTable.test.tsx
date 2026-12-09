import type { SortingState } from "@tanstack/react-table";
import { act, Suspense, useState } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter } from "react-router";
import {
  Environment,
  fetchQuery,
  Network,
  RecordSource,
  Store,
} from "relay-runtime";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { createStreamingMultipartResponse } from "@phoenix/__tests__/multipartResponse";
import type * as DateTimeModule from "@phoenix/components/datetime";
import { EVALUATORS_PAGE_PROJECT_EVALUATORS_TABLE_STORAGE_KEY } from "@phoenix/constants/storageConstants";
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
import ServerEvaluationQueueStripQueryNode from "@phoenix/pages/evaluators/project-evaluators/__generated__/ServerEvaluationQueueStripQuery.graphql";
import {
  ProjectEvaluatorsTabColumnSelector,
  ProjectEvaluatorsTabTable,
} from "@phoenix/pages/evaluators/project-evaluators/ProjectEvaluatorsTabTable";
import { ProjectEvaluatorsTabTableProvider } from "@phoenix/pages/evaluators/project-evaluators/ProjectEvaluatorsTabTableContext";
import { useServerEvaluatorsRefreshKey } from "@phoenix/pages/evaluators/project-evaluators/useServerEvaluatorsRefreshKey";
import { QueueStatsRefreshContext } from "@phoenix/pages/project/evaluators/ProjectEvaluatorQueueStats";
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

/** A time on the test day, a number of seconds after its start. */
function makeUpdatedAt(seconds: number) {
  return new Date(Date.UTC(2026, 11, 8, 0, 0, seconds)).toISOString();
}

function makeEvaluatorNode({
  index,
  tracingEnabled,
  enabled = true,
  updatedAt = makeUpdatedAt(0),
  queuedCount = 0,
}: {
  index: number;
  tracingEnabled: boolean;
  enabled?: boolean;
  updatedAt?: string;
  queuedCount?: number;
}) {
  return {
    id: `ProjectEvaluator:${index}`,
    name: `evaluator-${index}`,
    enabled,
    updatedAt,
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
      status: enabled ? "HEALTHY" : "DISABLED",
      allArrivalsDeclined: false,
      lastRunAt: null,
      queuedCount,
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

/** The table as the page mounts it, refetching when the page refreshes. */
function ProjectEvaluatorsTabTableWithRefresh({
  initialSorting,
}: {
  initialSorting: SortingState;
}) {
  const { refreshKey, refresh } = useServerEvaluatorsRefreshKey();
  const [sorting, setSorting] = useState(initialSorting);
  return (
    <QueueStatsRefreshContext.Provider value={refresh}>
      <button type="button" onClick={refresh}>
        Refresh
      </button>
      <ProjectEvaluatorsTabTable
        filter=""
        fetchKey={refreshKey}
        sorting={sorting}
        onSortingChange={setSorting}
        onEvaluatorsDeleted={refresh}
      />
    </QueueStatsRefreshContext.Provider>
  );
}

function renderTable({ sorting = [] }: { sorting?: SortingState } = {}) {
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
                  <ProjectEvaluatorsTabTableWithRefresh
                    initialSorting={sorting}
                  />
                </Suspense>
              </ProjectEvaluatorsTabTableProvider>
            </MemoryRouter>
          </RelayEnvironmentProvider>
        </PreferencesProvider>
      </ThemeProvider>
    );
  });
  return environment;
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

type EvaluatorRowFixture = {
  index: number;
  enabled?: boolean;
  updatedAt?: string;
  queuedCount?: number;
};

/** The table query's rows, without the time shares that follow them. */
function makeRowsData(evaluators: EvaluatorRowFixture[]) {
  return {
    evaluationQueue: {
      queuedCount: evaluators.reduce(
        (total, { queuedCount = 0 }) => total + queuedCount,
        0
      ),
    },
    projectEvaluators: {
      edges: evaluators.map((evaluator) => ({
        node: makeEvaluatorNode({ ...evaluator, tracingEnabled: true }),
      })),
    },
  };
}

function makeJSONResponse(body: unknown) {
  return new Response(JSON.stringify(body), {
    headers: { "Content-Type": "application/json" },
  });
}

/**
 * Answers the enabled switch's mutation at once, and holds each table query
 * until the test answers it. Each save is stamped one second after the last,
 * unless `updatedAtBySave` gives its time.
 */
function routeRequests({
  updatedAtBySave = [],
}: { updatedAtBySave?: string[] } = {}) {
  const pendingTableQueries: ((response: Response) => void)[] = [];
  let saveCount = 0;
  authFetchMock.mockImplementation(async (_url: string, init: RequestInit) => {
    const { query, variables } = JSON.parse(String(init.body)) as {
      query: string;
      variables: { input?: { projectEvaluatorId: string; enabled: boolean } };
    };
    if (query.includes("mutation ProjectEvaluatorEnabledSwitchMutation")) {
      const { projectEvaluatorId, enabled } = variables.input!;
      saveCount++;
      return makeJSONResponse({
        data: {
          setProjectEvaluatorEnabled: {
            evaluator: {
              id: projectEvaluatorId,
              enabled,
              updatedAt:
                updatedAtBySave[saveCount - 1] ?? makeUpdatedAt(saveCount),
              runSummary: {
                status: enabled ? "HEALTHY" : "DISABLED",
                queuedCount: 0,
                runningCount: 0,
                clearedCount: 0,
                oldestWaitingOrRetryingAt: null,
              },
            },
          },
        },
      });
    }
    return new Promise<Response>((resolve) => {
      pendingTableQueries.push(resolve);
    });
  });
  return {
    getPendingTableQueryCount: () => pendingTableQueries.length,
    respondToTableQuery: (evaluators: EvaluatorRowFixture[]) =>
      act(async () => {
        const respond = pendingTableQueries.shift();
        if (respond == null) {
          throw new Error("no table query is waiting for a response");
        }
        respond(makeJSONResponse({ data: makeRowsData(evaluators) }));
      }),
  };
}

function getSwitch(name: string) {
  const switchInput = [
    ...container.querySelectorAll<HTMLInputElement>('input[role="switch"]'),
  ].find((input) => input.getAttribute("aria-label")?.endsWith(` ${name}`));
  if (switchInput == null) {
    throw new Error(`no switch for ${name}`);
  }
  return switchInput;
}

/** Whether each row's enabled switch is on, by evaluator name. */
function readSwitches() {
  return Object.fromEntries(
    [
      ...container.querySelectorAll<HTMLInputElement>('input[role="switch"]'),
    ].map((input) => [
      input.getAttribute("aria-label")?.replace(/^(Enable|Disable) /, ""),
      input.checked,
    ])
  );
}

/** Each row's evaluator name and in-queue cell, top to bottom. */
function readRows() {
  const headers = [...container.querySelectorAll("thead th")];
  const nameColumn = headers.findIndex(
    (header) => header.textContent === "name"
  );
  const queueColumn = headers.findIndex((header) =>
    header.textContent?.includes("in queue")
  );
  return [...container.querySelectorAll("tbody tr")].map((row) => {
    const cells = row.querySelectorAll("td");
    return [cells[nameColumn]?.textContent, cells[queueColumn]?.textContent];
  });
}

async function refreshPage() {
  const refreshButton = [...container.querySelectorAll("button")].find(
    (button) => button.textContent === "Refresh"
  );
  await act(async () => refreshButton!.click());
}

describe("ProjectEvaluatorsTabTable enabled switches", () => {
  it("refreshes the table at once after a toggle while the queue strip's read is in flight", async () => {
    const requests = routeRequests();
    const environment = renderTable();
    await requests.respondToTableQuery([{ index: 1, enabled: false }]);
    await settle();
    fetchQuery(environment, ServerEvaluationQueueStripQueryNode, {}).subscribe(
      {}
    );
    await settle();
    expect(requests.getPendingTableQueryCount()).toBe(1);

    const user = userEvent.setup();
    await act(async () => user.click(getSwitch("evaluator-1")));
    await settle();

    // The strip's read, and the table's refresh beside it.
    expect(requests.getPendingTableQueryCount()).toBe(2);
  });

  it("keeps a switch at its last click when a refetch read before the click lands after it", async () => {
    const requests = routeRequests();
    renderTable();
    await requests.respondToTableQuery([
      { index: 1, enabled: false },
      { index: 2, enabled: false },
    ]);
    await settle();

    const user = userEvent.setup();
    await act(async () => user.click(getSwitch("evaluator-1")));
    await settle();
    expect(requests.getPendingTableQueryCount()).toBe(1);
    await act(async () => user.click(getSwitch("evaluator-2")));
    await settle();
    // The refetch that turning on evaluator-1 started read evaluator-2 before
    // it was turned on.
    await requests.respondToTableQuery([
      { index: 1, enabled: true, updatedAt: makeUpdatedAt(1) },
      { index: 2, enabled: false },
    ]);
    await settle();

    expect(readSwitches()).toEqual({
      "evaluator-1": true,
      "evaluator-2": true,
    });
  });

  it("keeps a switch at its last save when a read stamped in the same second lands after it, and shows a later save", async () => {
    // SQLite stores updatedAt to the second.
    const requests = routeRequests({
      updatedAtBySave: [makeUpdatedAt(1), makeUpdatedAt(1)],
    });
    renderTable();
    await requests.respondToTableQuery([{ index: 1 }]);
    await settle();

    const user = userEvent.setup();
    await act(async () => user.click(getSwitch("evaluator-1")));
    await settle();
    await act(async () => user.click(getSwitch("evaluator-1")));
    await settle();
    // The refresh after turning it off read it between the two saves.
    await requests.respondToTableQuery([
      { index: 1, enabled: false, updatedAt: makeUpdatedAt(1) },
    ]);
    await settle();
    expect(readSwitches()).toEqual({ "evaluator-1": true });

    await refreshPage();
    await requests.respondToTableQuery([
      { index: 1, enabled: false, updatedAt: makeUpdatedAt(2) },
    ]);
    await settle();
    expect(readSwitches()).toEqual({ "evaluator-1": false });
  });
});

describe("ProjectEvaluatorsTabTable row order", () => {
  const SORTING: SortingState = [{ id: "queue", desc: true }];

  it("keeps the row order while the pointer is over the rows, and sorts once it leaves", async () => {
    const requests = routeRequests();
    renderTable({ sorting: SORTING });
    await requests.respondToTableQuery([
      { index: 1, queuedCount: 5 },
      { index: 2, queuedCount: 1 },
    ]);
    await settle();
    expect(readRows()).toEqual([
      ["evaluator-1", "5"],
      ["evaluator-2", "1"],
    ]);

    const user = userEvent.setup();
    const [, secondRow] = container.querySelectorAll("tbody tr");
    await act(async () => user.hover(secondRow));
    await refreshPage();
    await requests.respondToTableQuery([
      { index: 1, queuedCount: 0 },
      { index: 2, queuedCount: 9 },
    ]);
    await settle();
    expect(readRows()).toEqual([
      ["evaluator-1", "0"],
      ["evaluator-2", "9"],
    ]);

    await act(async () => user.unhover(secondRow));
    await settle();
    expect(readRows()).toEqual([
      ["evaluator-2", "9"],
      ["evaluator-1", "0"],
    ]);
  });

  it("applies a sort asked for from the keyboard while the pointer is over the rows, and keeps the new order", async () => {
    const requests = routeRequests();
    renderTable({ sorting: SORTING });
    await requests.respondToTableQuery([
      { index: 1, queuedCount: 5 },
      { index: 2, queuedCount: 1 },
    ]);
    await settle();

    const user = userEvent.setup();
    const [, secondRow] = container.querySelectorAll("tbody tr");
    await act(async () => user.hover(secondRow));
    const queueSortControl = [
      ...container.querySelectorAll<HTMLElement>("thead .sort"),
    ].find((sortControl) => sortControl.textContent?.includes("in queue"));
    act(() => queueSortControl!.focus());
    await act(async () => user.keyboard("{Enter}"));
    await settle();
    expect(readRows()).toEqual([
      ["evaluator-2", "1"],
      ["evaluator-1", "5"],
    ]);

    await refreshPage();
    await requests.respondToTableQuery([
      { index: 1, queuedCount: 0 },
      { index: 2, queuedCount: 9 },
    ]);
    await settle();
    expect(readRows()).toEqual([
      ["evaluator-2", "9"],
      ["evaluator-1", "0"],
    ]);
  });

  it("keeps the row order while a control in the rows has keyboard focus, and sorts once focus leaves", async () => {
    const requests = routeRequests();
    renderTable({ sorting: SORTING });
    await requests.respondToTableQuery([
      { index: 1, queuedCount: 5 },
      { index: 2, queuedCount: 1 },
    ]);
    await settle();

    const user = userEvent.setup();
    const switchInput = getSwitch("evaluator-2");
    while (document.activeElement !== switchInput) {
      await act(async () => user.tab());
    }
    await refreshPage();
    await requests.respondToTableQuery([
      { index: 1, queuedCount: 0 },
      { index: 2, queuedCount: 9 },
    ]);
    await settle();
    expect(readRows()).toEqual([
      ["evaluator-1", "0"],
      ["evaluator-2", "9"],
    ]);

    const tableBody = container.querySelector("tbody")!;
    while (tableBody.contains(document.activeElement)) {
      await act(async () => user.tab({ shift: true }));
    }
    await settle();
    expect(readRows()).toEqual([
      ["evaluator-2", "9"],
      ["evaluator-1", "0"],
    ]);
  });

  it("sorts once the pointer leaves after a switch is clicked", async () => {
    const requests = routeRequests();
    renderTable({ sorting: SORTING });
    await requests.respondToTableQuery([
      { index: 1, queuedCount: 5 },
      { index: 2, queuedCount: 1, enabled: false },
    ]);
    await settle();

    const user = userEvent.setup();
    const [, secondRow] = container.querySelectorAll("tbody tr");
    await act(async () => user.hover(secondRow));
    await act(async () => user.click(getSwitch("evaluator-2")));
    await settle();
    await requests.respondToTableQuery([
      { index: 1, queuedCount: 0 },
      { index: 2, queuedCount: 9 },
    ]);
    await settle();
    expect(readRows()).toEqual([
      ["evaluator-1", "0"],
      ["evaluator-2", "9"],
    ]);

    await act(async () => user.unhover(secondRow));
    await settle();
    expect(readRows()).toEqual([
      ["evaluator-2", "9"],
      ["evaluator-1", "0"],
    ]);
  });

  it("sorts after a dialog opened from a row is cancelled with the pointer", async () => {
    const requests = routeRequests();
    renderTable({ sorting: SORTING });
    await requests.respondToTableQuery([
      { index: 1, queuedCount: 5 },
      { index: 2, queuedCount: 1 },
    ]);
    await settle();

    const user = userEvent.setup();
    const [, secondRow] = container.querySelectorAll("tbody tr");
    await act(async () => user.hover(secondRow));
    await act(async () => user.click(getSwitch("evaluator-2")));
    await settle();
    const cancelButton = [...document.querySelectorAll("button")].find(
      (button) => button.textContent === "Cancel"
    );
    await act(async () => user.click(cancelButton!));
    await settle();
    await refreshPage();
    await requests.respondToTableQuery([
      { index: 1, queuedCount: 0 },
      { index: 2, queuedCount: 9 },
    ]);
    await settle();

    expect(readRows()).toEqual([
      ["evaluator-2", "9"],
      ["evaluator-1", "0"],
    ]);
  });
});

describe("ProjectEvaluatorsTabTable column order", () => {
  it("leads with the name and status by default, as a project's evaluators table does", async () => {
    const stream = createStreamingMultipartResponse();
    authFetchMock.mockResolvedValueOnce(stream.response);
    renderTable();
    stream.sendPart(makeRowsPart());
    stream.sendPart(makeTimeSharesPart());
    stream.end();
    await settle();

    expect(
      [...container.querySelectorAll("thead th")].map(
        (header) => header.textContent
      )
    ).toEqual([
      "",
      "enabled",
      "name",
      "status",
      "project",
      "in queue",
      "share of server queue",
      "server time share",
      "lag p95",
      "failure rate",
      "kind",
      "total cost",
      "avg cost / evaluation",
      "",
    ]);
  });

  it("keeps an order the user saved before the default changed", async () => {
    localStorage.setItem(
      EVALUATORS_PAGE_PROJECT_EVALUATORS_TABLE_STORAGE_KEY,
      JSON.stringify({
        state: {
          columnOrder: [
            "kind",
            "name",
            "project",
            "status",
            "queue",
            "share",
            "lag",
            "load",
            "failures",
            "cost",
            "averageCost",
          ],
        },
        version: 1,
      })
    );
    const stream = createStreamingMultipartResponse();
    authFetchMock.mockResolvedValueOnce(stream.response);
    renderTable();
    stream.sendPart(makeRowsPart());
    stream.sendPart(makeTimeSharesPart());
    stream.end();
    await settle();

    expect(
      [...container.querySelectorAll("thead th")].map(
        (header) => header.textContent
      )
    ).toEqual([
      "",
      "enabled",
      "kind",
      "name",
      "project",
      "status",
      "in queue",
      "share of server queue",
      "lag p95",
      "server time share",
      "failure rate",
      "total cost",
      "avg cost / evaluation",
      "",
    ]);
  });

  it("lists the columns in the Columns menu in the table's default order", async () => {
    act(() => {
      root.render(
        <ThemeProvider themeMode="light">
          <ProjectEvaluatorsTabTableProvider>
            <ProjectEvaluatorsTabColumnSelector />
          </ProjectEvaluatorsTabTableProvider>
        </ThemeProvider>
      );
    });
    await userEvent
      .setup()
      .click(container.querySelector("button") as HTMLButtonElement);
    expect(
      [...document.body.querySelectorAll("li")].map((row) => row.textContent)
    ).toEqual([
      "name",
      "status",
      "project",
      "in queue",
      "share of server queue",
      "eval time share",
      "lag p95",
      "failure rate",
      "kind",
      "total cost",
      "avg cost / evaluation",
    ]);
  });
});
