import { useState } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";

import { useConfigLabelColors } from "@phoenix/components/annotation/annotationLabelColors";
import {
  ChartEmptyStateOverlay,
  ChartPanel,
  ChartViewMenu,
  ChartViewMenuField,
  DeferredChartPanel,
} from "@phoenix/components/chart";
import { useTimeRangeSelectionKey } from "@phoenix/components/datetime";
import { useFrozenWhileHidden } from "@phoenix/hooks/useFrozenWhileHidden";
import type { ProjectEvaluatorResultAnnotation } from "@phoenix/hooks/useProjectEvaluatorResultAnnotations";
import type {
  ProjectEvaluatorTopLabelsPanelQuery,
  ProjectEvaluatorTopLabelsPanelQuery$data,
} from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorTopLabelsPanelQuery.graphql";
import {
  LabelBreakdownChart,
  type LabelBreakdownSegment,
  type LabelBreakdownView,
} from "@phoenix/pages/project/evaluators/LabelBreakdownChart";
import { formatResultLabel } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";

const VIEWS: ReadonlyArray<{ id: LabelBreakdownView; label: string }> = [
  { id: "donut", label: "Donut" },
  { id: "bar", label: "Bar" },
];

type TopLabelsProps = {
  projectEvaluatorId: string;
  resultAnnotation: ProjectEvaluatorResultAnnotation;
  timeRange: TimeRange;
  selectedLabel: string | null;
  onSelectedLabelChange: (label: string | null) => void;
};

/**
 * One output's results by label over the time range, most frequent first.
 * Choosing a label selects it.
 */
export function ProjectEvaluatorTopLabelsPanel({
  title,
  subtitle,
  ...props
}: TopLabelsProps & { title: string; subtitle: string }) {
  const [view, setView] = useState<LabelBreakdownView>("donut");
  const timeRangeSelectionKey = useTimeRangeSelectionKey();
  return (
    <DeferredChartPanel title={title} subtitle={subtitle} fillHeight>
      <ChartPanel
        // Shows the skeleton, and clears an error, for a new range or output.
        key={`${timeRangeSelectionKey} ${props.resultAnnotation.name}`}
        title={title}
        subtitle={subtitle}
        fillHeight
        actions={
          <ChartViewMenu aria-label="Choose label chart view">
            <ChartViewMenuField
              label="View"
              options={VIEWS}
              selectedKey={view}
              onSelectionChange={setView}
            />
          </ChartViewMenu>
        }
      >
        <TopLabels {...props} view={view} />
      </ChartPanel>
    </DeferredChartPanel>
  );
}

function TopLabels({
  projectEvaluatorId,
  resultAnnotation,
  timeRange,
  selectedLabel,
  onSelectedLabelChange,
  view,
}: TopLabelsProps & { view: LabelBreakdownView }) {
  const visibleTimeRange = useFrozenWhileHidden(timeRange);
  const data = useLazyLoadQuery<ProjectEvaluatorTopLabelsPanelQuery>(
    graphql`
      query ProjectEvaluatorTopLabelsPanelQuery(
        $projectEvaluatorId: ID!
        $timeRange: TimeRange!
        $annotationName: String!
      ) {
        projectEvaluator: node(id: $projectEvaluatorId) {
          ... on ProjectEvaluator {
            distribution(
              timeRange: $timeRange
              annotationName: $annotationName
            ) {
              evaluatedCount
              labelCounts {
                label
                isOther
                count
              }
            }
          }
        }
      }
    `,
    {
      projectEvaluatorId,
      timeRange: {
        start: visibleTimeRange.start.toISOString(),
        end: visibleTimeRange.end.toISOString(),
      },
      annotationName: resultAnnotation.name,
    },
    { fetchPolicy: "store-and-network" }
  );
  const getLabelColors = useConfigLabelColors(resultAnnotation.config);
  const segments = getLabelSegments({
    distribution: data.projectEvaluator.distribution,
    getLabelColors,
  });
  return (
    <ChartEmptyStateOverlay
      isEmpty={segments.length === 0}
      message="No labels in this time range"
      chartType="pie"
    >
      {segments.length === 0 ? null : (
        <LabelBreakdownChart
          segments={segments}
          view={view}
          selectedLabel={selectedLabel}
          onSelectedLabelChange={onSelectedLabelChange}
        />
      )}
    </ChartEmptyStateOverlay>
  );
}

/**
 * The labels with results, most frequent first, then the grouped remaining
 * labels and the results without a label, neither of which is one label to
 * select. Empty when no result has a label.
 * @param params
 * @param params.distribution - the output's results in the time range
 * @param params.getLabelColors - one color per label, in order
 */
function getLabelSegments({
  distribution,
  getLabelColors,
}: {
  distribution: ProjectEvaluatorTopLabelsPanelQuery$data["projectEvaluator"]["distribution"];
  getLabelColors: (labels: ReadonlyArray<string>) => ReadonlyArray<string>;
}): LabelBreakdownSegment[] {
  const labelCounts = distribution?.labelCounts ?? [];
  const labels = labelCounts
    .filter(({ isOther, count }) => !isOther && count > 0)
    .sort((left, right) => right.count - left.count);
  const labelColors = getLabelColors(labels.map(({ label }) => label));
  const otherCount = labelCounts.find(({ isOther }) => isOther)?.count ?? 0;
  const labeledCount = labelCounts.reduce((sum, { count }) => sum + count, 0);
  const unlabeledCount = (distribution?.evaluatedCount ?? 0) - labeledCount;
  if (labeledCount === 0) {
    return [];
  }
  return [
    ...labels.map(({ label, count }, index) => ({
      label,
      name: formatResultLabel(label),
      count,
      color: labelColors[index],
    })),
    {
      label: null,
      name: "Other labels (grouped)",
      count: otherCount,
      color: "var(--global-color-gray-500)",
    },
    {
      label: null,
      name: "(no label)",
      count: unlabeledCount,
      color: "var(--global-color-gray-300)",
    },
  ].filter(({ count }) => count > 0);
}
