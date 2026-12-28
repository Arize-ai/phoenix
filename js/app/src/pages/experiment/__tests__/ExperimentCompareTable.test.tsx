import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { loadQuery, RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter, Route, Routes } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { PreferencesProvider, ThemeProvider } from "@phoenix/contexts";
import { CredentialsProvider } from "@phoenix/contexts/CredentialsContext";
import { ExperimentComparePageQueriesCompareGridQuery } from "@phoenix/pages/experiment/ExperimentComparePageQueries";

import type { ExperimentComparePageQueriesCompareGridQuery as ExperimentComparePageQueriesCompareGridQueryType } from "../__generated__/ExperimentComparePageQueriesCompareGridQuery.graphql";
import {
  ExperimentCompareTable,
  getScrollTopAdjustmentForFocusedElement,
} from "../ExperimentCompareTable";
import { ExperimentRunFilterConditionProvider } from "../ExperimentRunFilterConditionContext";

installTestMatchMedia();
installTestStorage();

const DATASET_ID = "RGF0YXNldDox";
const BASE_EXPERIMENT_ID = "RXhwZXJpbWVudDox";
const COMPARE_EXPERIMENT_ID = "RXhwZXJpbWVudDoy";

type TestAnnotationSummary = { annotationName: string; meanScore: number };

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

async function renderCompareTable(
  baseSummaries: readonly TestAnnotationSummary[],
  compareSummaries: readonly TestAnnotationSummary[]
) {
  const environment = createMockEnvironment();
  const experimentFields = {
    costSummary: { total: { cost: 0.01, tokens: 120 } },
    averageRunLatencyMs: 250,
    runCount: 1,
    expectedRunCount: 1,
    repetitions: 1,
  };
  const resolveQuery = (
    operation: Parameters<typeof MockPayloadGenerator.generate>[0]
  ) =>
    MockPayloadGenerator.generate(operation, {
      Node: () => ({ __typename: "Dataset", id: DATASET_ID }),
      Dataset: () => ({
        id: DATASET_ID,
        datasetEvaluators: { edges: [] },
        experiments: {
          edges: [
            {
              experiment: {
                ...experimentFields,
                id: BASE_EXPERIMENT_ID,
                name: "exp-base",
                annotationSummaries: baseSummaries,
              },
            },
            {
              experiment: {
                ...experimentFields,
                id: COMPARE_EXPERIMENT_ID,
                name: "exp-compare",
                annotationSummaries: compareSummaries,
              },
            },
          ],
        },
      }),
      ExperimentComparisonConnection: () => ({
        edges: [{}],
        pageInfo: { hasNextPage: false, endCursor: null },
      }),
      ExperimentComparison: () => ({
        id: "RXhwZXJpbWVudENvbXBhcmlzb246MQ==",
        repeatedRunGroups: [],
      }),
    });

  environment.mock.queueOperationResolver(resolveQuery);
  environment.mock.queueOperationResolver(resolveQuery);

  const variables = {
    datasetId: DATASET_ID,
    experimentIds: [BASE_EXPERIMENT_ID, COMPARE_EXPERIMENT_ID],
    baseExperimentId: BASE_EXPERIMENT_ID,
    compareExperimentIds: [COMPARE_EXPERIMENT_ID],
  };
  environment.mock.queuePendingOperation(
    ExperimentComparePageQueriesCompareGridQuery,
    variables
  );
  const queryRef = loadQuery<ExperimentComparePageQueriesCompareGridQueryType>(
    environment,
    ExperimentComparePageQueriesCompareGridQuery,
    variables
  );

  await act(async () => {
    root.render(
      <RelayEnvironmentProvider environment={environment}>
        <ThemeProvider themeMode="dark" disableBodyTheme>
          <PreferencesProvider>
            <CredentialsProvider>
              <MemoryRouter
                initialEntries={[`/datasets/${DATASET_ID}/compare`]}
              >
                <Routes>
                  <Route
                    path="/datasets/:datasetId/compare"
                    element={
                      <ExperimentRunFilterConditionProvider>
                        <Suspense fallback={null}>
                          <ExperimentCompareTable
                            queryRef={queryRef}
                            datasetId={DATASET_ID}
                            experimentSelection={{
                              type: "compared",
                              baseExperimentId: BASE_EXPERIMENT_ID,
                              compareExperimentIds: [COMPARE_EXPERIMENT_ID],
                            }}
                          />
                        </Suspense>
                      </ExperimentRunFilterConditionProvider>
                    }
                  />
                </Routes>
              </MemoryRouter>
            </CredentialsProvider>
          </PreferencesProvider>
        </ThemeProvider>
      </RelayEnvironmentProvider>
    );
  });
}

describe("ExperimentCompareTable", () => {
  it("keeps experiment titles in thead and renders evaluator aggregates in a separate summary tbody", async () => {
    await renderCompareTable(
      [{ annotationName: "correctness", meanScore: 0.72 }],
      [{ annotationName: "correctness", meanScore: 0.94 }]
    );

    const table = container.querySelector("table");
    const thead = table?.querySelector("thead");
    expect(thead?.textContent).toContain("input");
    expect(thead?.textContent).toContain("reference output");
    expect(thead?.textContent).toContain("exp-base");
    expect(thead?.textContent).toContain("exp-compare");
    expect(thead?.textContent).not.toContain("correctness");

    const summaryCells =
      table?.querySelectorAll(
        'tbody[data-testid="experiment-compare-aggregates-row-group"] tr > td'
      ) ?? [];
    expect(summaryCells.length).toBe(4);
    expect(summaryCells[0]?.textContent).toBe("");
    expect(summaryCells[1]?.textContent).toContain("correctness");
    expect(summaryCells[2]?.textContent).toContain("0.72");
    expect(summaryCells[3]?.textContent).toContain("0.94");
    expect(table?.querySelectorAll("tbody").length).toBe(2);
  });

  it("omits the evaluator aggregates summary row when experiments have no annotations", async () => {
    await renderCompareTable([], []);

    const table = container.querySelector("table");
    expect(
      table?.querySelector(
        'tbody[data-testid="experiment-compare-aggregates-row-group"]'
      )
    ).toBeNull();
    expect(table?.querySelectorAll("tbody").length).toBe(1);
  });
});

describe("getScrollTopAdjustmentForFocusedElement", () => {
  const bounds = {
    containerTop: 400,
    containerBottom: 800,
    stickyHeaderBottom: 461,
    bufferPx: 8,
  };

  it.each([
    ["obscured behind sticky header", 438, 456, -31],
    ["fully visible below sticky header", 500, 520, 0],
    ["oversized element spanning full visible region", 420, 900, 0],
    ["overflowing container bottom with room above", 790, 814, 22],
    ["clamped so top never crosses sticky header", 475, 830, 6],
  ])("handles %s", (_label, targetTop, targetBottom, expected) => {
    expect(
      getScrollTopAdjustmentForFocusedElement({
        ...bounds,
        targetTop,
        targetBottom,
      })
    ).toBe(expected);
  });
});
