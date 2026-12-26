import type { ReactNode } from "react";
import { Group, Panel } from "react-resizable-panels";

import {
  Button,
  Flex,
  Icon,
  Icons,
  MenuContainer,
  MenuTrigger,
  View,
} from "@phoenix/components";
import {
  ChartPanel,
  ChartPanelStrip,
  DeferredChartPanel,
  METRIC_CHARTS_CONTENT_PANEL_ID,
  MetricChartsPanel,
  MetricsChartSelector,
  useMetricChartsLayout,
} from "@phoenix/components/chart";
import { useTimeRangeSelectionKey } from "@phoenix/components/datetime";
import { usePreferencesContext } from "@phoenix/contexts/PreferencesContext";
import {
  getSelectedEvaluationCharts,
  mergeEvaluationChartSelection,
  type ProjectEvaluatorEvaluationChart,
} from "@phoenix/pages/project/evaluators/projectEvaluatorEvaluationChartCatalog";
import { ProjectEvaluatorEvaluationsTimeSeries } from "@phoenix/pages/project/evaluators/ProjectEvaluatorEvaluationsTimeSeries";
import { formatResultLabel } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { EvaluatorResultAnnotationMetricPanel } from "@phoenix/pages/project/evaluators/projectEvaluatorMetricPanels";
import { ProjectEvaluatorTopLabelsPanel } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTopLabelsPanel";
import {
  getAnnotationLevel,
  type ProjectEvaluatorTarget,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import type { EvaluationResultSelection } from "@phoenix/pages/project/evaluators/useEvaluationResultSelection";
import {
  DeferredProjectMetricPanel,
  getProjectMetricChart,
} from "@phoenix/pages/project/metrics/chartCatalog";
import { assertUnreachable } from "@phoenix/typeUtils";

type EvaluationChartsProps = {
  projectEvaluatorId: string;
  /** The project whose spans, traces, or sessions the evaluator annotates. */
  evaluatedProjectId: string;
  /** The project the evaluator's own traces are in. */
  traceProjectId: string;
  evaluationTarget: ProjectEvaluatorTarget;
  isTracingEnabled: boolean;
  selection: EvaluationResultSelection;
  /** The output on show, or null for an evaluator that has only one. */
  outputName: string | null;
  timeRange: TimeRange;
  onTimeRangeSelected: (timeRange: TimeRange) => void;
};

/**
 * The selected charts above the evaluations, in a resizable panel that the
 * table content fills below. With no chart selected, the content takes the
 * space. Each chart loads and fails on its own.
 */
export function ProjectEvaluatorEvaluationChartsPanelGroup({
  availableCharts,
  children,
  ...chartProps
}: EvaluationChartsProps & {
  availableCharts: ReadonlyArray<ProjectEvaluatorEvaluationChart>;
  children: ReactNode;
}) {
  const selectedKeys = usePreferencesContext(
    (state) => state.projectEvaluatorEvaluationChartKeys
  );
  const charts = getSelectedEvaluationCharts({ selectedKeys, availableCharts });
  const hasCharts = charts.length > 0;
  const chartsLayout = useMetricChartsLayout({
    id: "project-evaluator-evaluations-metrics-layout",
    isChartsPanelShown: hasCharts,
  });
  return (
    <Group orientation="vertical" {...chartsLayout}>
      {hasCharts && (
        <MetricChartsPanel>
          <View paddingTop="size-100" height="100%">
            <ChartPanelStrip chartCount={charts.length} hasPageGutters>
              {charts.map((chart) => (
                <EvaluationChartPanel
                  key={chart.key}
                  chart={chart}
                  {...chartProps}
                />
              ))}
            </ChartPanelStrip>
          </View>
        </MetricChartsPanel>
      )}
      <Panel id={METRIC_CHARTS_CONTENT_PANEL_ID}>{children}</Panel>
    </Group>
  );
}

function EvaluationChartPanel({
  chart,
  projectEvaluatorId,
  evaluatedProjectId,
  traceProjectId,
  evaluationTarget,
  isTracingEnabled,
  selection,
  outputName,
  timeRange,
  onTimeRangeSelected,
}: EvaluationChartsProps & { chart: ProjectEvaluatorEvaluationChart }) {
  const timeRangeSelectionKey = useTimeRangeSelectionKey();
  const { resultAnnotation, optimisticLabel, selectLabel } = selection;
  const targetStart =
    evaluationTarget === "SESSION" ? "session start" : "trace start";
  const outputChartTitle =
    outputName == null ? chart.name : `${chart.name} · ${outputName}`;
  const timeRangeProps = { timeRange, onTimeRangeSelected };
  const tracedOnly = isTracingEnabled
    ? ""
    : "; tracing is off, so new evaluations add none";
  switch (chart.key) {
    case "results":
      return (
        <EvaluatorResultAnnotationMetricPanel
          key={resultAnnotation.name}
          evaluatedProjectId={evaluatedProjectId}
          annotationLevel={getAnnotationLevel(evaluationTarget)}
          annotation={resultAnnotation}
          title={outputChartTitle}
          subtitle={
            optimisticLabel == null
              ? `Scores and labels by ${targetStart}`
              : `Share labeled ${formatResultLabel(optimisticLabel)} by ${targetStart}`
          }
          selectedLabel={optimisticLabel}
          fillHeight
          {...timeRangeProps}
        />
      );
    case "labels":
      return (
        <ProjectEvaluatorTopLabelsPanel
          title={outputChartTitle}
          subtitle={`Share of results by ${targetStart}`}
          projectEvaluatorId={projectEvaluatorId}
          resultAnnotation={resultAnnotation}
          timeRange={timeRange}
          selectedLabel={optimisticLabel}
          onSelectedLabelChange={selectLabel}
        />
      );
    case "status": {
      const header = {
        title: chart.name,
        subtitle: "Evaluated and failed by run time",
      };
      return (
        <DeferredChartPanel {...header} fillHeight>
          <ChartPanel key={timeRangeSelectionKey} {...header} fillHeight>
            <ProjectEvaluatorEvaluationsTimeSeries
              projectEvaluatorId={projectEvaluatorId}
              {...timeRangeProps}
            />
          </ChartPanel>
        </DeferredChartPanel>
      );
    }
    case "cost":
      return (
        <DeferredProjectMetricPanel
          key={timeRangeSelectionKey}
          chart={getProjectMetricChart("cost")}
          title={chart.name}
          subtitle={`Estimated cost in USD by run time${tracedOnly}`}
          projectId={traceProjectId}
          fillHeight
          {...timeRangeProps}
        />
      );
    case "latency":
      return (
        <DeferredProjectMetricPanel
          key={timeRangeSelectionKey}
          chart={getProjectMetricChart("latency")}
          title={chart.name}
          subtitle={`Latency percentiles by run time${tracedOnly}`}
          projectId={traceProjectId}
          fillHeight
          {...timeRangeProps}
        />
      );
    default:
      return assertUnreachable(chart.key);
  }
}

/** The "Charts" button that picks which charts the tab shows, and in what order. */
export function ProjectEvaluatorEvaluationChartsSelector({
  availableCharts,
}: {
  availableCharts: ReadonlyArray<ProjectEvaluatorEvaluationChart>;
}) {
  const savedKeys = usePreferencesContext(
    (state) => state.projectEvaluatorEvaluationChartKeys
  );
  const setSavedKeys = usePreferencesContext(
    (state) => state.setProjectEvaluatorEvaluationChartKeys
  );
  return (
    <MenuTrigger>
      <Button aria-label="Select metric charts">
        <Flex direction="row" alignItems="center" gap="size-100">
          <Icon svg={<Icons.BarChart />} />
          Charts
        </Flex>
      </Button>
      <MenuContainer placement="bottom end">
        <MetricsChartSelector
          options={availableCharts}
          selectedKeys={getSelectedEvaluationCharts({
            selectedKeys: savedKeys,
            availableCharts,
          }).map(({ key }) => key)}
          onSelectionChange={(nextKeys) =>
            setSavedKeys(
              mergeEvaluationChartSelection({
                savedKeys,
                nextKeys,
                availableCharts,
              })
            )
          }
        />
      </MenuContainer>
    </MenuTrigger>
  );
}
