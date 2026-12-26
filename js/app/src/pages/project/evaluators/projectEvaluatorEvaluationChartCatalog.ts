import type { ChartSelectorOption } from "@phoenix/components/chart";
import type { ProjectEvaluatorResultAnnotation } from "@phoenix/hooks/useProjectEvaluatorResultAnnotations";
import type { EvaluatorKind } from "@phoenix/types";

/** The charts a project evaluator's Evaluations tab can show above its table. */
export type ProjectEvaluatorEvaluationChartKey =
  | "results"
  | "labels"
  | "status"
  | "cost"
  | "latency";

export type ProjectEvaluatorEvaluationChart =
  ChartSelectorOption<ProjectEvaluatorEvaluationChartKey>;

/** Every chart, in the order the chart picker lists them. */
const EVALUATION_CHARTS: readonly ProjectEvaluatorEvaluationChart[] = [
  {
    key: "results",
    name: "Evaluation results",
    description: "Scores and labels over time",
    chartType: "line",
  },
  {
    key: "labels",
    name: "Top labels",
    description: "Each label's share of the results",
    chartType: "pie",
  },
  {
    key: "status",
    name: "Evaluations by status",
    description: "Evaluated and failed evaluations over time",
    chartType: "bar",
  },
  {
    key: "cost",
    name: "Evaluation cost",
    description: "Estimated cost in USD over time",
    chartType: "bar",
  },
  {
    key: "latency",
    name: "Evaluation latency",
    description: "Latency percentiles over time",
    chartType: "line",
  },
];

export const DEFAULT_PROJECT_EVALUATOR_EVALUATION_CHART_KEYS: ProjectEvaluatorEvaluationChartKey[] =
  ["results", "labels", "status", "cost"];

/**
 * The charts that can have data for an evaluator, in picker order.
 * @param params
 * @param params.evaluatorKind - code evaluators call no model, so have no cost
 * @param params.outputConfig - the config of the output on show
 * @param params.decisionScoring - how a decision evaluator scores that output;
 * its yes/no answers are configured as scores but carry labels
 */
export function listAvailableEvaluationCharts({
  evaluatorKind,
  outputConfig,
  decisionScoring,
}: {
  evaluatorKind: EvaluatorKind;
  outputConfig: ProjectEvaluatorResultAnnotation["config"];
  decisionScoring?: { readonly includeLabel?: boolean };
}): ProjectEvaluatorEvaluationChart[] {
  const hasLabels =
    decisionScoring == null
      ? outputConfig?.annotationType !== "CONTINUOUS"
      : decisionScoring.includeLabel !== false;
  const hasCost = evaluatorKind === "DECISION" || evaluatorKind === "LLM";
  return EVALUATION_CHARTS.filter(
    ({ key }) => (key !== "labels" || hasLabels) && (key !== "cost" || hasCost)
  );
}

/** The available charts among the selected keys, in the selected order. */
export function getSelectedEvaluationCharts({
  selectedKeys,
  availableCharts,
}: {
  selectedKeys: ReadonlyArray<string>;
  availableCharts: ReadonlyArray<ProjectEvaluatorEvaluationChart>;
}): ProjectEvaluatorEvaluationChart[] {
  return selectedKeys.flatMap(
    (selectedKey) =>
      availableCharts.find(({ key }) => key === selectedKey) ?? []
  );
}

/**
 * Applies a selection made among the available charts to the saved one, which
 * every evaluator shares: a saved chart this evaluator can't show keeps its
 * place for the evaluators that can.
 * @param params
 * @param params.savedKeys - the saved selection
 * @param params.nextKeys - the new selection among the available charts
 * @param params.availableCharts - the charts the selection was made from
 */
export function mergeEvaluationChartSelection({
  savedKeys,
  nextKeys,
  availableCharts,
}: {
  savedKeys: ReadonlyArray<ProjectEvaluatorEvaluationChartKey>;
  nextKeys: ReadonlyArray<ProjectEvaluatorEvaluationChartKey>;
  availableCharts: ReadonlyArray<ProjectEvaluatorEvaluationChart>;
}): ProjectEvaluatorEvaluationChartKey[] {
  const availableKeys = new Set(availableCharts.map(({ key }) => key));
  const numSavedAvailable = savedKeys.filter((key) =>
    availableKeys.has(key)
  ).length;
  let nextIndex = 0;
  const keptInPlace = savedKeys.flatMap((key) =>
    availableKeys.has(key) ? nextKeys.slice(nextIndex, ++nextIndex) : [key]
  );
  return [...keptInPlace, ...nextKeys.slice(numSavedAvailable)];
}
