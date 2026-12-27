import { Fragment, memo, type ReactNode, Suspense } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";
import { useParams } from "react-router";

import { Flex, useTimeRange } from "@phoenix/components";
import type { ProjectMetricChartKey } from "@phoenix/pages/project/constants";
import type { ProjectMetricsPageEvaluatorCountQuery } from "@phoenix/pages/project/metrics/__generated__/ProjectMetricsPageEvaluatorCountQuery.graphql";

import {
  DeferredProjectMetricPanel,
  getProjectMetricChart,
} from "./chartCatalog";
import {
  metricsPanelsColumnCSS,
  metricsScrollContainerCSS,
} from "./metricsLayout";
import { ProjectAnnotationMetricsGrid } from "./ProjectAnnotationMetrics";
import { useClosedTimeRange } from "./useClosedTimeRange";

type MetricPageRow = {
  charts: ProjectMetricChartKey[];
  /** Shown only for a project with evaluators, whose activity it charts. */
  requiresEvaluators?: true;
};

/**
 * The charts from the chart catalog shown on the metrics page, row by row.
 */
const METRIC_PAGE_ROWS: MetricPageRow[] = [
  { charts: ["traces"] },
  { charts: ["latency"] },
  { charts: ["cost", "top_models_by_cost"] },
  {
    charts: ["cost_over_time_by_evaluator", "evaluator_share"],
    requiresEvaluators: true,
  },
  { charts: ["tokens", "top_models_by_tokens"] },
  { charts: ["prompt_token_details", "completion_token_details"] },
  { charts: ["llm_spans", "llm_span_errors"] },
  { charts: ["tool_spans", "tool_span_errors"] },
];

export function ProjectMetricsPage() {
  const { projectId } = useParams();
  if (!projectId) {
    throw new Error("projectId is required");
  }

  const timeRange = useClosedTimeRange();
  const { setCustomTimeRange } = useTimeRange();

  return (
    <main css={metricsScrollContainerCSS}>
      <MetricPanels
        projectId={projectId}
        timeRange={timeRange}
        onTimeRangeSelected={setCustomTimeRange}
      />
    </main>
  );
}
const MetricPanels = memo(function MetricPanels({
  projectId,
  timeRange,
  onTimeRangeSelected,
}: {
  projectId: string;
  timeRange: TimeRange;
  onTimeRangeSelected: (timeRange: TimeRange) => void;
}) {
  return (
    <div css={metricsPanelsColumnCSS}>
      {METRIC_PAGE_ROWS.map(({ charts, requiresEvaluators }) => {
        const metricRow = (
          <MetricRow
            projectId={projectId}
            timeRange={timeRange}
            onTimeRangeSelected={onTimeRangeSelected}
            row={charts}
          />
        );
        return (
          <Fragment key={charts.join("+")}>
            {requiresEvaluators ? (
              <Suspense fallback={null}>
                <IfProjectHasEvaluators projectId={projectId}>
                  {metricRow}
                </IfProjectHasEvaluators>
              </Suspense>
            ) : (
              metricRow
            )}
          </Fragment>
        );
      })}
      <MetricRow
        projectId={projectId}
        timeRange={timeRange}
        onTimeRangeSelected={onTimeRangeSelected}
        row={["span_annotations"]}
      />
      <ProjectAnnotationMetricsGrid
        annotationLevel="spans"
        projectId={projectId}
        timeRange={timeRange}
        onTimeRangeSelected={onTimeRangeSelected}
      />
      <MetricRow
        projectId={projectId}
        timeRange={timeRange}
        onTimeRangeSelected={onTimeRangeSelected}
        row={["trace_annotations"]}
      />
      <ProjectAnnotationMetricsGrid
        annotationLevel="traces"
        projectId={projectId}
        timeRange={timeRange}
        onTimeRangeSelected={onTimeRangeSelected}
      />
      <MetricRow
        projectId={projectId}
        timeRange={timeRange}
        onTimeRangeSelected={onTimeRangeSelected}
        row={["session_annotations"]}
      />
      <ProjectAnnotationMetricsGrid
        annotationLevel="sessions"
        projectId={projectId}
        timeRange={timeRange}
        onTimeRangeSelected={onTimeRangeSelected}
      />
    </div>
  );
});

function IfProjectHasEvaluators({
  projectId,
  children,
}: {
  projectId: string;
  children: ReactNode;
}) {
  const data = useLazyLoadQuery<ProjectMetricsPageEvaluatorCountQuery>(
    graphql`
      query ProjectMetricsPageEvaluatorCountQuery($projectId: ID!) {
        project: node(id: $projectId) {
          ... on Project {
            evaluatorCount
          }
        }
      }
    `,
    { projectId },
    // The project page reads the count too, so it is usually in the store.
    { fetchPolicy: "store-or-network" }
  );
  return (data.project?.evaluatorCount ?? 0) > 0 ? children : null;
}

function MetricRow({
  projectId,
  timeRange,
  onTimeRangeSelected,
  row,
}: {
  projectId: string;
  timeRange: TimeRange;
  onTimeRangeSelected: (timeRange: TimeRange) => void;
  row: ProjectMetricChartKey[];
}) {
  return (
    <Flex direction="row" gap="size-200">
      {row.map((chartKey) => (
        <DeferredProjectMetricPanel
          key={chartKey}
          chart={getProjectMetricChart(chartKey)}
          projectId={projectId}
          timeRange={timeRange}
          onTimeRangeSelected={onTimeRangeSelected}
        />
      ))}
    </Flex>
  );
}
