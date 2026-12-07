import { css } from "@emotion/react";
import { addMinutes, startOfMinute, subDays } from "date-fns";
import { Suspense, useState } from "react";
import { Focusable } from "react-aria";
import { useFragment, useLazyLoadQuery } from "react-relay";
import { graphql } from "relay-runtime";

import {
  Alert,
  Flex,
  Link,
  Skeleton,
  Text,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
  TriggerWrap,
} from "@phoenix/components";
import { CanViewSandboxes } from "@phoenix/components/auth";
import {
  CHART_PANEL_STRIP_DEFAULT_HEIGHT_PIXELS,
  ChartPanel,
  ChartPanelStrip,
} from "@phoenix/components/chart";
import { Badge } from "@phoenix/components/core/badge";
import { useProjectEvaluatorResultAnnotations } from "@phoenix/hooks/useProjectEvaluatorResultAnnotations";
import { useTimeFormatters } from "@phoenix/hooks/useTimeFormatters";
import type {
  ProjectEvaluatorStats_projectEvaluator$data,
  ProjectEvaluatorStats_projectEvaluator$key,
} from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorStats_projectEvaluator.graphql";
import type { ProjectEvaluatorStatsDailyRatesQuery } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorStatsDailyRatesQuery.graphql";
import { formatQueueCount } from "@phoenix/pages/project/evaluators/evaluationQueueCounts";
import {
  formatElapsedShort,
  formatRelativeOrNever,
} from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { EvaluatorResultAnnotationMetricPanel } from "@phoenix/pages/project/evaluators/projectEvaluatorMetricPanels";
import {
  StatField,
  StatFieldList,
} from "@phoenix/pages/project/evaluators/projectEvaluatorStatFields";
import {
  getProjectEvaluatorStatus,
  isProjectEvaluatorSandboxUnavailable,
} from "@phoenix/pages/project/evaluators/projectEvaluatorStatus";
import { ProjectEvaluatorProjectTimeShare } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTimeShare";
import { getAnnotationLevel } from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";

/** Matches the height of the metric chart strips above the tables. */
const stripCSS = css`
  height: ${CHART_PANEL_STRIP_DEFAULT_HEIGHT_PIXELS}px;
`;

/**
 * The stats strip at the top of the evaluator overview: the evaluator's results
 * over the page's selected time range, its activity, and the last run error as
 * a banner above. Run volume, latency and cost are on the Metrics tab.
 */
export function ProjectEvaluatorStats({
  projectEvaluatorRef,
  timeRange,
  onTimeRangeSelected,
}: {
  projectEvaluatorRef: ProjectEvaluatorStats_projectEvaluator$key;
  /** The page's selected time range, shared with the Metrics tab. */
  timeRange: TimeRange;
  /** Called when a brush selection on a panel narrows the range. */
  onTimeRangeSelected: (timeRange: TimeRange) => void;
}) {
  const projectEvaluator = useFragment(
    graphql`
      fragment ProjectEvaluatorStats_projectEvaluator on ProjectEvaluator {
        id
        createdAt
        evaluationTarget
        filterCondition
        samplingRate
        evaluationDelaySeconds
        project {
          id
        }
        evaluator {
          kind
          ... on CodeEvaluator {
            sandboxConfig {
              enabled
              provider {
                enabled
              }
            }
          }
        }
        runSummary {
          status
          allArrivalsDeclined
          lastRunAt
          queuedCount
          oldestWaitingOrRetryingAt
          lastError
        }
        tracingEnabled
        ...useProjectEvaluatorResultAnnotationsFragment
      }
    `,
    projectEvaluatorRef
  );
  const resultAnnotations =
    useProjectEvaluatorResultAnnotations(projectEvaluator);
  const annotationLevel = getAnnotationLevel(projectEvaluator.evaluationTarget);
  const { runSummary } = projectEvaluator;
  const panelProps = { timeRange, onTimeRangeSelected, fillHeight: true };
  // An array so the strip's chartCount cannot drift from the rendered panels.
  const panels = [
    // The evaluator's own results lead the strip.
    ...resultAnnotations.map((annotation) => (
      <EvaluatorResultAnnotationMetricPanel
        key={annotation.name}
        evaluatedProjectId={projectEvaluator.project.id}
        annotationLevel={annotationLevel}
        annotation={annotation}
        // A lone result annotation needs no name to tell it apart.
        title={resultAnnotations.length > 1 ? annotation.name : "Annotations"}
        {...panelProps}
      />
    )),
    <ProjectEvaluatorActivityPanel
      key="activity"
      projectEvaluator={projectEvaluator}
      timeRange={timeRange}
    />,
  ];

  return (
    <>
      {runSummary.status === "ERROR" && runSummary.lastError ? (
        <Alert variant="danger" title="Last error">
          <Text size="S" fontFamily="mono">
            {runSummary.lastError}
          </Text>
        </Alert>
      ) : null}
      <div css={stripCSS}>
        <ChartPanelStrip chartCount={panels.length}>{panels}</ChartPanelStrip>
      </div>
    </>
  );
}

/** The evaluator's status, queue, load and daily rates, tiled like the metric panels. */
function ProjectEvaluatorActivityPanel({
  projectEvaluator,
  timeRange,
}: {
  projectEvaluator: ProjectEvaluatorStats_projectEvaluator$data;
  /** The page's selected time range, which the time share covers. */
  timeRange: TimeRange;
}) {
  const { runSummary } = projectEvaluator;
  const status = getProjectEvaluatorStatus({ projectEvaluator });
  const { shortDateFormatter, fullTimeFormatter } = useTimeFormatters();
  // Held here, outside the suspending rates, so their retries reuse one range and query.
  const [dailyRateTimeRange] = useState(() => {
    // Through the end of the current minute, so the latest runs count.
    const end = addMinutes(startOfMinute(new Date()), 1);
    return {
      start: subDays(end, DAILY_RATE_DAYS).toISOString(),
      end: end.toISOString(),
    };
  });
  return (
    <ChartPanel title="Activity" subtitle="Status, queue, and load" fillHeight>
      <StatFieldList>
        <StatField label="status">
          <Flex direction="row" gap="size-100" alignItems="center">
            {status.explanation ? (
              <TooltipTrigger delay={0}>
                <Focusable>
                  <Badge variant={status.variant}>{status.label}</Badge>
                </Focusable>
                <Tooltip>
                  <TooltipArrow />
                  <Text size="XS">{status.explanation}</Text>
                </Tooltip>
              </TooltipTrigger>
            ) : (
              <Badge variant={status.variant}>{status.label}</Badge>
            )}
            {runSummary.status === "ERROR" &&
            isProjectEvaluatorSandboxUnavailable(projectEvaluator.evaluator) ? (
              <CanViewSandboxes>
                <Link to="/settings/sandboxes">Sandbox settings</Link>
              </CanViewSandboxes>
            ) : null}
          </Flex>
        </StatField>
        <StatField label="last evaluated">
          {runSummary.lastRunAt == null ? (
            <Text size="S">{formatRelativeOrNever(runSummary.lastRunAt)}</Text>
          ) : (
            // Relative time, with the absolute timestamp on hover.
            <TooltipTrigger delay={64}>
              <TriggerWrap>
                <Text size="S">
                  {formatRelativeOrNever(runSummary.lastRunAt)}
                </Text>
              </TriggerWrap>
              <Tooltip>
                <TooltipArrow />
                {fullTimeFormatter(new Date(runSummary.lastRunAt))}
              </Tooltip>
            </TooltipTrigger>
          )}
        </StatField>
        <StatField label="in queue">
          <Text size="S">
            {formatQueueCount(runSummary.queuedCount)}
            {runSummary.oldestWaitingOrRetryingAt != null
              ? ` · ${formatElapsedShort(runSummary.oldestWaitingOrRetryingAt)} waiting`
              : ""}
          </Text>
        </StatField>
        <StatField
          label="eval time share"
          help="Share of this project's evaluation time in the time range."
        >
          <ProjectEvaluatorProjectTimeShare
            projectEvaluatorId={projectEvaluator.id}
            projectId={projectEvaluator.project.id}
            timeRange={{
              start: timeRange.start.toISOString(),
              end: timeRange.end.toISOString(),
            }}
            isTracingEnabled={projectEvaluator.tracingEnabled}
            size="S"
            fontFamily="default"
          />
        </StatField>
        <Suspense
          fallback={
            <ProjectEvaluatorDailyRateField evaluated={null} failed={null} />
          }
        >
          <ProjectEvaluatorDailyRates
            projectEvaluatorId={projectEvaluator.id}
            timeRange={dailyRateTimeRange}
          />
        </Suspense>
        <StatField label="created">
          <Text size="S">
            <time dateTime={projectEvaluator.createdAt}>
              {shortDateFormatter(new Date(projectEvaluator.createdAt))}
            </time>
          </Text>
        </StatField>
      </StatFieldList>
    </ChartPanel>
  );
}

const DAILY_RATE_DAYS = 7;

const dailyRateFormatter = new Intl.NumberFormat(undefined, {
  maximumFractionDigits: 1,
});

/** Evaluations completed and given up on per day, averaged over the last week. */
function ProjectEvaluatorDailyRates({
  projectEvaluatorId,
  timeRange,
}: {
  projectEvaluatorId: string;
  timeRange: { start: string; end: string };
}) {
  const data = useLazyLoadQuery<ProjectEvaluatorStatsDailyRatesQuery>(
    graphql`
      query ProjectEvaluatorStatsDailyRatesQuery(
        $projectEvaluatorId: ID!
        $timeRange: TimeRange!
      ) {
        projectEvaluator: node(id: $projectEvaluatorId) {
          ... on ProjectEvaluator {
            failureSummary(timeRange: $timeRange) {
              evaluatedCount
              failedCount
            }
          }
        }
      }
    `,
    { projectEvaluatorId, timeRange }
  );
  const summary = data.projectEvaluator?.failureSummary;
  return (
    <ProjectEvaluatorDailyRateField
      evaluated={(summary?.evaluatedCount ?? 0) / DAILY_RATE_DAYS}
      failed={(summary?.failedCount ?? 0) / DAILY_RATE_DAYS}
    />
  );
}

function ProjectEvaluatorDailyRateField({
  evaluated,
  failed,
}: {
  /** Null while loading. */
  evaluated: number | null;
  /** Null while loading. */
  failed: number | null;
}) {
  return (
    <StatField label={`per day (${DAILY_RATE_DAYS}d)`}>
      {evaluated == null || failed == null ? (
        <span role="status" aria-busy="true" aria-label="Loading">
          <Skeleton width={140} height="var(--global-dimension-size-150)" />
        </span>
      ) : (
        <Text size="S">
          {`${dailyRateFormatter.format(evaluated)} evaluated · `}
          <Text size="S" color={failed > 0 ? "danger" : undefined}>
            {`${dailyRateFormatter.format(failed)} failed`}
          </Text>
        </Text>
      )}
    </StatField>
  );
}
