import type { ReactElement } from "react";
import { act, cloneElement, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import {
  graphql,
  RelayEnvironmentProvider,
  useLazyLoadQuery,
} from "react-relay";
import { createMemoryRouter, RouterProvider, useLocation } from "react-router";
import {
  Environment,
  Network,
  Observable,
  RecordSource,
  Store,
} from "relay-runtime";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { TimeRangeProvider } from "@phoenix/components/datetime";
import { PreferencesProvider, ThemeProvider } from "@phoenix/contexts";
import { AgentProvider } from "@phoenix/contexts/AgentContext";
import type { ProjectEvaluatorEvaluationsViewTestQuery } from "@phoenix/pages/project/evaluators/__tests__/__generated__/ProjectEvaluatorEvaluationsViewTestQuery.graphql";
import { useClosedTimeRange } from "@phoenix/pages/project/metrics/useClosedTimeRange";

import { ProjectEvaluatorEvaluationsView } from "../ProjectEvaluatorEvaluationsView";

// jsdom lays nothing out, so a responsive chart measures zero and draws no
// marks; a fixed size lets the tests read what the charts draw.
vi.mock("@phoenix/components/chart/ChartResponsiveContainer", () => ({
  ChartResponsiveContainer: ({ children }: { children: ReactElement }) =>
    cloneElement(children as ReactElement<{ width: number; height: number }>, {
      width: 400,
      height: 200,
    }),
}));

installTestMatchMedia();
installTestStorage();

const PROJECT_EVALUATOR_ID = "UHJvamVjdEV2YWx1YXRvcjox";
const EVALUATIONS_QUERY = "ProjectEvaluatorEvaluationsQuery";
const LABELS_QUERY = "ProjectEvaluatorTopLabelsPanelQuery";

type OperationVariables = {
  annotationName?: string;
  timeRange?: { start: string; end: string };
  [name: string]: unknown;
};

const EVALUATOR_TYPENAMES = {
  LLM: "LLMEvaluator",
  DECISION: "DecisionEvaluator",
  CODE: "CodeEvaluator",
};

type EvaluatorKind = keyof typeof EVALUATOR_TYPENAMES;

function getOutputConfig({
  name,
  isScore,
}: {
  name: string;
  isScore: boolean;
}) {
  const typename = isScore
    ? "ContinuousAnnotationConfig"
    : "CategoricalAnnotationConfig";
  return {
    __typename: typename,
    __isAnnotationConfigBase: typename,
    __isNode: typename,
    id: `config-${name}`,
    name,
    annotationType: isScore ? "CONTINUOUS" : "CATEGORICAL",
    optimizationDirection: "NONE",
    ...(isScore
      ? { lowerBound: 0, upperBound: 1 }
      : {
          values: [
            { label: "polite", score: 1 },
            { label: "rude", score: 0 },
          ],
        }),
  };
}

type TestEvaluator = {
  kind: EvaluatorKind;
  outputNames: ReadonlyArray<string>;
  hasScoreOutputs: boolean;
  /** Set for a decision whose questions rate on a scale. */
  includeScaleLabel?: boolean;
};

function getProjectEvaluator({
  kind,
  outputNames,
  hasScoreOutputs,
  includeScaleLabel,
}: TestEvaluator) {
  return {
    __typename: "ProjectEvaluator",
    id: PROJECT_EVALUATOR_ID,
    name: "judge",
    evaluationTarget: "TRACE",
    tracingEnabled: true,
    project: { id: "project-1" },
    traceProject: { id: "trace-project-1" },
    evaluator: {
      __typename: EVALUATOR_TYPENAMES[kind],
      id: "evaluator-1",
      kind,
      outputConfigs: outputNames.map((name) =>
        getOutputConfig({ name, isScore: hasScoreOutputs })
      ),
      scoringConfig: {
        questions: outputNames.map((name) =>
          includeScaleLabel == null
            ? { __typename: "DecisionPredicateScoring", name }
            : {
                __typename: "DecisionScaleScoring",
                name,
                includeLabel: includeScaleLabel,
              }
        ),
      },
    },
    evaluations: {
      edges: [],
      pageInfo: { endCursor: null, hasNextPage: false },
    },
    distribution: {
      evaluatedCount: 12,
      labelCounts: [
        { label: "polite", isOther: false, count: 3 },
        { label: "rude", isOther: false, count: 6 },
        { label: "Other labels", isOther: true, count: 2 },
      ],
    },
  };
}

function getProject({ annotationName, timeRange }: OperationVariables) {
  return {
    __typename: "Project",
    id: "project-1",
    evaluators: { edges: [] },
    configsByName: { edges: [] },
    traceAnnotationMetricsTimeSeries: {
      data: [
        {
          timestamp: timeRange?.start,
          annotationSummaries: [
            {
              name: annotationName,
              meanScore: 0.3,
              labelFractions: [
                { label: "polite", fraction: 0.3 },
                { label: "rude", fraction: 0.6 },
              ],
            },
          ],
        },
      ],
    },
  };
}

let container: HTMLDivElement;
let root: Root;
let requests: Array<{ name: string; variables: OperationVariables }>;
let responsesUnblocked: Promise<void>;

beforeEach(() => {
  requests = [];
  responsesUnblocked = Promise.resolve();
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

/** An environment that records each request and answers it, once unblocked. */
function createEnvironment(evaluator: TestEvaluator) {
  return new Environment({
    network: Network.create((operation, variables) => {
      requests.push({ name: operation.name, variables });
      return Observable.from(
        responsesUnblocked.then(() => ({
          data: {
            projectEvaluator: getProjectEvaluator(evaluator),
            project: getProject(variables),
          },
        }))
      );
    }),
    store: new Store(new RecordSource()),
  });
}

function TestEvaluationsView() {
  const { search } = useLocation();
  const timeRange = useClosedTimeRange();
  const { projectEvaluator } =
    useLazyLoadQuery<ProjectEvaluatorEvaluationsViewTestQuery>(
      graphql`
        query ProjectEvaluatorEvaluationsViewTestQuery($id: ID!) {
          projectEvaluator: node(id: $id) {
            ...ProjectEvaluatorEvaluationsView_projectEvaluator
          }
        }
      `,
      { id: PROJECT_EVALUATOR_ID }
    );
  return (
    <>
      <output>{search}</output>
      <ProjectEvaluatorEvaluationsView
        projectEvaluator={projectEvaluator}
        timeRange={timeRange}
        onTimeRangeSelected={() => {}}
      />
    </>
  );
}

async function waitForNavigation() {
  await act(async () => {
    await new Promise((resolve) => setTimeout(resolve, 10));
  });
}

async function renderView({
  kind = "LLM",
  outputNames = ["tone"],
  hasScoreOutputs = false,
  includeScaleLabel,
  initialSearch = "",
}: Partial<TestEvaluator> & { initialSearch?: string } = {}) {
  const environment = createEnvironment({
    kind,
    outputNames,
    hasScoreOutputs,
    includeScaleLabel,
  });
  const router = createMemoryRouter(
    [
      {
        path: "/projects/:projectId/evaluators/:projectEvaluatorId",
        // Commits a navigation after the click that started it, as in the app.
        loader: () => new Promise((resolve) => setTimeout(resolve, 0, null)),
        HydrateFallback: () => null,
        element: (
          <PreferencesProvider
            projectEvaluatorEvaluationChartKeys={["results", "labels"]}
          >
            <AgentProvider>
              <TimeRangeProvider>
                <RelayEnvironmentProvider environment={environment}>
                  <ThemeProvider>
                    <Suspense fallback={null}>
                      <TestEvaluationsView />
                    </Suspense>
                  </ThemeProvider>
                </RelayEnvironmentProvider>
              </TimeRangeProvider>
            </AgentProvider>
          </PreferencesProvider>
        ),
      },
    ],
    {
      initialEntries: [
        `/projects/project-1/evaluators/${PROJECT_EVALUATOR_ID}?timeRangeKey=1h${initialSearch}`,
      ],
    }
  );
  await act(async () => root.render(<RouterProvider router={router} />));
  await waitForNavigation();
}

function getLabelButton(label: string) {
  const button = [
    ...container.querySelectorAll<HTMLButtonElement>(
      ".label-breakdown__legend button"
    ),
  ].find((element) => element.textContent?.startsWith(label));
  if (button == null) {
    throw new Error(`No legend button for ${label}`);
  }
  return button;
}

async function clickLabel(label: string) {
  await act(async () => getLabelButton(label).click());
  await waitForNavigation();
}

function getOutputSelectButton() {
  return container.querySelector<HTMLButtonElement>(".select button");
}

async function chooseOutput(outputName: string) {
  await act(async () => getOutputSelectButton()?.click());
  const option = [
    ...document.querySelectorAll<HTMLElement>("[role='option']"),
  ].find((element) => element.textContent === outputName);
  if (option == null) {
    throw new Error(`No option for ${outputName}`);
  }
  await act(async () => option.click());
  await waitForNavigation();
}

function getSearchParam(name: string) {
  const search = container.querySelector("output")?.textContent ?? "";
  return new URLSearchParams(search).get(name);
}

function listFilters() {
  return requests
    .filter(({ name }) => name === EVALUATIONS_QUERY)
    .map(({ variables }) => variables.filter);
}

function listChartTitles() {
  return [...container.querySelectorAll(".chart-panel__title")].map(
    (title) => title.textContent
  );
}

function listResultsChartSeries() {
  return [...container.querySelectorAll(".recharts-legend-item-text")].map(
    (item) => item.textContent
  );
}

describe("ProjectEvaluatorEvaluationsView", () => {
  it("filters the table and the results chart by the label clicked", async () => {
    await renderView();
    expect(
      [...container.querySelectorAll(".label-breakdown__legend li")].map(
        (item) => item.textContent
      )
    ).toEqual([
      "rude650%",
      "polite325%",
      "Other labels (grouped)217%",
      "(no label)18.3%",
    ]);
    expect(
      container.querySelectorAll(".label-breakdown__legend button")
    ).toHaveLength(2);
    requests = [];

    await clickLabel("rude");

    expect(requests.map(({ name }) => name)).toEqual([EVALUATIONS_QUERY]);
    expect(listFilters()).toEqual([{ annotationName: "judge", label: "rude" }]);
    expect(getLabelButton("rude").getAttribute("aria-pressed")).toBe("true");
    expect(listResultsChartSeries()).toEqual(["rude"]);
    expect(getOutputSelectButton()).toBeNull();
    expect(container.textContent).toContain("label: rude");
    expect(listChartTitles()).toEqual(["Evaluation results", "Top labels"]);
    expect(getSearchParam("evaluationLabel")).toBe("rude");

    await clickLabel("rude");

    expect(getSearchParam("evaluationLabel")).toBeNull();
    expect(getLabelButton("rude").getAttribute("aria-pressed")).toBe("false");
  });

  it("keeps the label selected while its evaluations load", async () => {
    await renderView();
    let unblockResponses = () => {};
    responsesUnblocked = new Promise((resolve) => {
      unblockResponses = resolve;
    });

    await clickLabel("rude");

    expect(listFilters().at(-1)).toEqual({
      annotationName: "judge",
      label: "rude",
    });
    expect(getLabelButton("rude").getAttribute("aria-pressed")).toBe("true");
    expect(container.querySelector("[aria-busy='true']")).not.toBeNull();

    await act(async () => unblockResponses());

    expect(getLabelButton("rude").getAttribute("aria-pressed")).toBe("true");
    expect(container.querySelector("[aria-busy='true']")).toBeNull();
  });

  it.each([
    { output: "yes/no answer", kind: "DECISION" as const, hasLabels: true },
    {
      output: "scale answer with its level",
      kind: "DECISION" as const,
      includeScaleLabel: true,
      hasLabels: true,
    },
    {
      output: "scale answer without its level",
      kind: "DECISION" as const,
      includeScaleLabel: false,
      hasLabels: false,
    },
    { output: "code score", kind: "CODE" as const, hasLabels: false },
  ])(
    "offers the labels chart for a $output: $hasLabels",
    async ({ kind, includeScaleLabel, hasLabels }) => {
      await renderView({ kind, hasScoreOutputs: true, includeScaleLabel });

      expect(requests.some(({ name }) => name === LABELS_QUERY)).toBe(
        hasLabels
      );
    }
  );

  it("drops the label only when another output is chosen", async () => {
    await renderView({
      outputNames: ["tone", "accuracy"],
      initialSearch: "&evaluationOutput=judge.tone&evaluationLabel=rude",
    });

    await chooseOutput("tone");

    expect(getSearchParam("evaluationLabel")).toBe("rude");

    await chooseOutput("accuracy");

    expect(getSearchParam("evaluationLabel")).toBeNull();
    expect(getSearchParam("evaluationOutput")).toBe("judge.accuracy");
    expect(listFilters().at(-1)).toBeNull();
    expect(
      requests.filter(({ name }) => name === LABELS_QUERY).at(-1)?.variables
        .annotationName
    ).toBe("judge.accuracy");
  });

  it("reads the output and label the URL names", async () => {
    await renderView({
      outputNames: ["tone", "accuracy"],
      initialSearch: "&evaluationOutput=judge.accuracy&evaluationLabel=polite",
    });

    expect(listFilters()).toEqual([
      { annotationName: "judge.accuracy", label: "polite" },
    ]);
    expect(
      requests.find(({ name }) => name === LABELS_QUERY)?.variables
        .annotationName
    ).toBe("judge.accuracy");
    expect(getOutputSelectButton()?.textContent).toBe("accuracy");
    expect(container.textContent).toContain("accuracy: polite");
    expect(listChartTitles()).toEqual([
      "Evaluation results · accuracy",
      "Top labels · accuracy",
    ]);
  });

  it("ignores the label of an output the evaluator no longer writes", async () => {
    await renderView({
      outputNames: ["tone", "accuracy"],
      initialSearch: "&evaluationOutput=judge.removed&evaluationLabel=polite",
    });

    expect(listFilters()).toEqual([null]);
    expect(getOutputSelectButton()?.textContent).toBe("tone");
  });
});
