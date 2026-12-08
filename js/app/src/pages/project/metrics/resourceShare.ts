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

export const OTHER_RESOURCE_SHARE_ROW_KEY = "other";

export type ResourceShareRow = {
  key: string;
  name: string;
  /** The row's slot in the categorical palette; null for the rest. */
  colorIndex: number | null;
  value: number;
  /** The row's part of the total, from 0 to 1. */
  share: number;
};

/**
 * A row per entity, largest first by the metric, so the one using the most
 * is always named. Entities past `namedRowCount`, and groups with no entity,
 * fold into one last row. An entity keeps the palette slot the charts beside
 * this one give it, and one they fold away takes a free slot. An entity with
 * no value recorded has no row; one that recorded 0 does.
 */
export function getResourceShareRows<Group extends ResourceShareGroup>({
  groups,
  metric,
  namedRowCount,
  getEntity,
  getColorIndex,
  getOtherName,
}: {
  groups: ReadonlyArray<Group>;
  metric: ResourceShareMetric;
  /** How many rows to name, at most the palette's size. */
  namedRowCount: number;
  /** The entity a group's values add to; null folds them into the rest. */
  getEntity: (group: Group) => { key: string; name: string } | null;
  /**
   * The entity's palette slot in the charts beside this one, if named there.
   * Without charts beside it, colors follow rank.
   */
  getColorIndex?: (key: string) => number | null;
  /** The last row's name, given how many entities it folds together. */
  getOtherName: (foldedCount: number) => string;
}): ResourceShareRow[] {
  const entities = new Map<string, { name: string; value: number }>();
  let otherValue: number | null = null;
  for (const group of groups) {
    const value = getResourceShareValue({ group, metric });
    if (value == null) {
      continue;
    }
    const entity = getEntity(group);
    if (entity == null) {
      otherValue = (otherValue ?? 0) + value;
      continue;
    }
    const current = entities.get(entity.key);
    entities.set(entity.key, {
      name: entity.name,
      value: (current?.value ?? 0) + value,
    });
  }
  const ranked = [...entities]
    .map(([key, { name, value }]) => ({ key, name, value }))
    .sort(
      (a, b) =>
        b.value - a.value ||
        a.name.localeCompare(b.name) ||
        a.key.localeCompare(b.key)
    );
  const named = ranked.slice(0, namedRowCount);
  const folded = ranked.slice(namedRowCount);
  for (const entity of folded) {
    otherValue = (otherValue ?? 0) + entity.value;
  }
  const siblingColorIndexes = named.map(
    ({ key }) => getColorIndex?.(key) ?? null
  );
  const usedColorIndexes = new Set(
    siblingColorIndexes.filter((index) => index != null)
  );
  let nextColorIndex = 0;
  const rows: Omit<ResourceShareRow, "share">[] = named.map((entity, index) => {
    let colorIndex = siblingColorIndexes[index];
    if (colorIndex == null) {
      while (usedColorIndexes.has(nextColorIndex)) {
        nextColorIndex += 1;
      }
      colorIndex = nextColorIndex;
      usedColorIndexes.add(colorIndex);
    }
    return { ...entity, colorIndex };
  });
  if (otherValue != null) {
    rows.push({
      key: OTHER_RESOURCE_SHARE_ROW_KEY,
      name: getOtherName(folded.length),
      colorIndex: null,
      value: otherValue,
    });
  }
  const total = rows.reduce((sum, row) => sum + row.value, 0);
  return rows.map((row) => ({
    ...row,
    share: total > 0 ? row.value / total : 0,
  }));
}

/** An evaluator's evaluation time and its part of a total, from 0 to 1. */
export type EvaluationTimeShare = { seconds: number; share: number };

/**
 * Each evaluator's part of the evaluation time its groups recorded, keyed by
 * project evaluator id. Evaluators with no time recorded have no share.
 */
export function getEvaluationTimeShares(
  groups: ReadonlyArray<{
    readonly projectEvaluator: { readonly id: string } | null;
    readonly evaluationSeconds: number | null;
  }>
): Map<string, EvaluationTimeShare> {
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
