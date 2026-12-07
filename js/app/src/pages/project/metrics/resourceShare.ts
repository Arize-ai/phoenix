import { formatLag } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { assertUnreachable } from "@phoenix/typeUtils";
import {
  costFormatter,
  intFormatter,
  intShortFormatter,
} from "@phoenix/utils/numberFormatUtils";

/** What a resource share chart splits among its series. */
export type ResourceShareMetric = "cost" | "time" | "evaluations";

export const RESOURCE_SHARE_METRICS: ReadonlyArray<{
  id: ResourceShareMetric;
  label: string;
}> = [
  { id: "cost", label: "Cost" },
  { id: "time", label: "Time" },
  { id: "evaluations", label: "Evaluations" },
];

export function isResourceShareMetric(
  value: unknown
): value is ResourceShareMetric {
  return RESOURCE_SHARE_METRICS.some((metric) => metric.id === value);
}

/** What evaluation activity across projects is split by. */
export type ResourceShareGrouping = "project" | "evaluator";

export function isResourceShareGrouping(
  value: unknown
): value is ResourceShareGrouping {
  return value === "project" || value === "evaluator";
}

/**
 * A share chart's title, naming what the bars measure and what each bar is,
 * since the chart has no axis titles.
 */
export function getResourceShareTitle({
  metric,
  grouping,
}: {
  metric: ResourceShareMetric;
  grouping: ResourceShareGrouping;
}): string {
  switch (metric) {
    case "cost":
      return `Cost by ${grouping}`;
    case "time":
      return `Evaluation time by ${grouping}`;
    case "evaluations":
      return `Evaluation count by ${grouping}`;
    default:
      return assertUnreachable(metric);
  }
}

export type ResourceShareGroup = {
  readonly evaluatedCount: number;
  readonly failedCount: number;
  readonly cost: number | null;
  readonly evaluationSeconds: number | null;
};

/**
 * A group's part of a metric, or null where it recorded none: no trace for
 * cost and time, or no evaluation that finished.
 */
export function getResourceShareValue({
  group,
  metric,
}: {
  group: ResourceShareGroup;
  metric: ResourceShareMetric;
}): number | null {
  switch (metric) {
    case "cost":
      return group.cost;
    case "time":
      return group.evaluationSeconds;
    case "evaluations": {
      const evaluationCount = group.evaluatedCount + group.failedCount;
      return evaluationCount > 0 ? evaluationCount : null;
    }
    default:
      return assertUnreachable(metric);
  }
}

export function formatResourceShareValue({
  value,
  metric,
}: {
  value: number;
  metric: ResourceShareMetric;
}): string {
  switch (metric) {
    case "cost":
      return costFormatter(value);
    case "time":
      return formatLag(value);
    case "evaluations":
      return intFormatter(value);
    default:
      return assertUnreachable(metric);
  }
}

export function formatResourceShareValueShort({
  value,
  metric,
}: {
  value: number;
  metric: ResourceShareMetric;
}): string {
  return metric === "evaluations"
    ? intShortFormatter(value)
    : formatResourceShareValue({ value, metric });
}

/** Whether a metric leaves out evaluators with tracing off. */
export function isTracedResourceShareMetric(
  metric: ResourceShareMetric
): boolean {
  return metric !== "evaluations";
}

export type ResourceShareSeries = {
  key: string;
  name: string;
  /** The series' slot in the categorical palette; null for the rest. */
  colorIndex: number | null;
};

export type ResourceShareRow = ResourceShareSeries & {
  value: number;
  /** The row's part of the total, from 0 to 1. */
  share: number;
};

/**
 * Each series' total of the metric, largest first, then the series that
 * folds the rest together. A series with no value recorded has no row; one
 * that recorded 0 does.
 */
export function getResourceShareRows<Group extends ResourceShareGroup>({
  groups,
  metric,
  series,
  getSeriesKey,
}: {
  groups: ReadonlyArray<Group>;
  metric: ResourceShareMetric;
  series: ReadonlyArray<ResourceShareSeries>;
  getSeriesKey: (group: Group) => string;
}): ResourceShareRow[] {
  const totalBySeriesKey = new Map<string, number>();
  for (const group of groups) {
    const value = getResourceShareValue({ group, metric });
    if (value == null) {
      continue;
    }
    const seriesKey = getSeriesKey(group);
    totalBySeriesKey.set(
      seriesKey,
      (totalBySeriesKey.get(seriesKey) ?? 0) + value
    );
  }
  const rows = series
    .flatMap((entry) => {
      const value = totalBySeriesKey.get(entry.key);
      return value == null ? [] : [{ ...entry, value }];
    })
    .sort(
      (a, b) =>
        Number(a.colorIndex == null) - Number(b.colorIndex == null) ||
        b.value - a.value
    );
  const total = rows.reduce((sum, row) => sum + row.value, 0);
  return rows.map((row) => ({
    ...row,
    share: total > 0 ? row.value / total : 0,
  }));
}

/**
 * Each evaluator's part of the evaluation time its groups recorded, keyed by
 * project evaluator id. Evaluators with no time recorded have no share.
 */
export function getEvaluationTimeShares(
  groups: ReadonlyArray<{
    readonly projectEvaluator: { readonly id: string } | null;
    readonly evaluationSeconds: number | null;
  }>
): Map<string, { seconds: number; share: number }> {
  const totalSeconds = groups.reduce(
    (total, group) => total + (group.evaluationSeconds ?? 0),
    0
  );
  return new Map(
    groups.flatMap(({ projectEvaluator, evaluationSeconds }) =>
      projectEvaluator == null || evaluationSeconds == null
        ? []
        : [
            [
              projectEvaluator.id,
              {
                seconds: evaluationSeconds,
                share: totalSeconds > 0 ? evaluationSeconds / totalSeconds : 0,
              },
            ],
          ]
    )
  );
}
