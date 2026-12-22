import {
  getSelectedEvaluationCharts,
  listAvailableEvaluationCharts,
  mergeEvaluationChartSelection,
} from "../projectEvaluatorEvaluationChartCatalog";

const SCORE_ONLY_CHARTS = listAvailableEvaluationCharts({
  hasLabels: false,
  hasCost: true,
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

  it("offers no cost chart to an evaluator that calls no model", () => {
    expect(
      listAvailableEvaluationCharts({ hasLabels: true, hasCost: false }).map(
        ({ key }) => key
      )
    ).toEqual(["results", "labels", "status", "latency"]);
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
