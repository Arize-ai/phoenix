import {
  getSelectedEvaluationCharts,
  listAvailableEvaluationCharts,
  mergeEvaluationChartSelection,
} from "../projectEvaluatorEvaluationChartCatalog";

const SCORE_CONFIG = {
  annotationType: "CONTINUOUS",
  optimizationDirection: "MAXIMIZE",
} as const;
const LABEL_CONFIG = {
  annotationType: "CATEGORICAL",
  optimizationDirection: "MAXIMIZE",
} as const;

const SCORE_ONLY_CHARTS = listAvailableEvaluationCharts({
  evaluatorKind: "LLM",
  outputConfig: SCORE_CONFIG,
});

describe("listAvailableEvaluationCharts", () => {
  it.each([
    {
      evaluator: "an LLM evaluator with labels",
      evaluatorKind: "LLM",
      outputConfig: LABEL_CONFIG,
      expected: ["results", "labels", "status", "cost", "latency"],
    },
    {
      evaluator: "a code evaluator with labels",
      evaluatorKind: "CODE",
      outputConfig: LABEL_CONFIG,
      expected: ["results", "labels", "status", "latency"],
    },
    {
      evaluator: "a code evaluator with scores",
      evaluatorKind: "CODE",
      outputConfig: SCORE_CONFIG,
      expected: ["results", "status", "latency"],
    },
    {
      evaluator: "a yes/no decision",
      evaluatorKind: "DECISION",
      outputConfig: SCORE_CONFIG,
      decisionScoring: {},
      expected: ["results", "labels", "status", "cost", "latency"],
    },
    {
      evaluator: "a scale decision without labels",
      evaluatorKind: "DECISION",
      outputConfig: SCORE_CONFIG,
      decisionScoring: { includeLabel: false },
      expected: ["results", "status", "cost", "latency"],
    },
  ] as const)(
    "offers $evaluator the charts it can fill",
    ({ evaluatorKind, outputConfig, expected, ...rest }) => {
      expect(
        listAvailableEvaluationCharts({
          evaluatorKind,
          outputConfig,
          ...rest,
        }).map(({ key }) => key)
      ).toEqual(expected);
    }
  );
});

describe("getSelectedEvaluationCharts", () => {
  it("keeps the selected order and skips charts the evaluator can't show", () => {
    expect(
      getSelectedEvaluationCharts({
        selectedKeys: ["cost", "labels", "retired-chart", "results"],
        availableCharts: SCORE_ONLY_CHARTS,
      }).map(({ key }) => key)
    ).toEqual(["cost", "results"]);
  });
});

describe("mergeEvaluationChartSelection", () => {
  it("keeps a saved chart the evaluator can't show in its place", () => {
    const savedKeys = ["results", "labels", "status", "cost"] as const;
    expect(
      mergeEvaluationChartSelection({
        savedKeys,
        nextKeys: ["cost", "status", "results", "latency"],
        availableCharts: SCORE_ONLY_CHARTS,
      })
    ).toEqual(["cost", "labels", "status", "results", "latency"]);
    expect(
      mergeEvaluationChartSelection({
        savedKeys,
        nextKeys: [],
        availableCharts: SCORE_ONLY_CHARTS,
      })
    ).toEqual(["labels"]);
  });
});
