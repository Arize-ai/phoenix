import type { ComponentType } from "react";
import invariant from "tiny-invariant";

import {
  ChartPanel,
  type ChartTypeIconType,
  DeferredChartPanel,
} from "@phoenix/components/chart";
import { useFrozenWhileHidden } from "@phoenix/hooks/useFrozenWhileHidden";
import type {
  BuiltInProjectMetricChartKey,
  AnnotationMetricLevel,
  ProjectMetricChartKey,
} from "@phoenix/pages/project/constants";
import {
  EVALUATOR_METRIC_CHART_KEYS,
  getProjectAnnotationMetricChartInfo,
  PROJECT_ANNOTATION_METRIC_CHART_DESCRIPTION,
  PROJECT_METRIC_CHART_KEYS,
} from "@phoenix/pages/project/constants";

import {
  CostOverTimeByEvaluatorTimeSeries,
  EvaluationLagByEvaluatorTimeSeries,
  EvaluationQueueSizeTimeSeries,
  EvaluationQueueThroughputTimeSeries,
  EvaluationsByEvaluatorTimeSeries,
  EvaluatorSharePanel,
  FailuresByEvaluatorTimeSeries,
} from "./EvaluatorActivityCharts";
import { LLMSpanCountTimeSeries } from "./LLMSpanCountTimeSeries";
import { LLMSpanErrorsTimeSeries } from "./LLMSpanErrorsTimeSeries";
import { ProjectAnnotationMetricPanel } from "./ProjectAnnotationMetrics";
import { SessionAnnotationScoreTimeSeries } from "./SessionAnnotationScoreTimeSeries";
import { SpanAnnotationScoreTimeSeries } from "./SpanAnnotationScoreTimeSeries";
import { SpanCountTimeSeries } from "./SpanCountTimeSeries";
import { ToolSpanCountTimeSeries } from "./ToolSpanCountTimeSeries";
import { ToolSpanErrorsTimeSeries } from "./ToolSpanErrorsTimeSeries";
import { TopModelsByCost } from "./TopModelsByCost";
import { TopModelsByToken } from "./TopModelsByToken";
import { TraceAnnotationScoreTimeSeries } from "./TraceAnnotationScoreTimeSeries";
import { TraceCountTimeSeries } from "./TraceCountTimeSeries";
import { TraceLatencyPercentilesTimeSeries } from "./TraceLatencyPercentilesTimeSeries";
import { TraceTokenCostTimeSeries } from "./TraceTokenCostTimeSeries";
import {
  TraceCompletionTokenDetailsTimeSeries,
  TracePromptTokenDetailsTimeSeries,
  TraceTokenCountTimeSeries,
} from "./TraceTokenCountTimeSeries";
import type {
  ProjectMetricChartPanelProps,
  ProjectMetricViewProps,
} from "./types";

export type ProjectMetricChart = {
  key: ProjectMetricChartKey;
  annotationLevel?: AnnotationMetricLevel;
  annotationName?: string;
  /**
   * Shown as the chart panel title and as the chart's name in chart pickers
   */
  name: string;
  /**
   * Shown as the chart panel subtitle and as the chart's description in
   * chart pickers
   */
  description: string;
  /**
   * The chart's visual archetype, used to render a small preview glyph in
   * chart pickers so a chart can be recognized by its shape.
   */
  chartType: ChartTypeIconType;
  Panel: ComponentType<ProjectMetricPanelProps>;
};

type ProjectMetricPanelProps = ProjectMetricViewProps & {
  annotationLevel?: AnnotationMetricLevel;
  annotationName?: string;
  fillHeight?: boolean;
  /** Panel title; the catalog entry's name when omitted. */
  title?: string;
  /** Panel subtitle; the catalog entry's description when omitted. */
  subtitle?: string;
};

type ProjectMetricChartDefinition = Omit<
  ProjectMetricChart,
  "key" | "Panel"
> & {
  /** What the chart shows, behind an info icon beside its title. */
  help?: string;
} & (
    | { Component: ComponentType<ProjectMetricViewProps> }
    /** A chart that renders its own panel, for controls in the panel header. */
    | { Panel: ComponentType<ProjectMetricChartPanelProps> }
  );

/**
 * The catalog of all project metric charts, keyed by chart key. The project
 * charts can be rendered on the metrics tab as well as added to the strip of
 * charts above the spans, traces and sessions tables; the evaluator charts to
 * the strip above the evaluators table.
 */
const CHART_DEFINITIONS: Record<
  BuiltInProjectMetricChartKey,
  ProjectMetricChartDefinition
> = {
  traffic: {
    name: "Traffic",
    description: "Spans by status",
    chartType: "bar",
    Component: SpanCountTimeSeries,
  },
  traces: {
    name: "Traces",
    description: "Overall volume of traces",
    chartType: "bar",
    Component: TraceCountTimeSeries,
  },
  latency: {
    name: "Trace latency",
    description: "Latency percentiles",
    chartType: "line",
    Component: TraceLatencyPercentilesTimeSeries,
  },
  cost: {
    name: "Cost",
    description: "Estimated cost in USD",
    chartType: "bar",
    Component: TraceTokenCostTimeSeries,
  },
  top_models_by_cost: {
    name: "Top models by cost",
    description: "Models ranked by estimated cost",
    chartType: "barHorizontal",
    Component: TopModelsByCost,
  },
  tokens: {
    name: "Token usage",
    description: "Tokens by prompt and completion",
    chartType: "bar",
    Component: TraceTokenCountTimeSeries,
  },
  top_models_by_tokens: {
    name: "Top models by tokens",
    description: "Models ranked by token usage",
    chartType: "barHorizontal",
    Component: TopModelsByToken,
  },
  prompt_token_details: {
    name: "Prompt token details",
    description: "Prompt tokens by input, cache, and audio parts",
    chartType: "bar",
    Component: TracePromptTokenDetailsTimeSeries,
  },
  completion_token_details: {
    name: "Completion token details",
    description: "Completion tokens by output, reasoning, and audio parts",
    chartType: "bar",
    Component: TraceCompletionTokenDetailsTimeSeries,
  },
  llm_spans: {
    name: "LLM spans",
    description: "LLM span count over time",
    chartType: "bar",
    Component: LLMSpanCountTimeSeries,
  },
  llm_span_errors: {
    name: "LLM span errors",
    description: "LLM spans with errors over time",
    chartType: "bar",
    Component: LLMSpanErrorsTimeSeries,
  },
  tool_spans: {
    name: "Tool spans",
    description: "Tool span count over time",
    chartType: "bar",
    Component: ToolSpanCountTimeSeries,
  },
  tool_span_errors: {
    name: "Tool span errors",
    description: "Tool spans with errors over time",
    chartType: "bar",
    Component: ToolSpanErrorsTimeSeries,
  },
  span_annotations: {
    name: "Span annotation scores",
    description: "Average span annotation scores",
    chartType: "line",
    Component: SpanAnnotationScoreTimeSeries,
  },
  trace_annotations: {
    name: "Trace annotation scores",
    description: "Average trace annotation scores",
    chartType: "line",
    Component: TraceAnnotationScoreTimeSeries,
  },
  session_annotations: {
    name: "Session annotation scores",
    description: "Average session annotation scores",
    chartType: "line",
    Component: SessionAnnotationScoreTimeSeries,
  },
  evaluation_queue_throughput: {
    name: "Added vs completed",
    description: "Evaluations added to and completed from the queue",
    chartType: "bar",
    help: "This project's evaluations queued (above) and finished (below) over time. When the top bar is taller, the queue grew.",
    Component: EvaluationQueueThroughputTimeSeries,
  },
  evaluation_queue_size: {
    name: "Queue size",
    description: "Evaluations in queue, and how many were processed",
    chartType: "line",
    help: "This project's evaluations in the queue over time.",
    Component: EvaluationQueueSizeTimeSeries,
  },
  evaluator_share: {
    name: "Evaluator share",
    description: "Each evaluator's part of cost, time, or evaluations",
    chartType: "barHorizontal",
    help: "Each evaluator's part of this project's evaluation cost, evaluation time, or evaluations over the time range. Evaluators with tracing off add no cost or time.",
    Panel: EvaluatorSharePanel,
  },
  evaluations_by_evaluator: {
    name: "Evaluations by evaluator",
    description: "Completed evaluations",
    chartType: "bar",
    help: "Evaluations each evaluator finished over time, not counting failures.",
    Component: EvaluationsByEvaluatorTimeSeries,
  },
  evaluation_lag_by_evaluator: {
    name: "Lag p95 by evaluator",
    description: "Time from added to completed",
    chartType: "line",
    help: "How long evaluations took from queued to finished, for 95% of each evaluator's evaluations.",
    Component: EvaluationLagByEvaluatorTimeSeries,
  },
  failures_by_evaluator: {
    name: "Failures by evaluator",
    description: "Failed evaluations",
    chartType: "line",
    help: "Evaluations each evaluator gave up on over time.",
    Component: FailuresByEvaluatorTimeSeries,
  },
  cost_over_time_by_evaluator: {
    name: "Cost over time by evaluator",
    description:
      "Estimated cost per interval; evaluators with tracing off add none",
    chartType: "bar",
    help: "Evaluation cost per evaluator over time. Evaluators with tracing off add no cost.",
    Component: CostOverTimeByEvaluatorTimeSeries,
  },
};

function createProjectMetricPanel(
  definition: ProjectMetricChartDefinition
): ComponentType<ProjectMetricPanelProps> {
  const { name, description, help } = definition;
  return function ProjectMetricPanel({
    fillHeight = false,
    title,
    subtitle,
    ...props
  }) {
    if ("Panel" in definition) {
      return (
        <definition.Panel
          {...props}
          title={title ?? name}
          subtitle={subtitle ?? description}
          help={help}
          fillHeight={fillHeight}
        />
      );
    }
    const { Component } = definition;
    return (
      <ChartPanel
        title={title ?? name}
        subtitle={subtitle ?? description}
        help={help}
        fillHeight={fillHeight}
      >
        <Component {...props} />
      </ChartPanel>
    );
  };
}

/**
 * The built-in chart objects, built once so repeated lookups return stable
 * references. Annotation chart objects are derived from their keys and share
 * one stable panel component.
 */
const CHARTS_BY_KEY = Object.fromEntries(
  [...PROJECT_METRIC_CHART_KEYS, ...EVALUATOR_METRIC_CHART_KEYS].map((key) => {
    const definition = CHART_DEFINITIONS[key];
    return [
      key,
      {
        key,
        name: definition.name,
        description: definition.description,
        chartType: definition.chartType,
        Panel: createProjectMetricPanel(definition),
      },
    ];
  })
) as Record<BuiltInProjectMetricChartKey, ProjectMetricChart>;

function ProjectAnnotationChartPanel({
  annotationLevel,
  annotationName,
  ...props
}: ProjectMetricPanelProps) {
  invariant(
    annotationLevel != null,
    "annotationLevel is required for a project annotation metric chart"
  );
  invariant(
    annotationName != null,
    "annotationName is required for a project annotation metric chart"
  );
  return (
    <ProjectAnnotationMetricPanel
      {...props}
      annotationLevel={annotationLevel}
      annotationName={annotationName}
    />
  );
}

type DeferredProjectMetricPanelProps = ProjectMetricViewProps & {
  chart: ProjectMetricChart;
  fillHeight?: boolean;
  /** Panel title; the catalog entry's name when omitted. */
  title?: string;
  /** Panel subtitle; the catalog entry's description when omitted. */
  subtitle?: string;
};

/**
 * A catalog chart wrapped in a {@link DeferredChartPanel} so it doesn't fetch
 * until scrolled into view. The placeholder's title and subtitle come from
 * the same source as the chart's — the overrides when given, the catalog
 * entry otherwise — so they can't drift apart.
 */
export function DeferredProjectMetricPanel({
  chart,
  fillHeight = false,
  title,
  subtitle,
  ...props
}: DeferredProjectMetricPanelProps) {
  return (
    <DeferredChartPanel
      title={title ?? chart.name}
      subtitle={subtitle ?? chart.description}
      fillHeight={fillHeight}
    >
      <MetricPanelWithFrozenTimeRange
        chart={chart}
        fillHeight={fillHeight}
        title={title}
        subtitle={subtitle}
        {...props}
      />
    </DeferredChartPanel>
  );
}

/**
 * Split out so useFrozenWhileHidden runs inside the deferred panel's
 * visibility context: the time range is a query variable, and a live range
 * advancing while the chart is hidden would refetch data the user can't see.
 */
function MetricPanelWithFrozenTimeRange({
  chart,
  timeRange,
  fillHeight,
  ...props
}: DeferredProjectMetricPanelProps) {
  const visibleTimeRange = useFrozenWhileHidden(timeRange);
  return (
    <chart.Panel
      {...props}
      timeRange={visibleTimeRange}
      annotationLevel={chart.annotationLevel}
      annotationName={chart.annotationName}
      fillHeight={fillHeight}
    />
  );
}

export const getProjectMetricChart = (
  key: ProjectMetricChartKey
): ProjectMetricChart => {
  const annotationInfo = getProjectAnnotationMetricChartInfo(key);
  if (annotationInfo == null) {
    return CHARTS_BY_KEY[key as BuiltInProjectMetricChartKey];
  }
  const { view: annotationLevel, annotationName } = annotationInfo;
  return {
    key,
    annotationLevel,
    annotationName,
    name: annotationName,
    description: PROJECT_ANNOTATION_METRIC_CHART_DESCRIPTION,
    // An annotation's view (line or bars) is only known once its metric data
    // loads, so the catalog shows a neutral line glyph.
    chartType: "line",
    Panel: ProjectAnnotationChartPanel,
  };
};

export const getProjectMetricCharts = (
  keys: readonly ProjectMetricChartKey[]
): ProjectMetricChart[] => keys.map(getProjectMetricChart);

/**
 * The project metric charts in display order.
 */
export const PROJECT_METRIC_CHARTS: ProjectMetricChart[] =
  getProjectMetricCharts(PROJECT_METRIC_CHART_KEYS);

/**
 * The evaluator metric charts in display order.
 */
export const EVALUATOR_METRIC_CHARTS: ProjectMetricChart[] =
  getProjectMetricCharts(EVALUATOR_METRIC_CHART_KEYS);
