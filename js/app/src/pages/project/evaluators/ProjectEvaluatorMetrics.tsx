import { memo } from "react";
import { graphql, useFragment } from "react-relay";

import { Alert, Flex } from "@phoenix/components";
import { ChartPanel, DeferredChartPanel } from "@phoenix/components/chart";
import {
  type ProjectEvaluatorResultAnnotation,
  useProjectEvaluatorResultAnnotations,
} from "@phoenix/hooks/useProjectEvaluatorResultAnnotations";
import type { AnnotationMetricLevel } from "@phoenix/pages/project/constants";
import { ProjectEvaluatorEvaluationsTimeSeries } from "@phoenix/pages/project/evaluators/ProjectEvaluatorEvaluationsTimeSeries";
import {
  DeferredProjectMetricPanel,
  getProjectMetricChart,
} from "@phoenix/pages/project/metrics/chartCatalog";
import {
  metricsPanelsColumnCSS,
  metricsScrollContainerCSS,
} from "@phoenix/pages/project/metrics/metricsLayout";
import { DeferredProjectAnnotationMetricPanel } from "@phoenix/pages/project/metrics/ProjectAnnotationMetrics";
import { assertUnreachable } from "@phoenix/typeUtils";

import type {
  EvaluationTarget,
  ProjectEvaluatorMetrics_projectEvaluator$key,
} from "./__generated__/ProjectEvaluatorMetrics_projectEvaluator.graphql";

function getAnnotationLevel(
  evaluationTarget: EvaluationTarget
): AnnotationMetricLevel {
  switch (evaluationTarget) {
    case "SPAN":
      return "spans";
    case "SESSION":
      return "sessions";
    case "TRACE":
      return "traces";
    default:
      return assertUnreachable(evaluationTarget);
  }
}

/**
 * The metrics tab of the project evaluator details page: how the evaluator's
 * results are trending on the evaluated project, and what its own runs cost
 * and how long they take, read from its own trace project.
 */
export function ProjectEvaluatorMetrics({
  projectEvaluator,
  timeRange,
  onTimeRangeSelected,
}: {
  projectEvaluator: ProjectEvaluatorMetrics_projectEvaluator$key;
  timeRange: TimeRange;
  /** Called when a brush selection on a panel narrows the range. */
  onTimeRangeSelected: (timeRange: TimeRange) => void;
}) {
  const data = useFragment(
    graphql`
      fragment ProjectEvaluatorMetrics_projectEvaluator on ProjectEvaluator {
        id
        evaluationTarget
        tracingEnabled
        project {
          id
        }
        traceProject {
          id
        }
        ...useProjectEvaluatorResultAnnotationsFragment
      }
    `,
    projectEvaluator
  );
  // The evaluated project has no annotation configs for this evaluator's
  // results, so the results charts take their names and optimization metadata
  // from the evaluator.
  const resultAnnotations = useProjectEvaluatorResultAnnotations(data);
  return (
    <div css={metricsScrollContainerCSS}>
      {data.tracingEnabled ? null : (
        <Alert variant="info" banner title="Tracing is off">
          Cost and latency charts show traced evaluations only. Turn on tracing
          under Advanced to record a trace of each evaluation.
        </Alert>
      )}
      <ProjectEvaluatorMetricPanels
        projectEvaluatorId={data.id}
        evaluatedProjectId={data.project.id}
        traceProjectId={data.traceProject.id}
        annotationLevel={getAnnotationLevel(data.evaluationTarget)}
        resultAnnotations={resultAnnotations}
        timeRange={timeRange}
        onTimeRangeSelected={onTimeRangeSelected}
      />
    </div>
  );
}

const ProjectEvaluatorMetricPanels = memo(
  function ProjectEvaluatorMetricPanels({
    projectEvaluatorId,
    evaluatedProjectId,
    traceProjectId,
    annotationLevel,
    resultAnnotations,
    timeRange,
    onTimeRangeSelected,
  }: {
    projectEvaluatorId: string;
    /** The project whose spans or sessions this evaluator annotates. */
    evaluatedProjectId: string;
    /** The evaluator's own trace project, minted when the evaluator is created. */
    traceProjectId: string;
    annotationLevel: AnnotationMetricLevel;
    /** The annotations the evaluator writes, named the way its runs persist them. */
    resultAnnotations: ReadonlyArray<ProjectEvaluatorResultAnnotation>;
    timeRange: TimeRange;
    onTimeRangeSelected: (timeRange: TimeRange) => void;
  }) {
    const evaluatorTraceChartProps = {
      projectId: traceProjectId,
      timeRange,
      onTimeRangeSelected,
    };
    return (
      <div css={metricsPanelsColumnCSS}>
        <Flex direction="row" gap="size-200">
          {resultAnnotations.map((annotation) => (
            <DeferredProjectAnnotationMetricPanel
              key={annotation.name}
              projectId={evaluatedProjectId}
              annotationLevel={annotationLevel}
              annotationName={annotation.name}
              annotationConfig={annotation.config}
              // A lone result annotation needs no name to tell it apart.
              title={
                resultAnnotations.length > 1
                  ? annotation.name
                  : "Evaluation Results"
              }
              subtitle="Scores and labels produced over time"
              onlineEvaluationResultsOnly
              timeRange={timeRange}
              onTimeRangeSelected={onTimeRangeSelected}
            />
          ))}
        </Flex>
        <Flex direction="row" gap="size-200">
          <DeferredChartPanel
            title="Evaluations"
            subtitle="Evaluations over time by status"
          >
            <ChartPanel
              title="Evaluations"
              subtitle="Evaluations over time by status"
            >
              <ProjectEvaluatorEvaluationsTimeSeries
                projectId={evaluatedProjectId}
                projectEvaluatorId={projectEvaluatorId}
                timeRange={timeRange}
                onTimeRangeSelected={onTimeRangeSelected}
              />
            </ChartPanel>
          </DeferredChartPanel>
          <DeferredProjectMetricPanel
            chart={getProjectMetricChart("latency")}
            title="Evaluation latency"
            subtitle="Latency percentiles of evaluations"
            {...evaluatorTraceChartProps}
          />
        </Flex>
        <Flex direction="row" gap="size-200">
          <DeferredProjectMetricPanel
            chart={getProjectMetricChart("cost")}
            title="Evaluation cost"
            subtitle="Estimated LLM cost of evaluations in USD"
            {...evaluatorTraceChartProps}
          />
        </Flex>
      </div>
    );
  }
);
