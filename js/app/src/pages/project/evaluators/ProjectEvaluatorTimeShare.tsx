import { css } from "@emotion/react";
import { Suspense } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";

import type { TextProps } from "@phoenix/components";
import {
  Flex,
  RichTooltip,
  Skeleton,
  Text,
  TooltipTrigger,
  TriggerWrap,
} from "@phoenix/components";
import { ErrorBoundary } from "@phoenix/components/exception";
import type { ProjectEvaluatorTimeShareQuery } from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorTimeShareQuery.graphql";
import { formatLag } from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { ProjectEvaluatorTracingOffValue } from "@phoenix/pages/project/evaluators/ProjectEvaluatorTracingOffValue";
import type { EvaluationTimeShare } from "@phoenix/pages/project/metrics/resourceShare";
import { getEvaluationTimeShares } from "@phoenix/pages/project/metrics/resourceShare";
import { formatPercentShort } from "@phoenix/utils/numberFormatUtils";

const TOTAL_DESCRIPTION_BY_SCOPE = {
  project: "this project's evaluation time",
  server: "all evaluation time on the server",
} as const;

type TimeShareTextProps = Pick<TextProps, "size" | "fontFamily">;

/**
 * An evaluator's share of evaluation time over the time range, with the time
 * itself on hover. Shown as `--` when the evaluator recorded no time in the
 * range, and as "tracing off" while its tracing is off, since time is
 * measured from evaluator traces.
 */
export function ProjectEvaluatorTimeShareValue({
  timeShare,
  isTracingEnabled,
  excludesUntracedEvaluators,
  scope,
  size,
  fontFamily = "mono",
}: {
  timeShare: EvaluationTimeShare | undefined;
  isTracingEnabled: boolean;
  /** Whether the total leaves out an enabled evaluator with tracing off. */
  excludesUntracedEvaluators: boolean;
  /** What the share is of: the evaluator's project, or the whole server. */
  scope: keyof typeof TOTAL_DESCRIPTION_BY_SCOPE;
} & TimeShareTextProps) {
  if (!isTracingEnabled) {
    return (
      <ProjectEvaluatorTracingOffValue
        measure="Evaluation time"
        size={size}
        fontFamily={fontFamily}
      />
    );
  }
  if (timeShare == null) {
    return (
      <Text size={size} fontFamily={fontFamily} color="text-700">
        --
      </Text>
    );
  }
  const shareText = formatPercentShort(timeShare.share * 100);
  return (
    <TooltipTrigger delay={0}>
      <TriggerWrap>
        <Text size={size} fontFamily={fontFamily}>
          {shareText}
        </Text>
      </TriggerWrap>
      <RichTooltip placement="bottom">
        <Flex direction="column" gap="size-50">
          <Text size="S">
            {`${shareText} of ${TOTAL_DESCRIPTION_BY_SCOPE[scope]} in the time range`}
          </Text>
          <Text size="S">{`${formatLag(timeShare.seconds)} evaluating`}</Text>
          {excludesUntracedEvaluators ? (
            <Text size="S" color="text-700">
              Excludes evaluators with tracing off, whose evaluation time is not
              measured.
            </Text>
          ) : null}
        </Flex>
      </RichTooltip>
    </TooltipTrigger>
  );
}

// Inline, so it follows the alignment of the cell or field it sits in.
const skeletonCSS = css`
  display: inline-flex;
  vertical-align: middle;
`;

/** A time share that is still loading. */
export function ProjectEvaluatorTimeShareSkeleton() {
  return (
    <span css={skeletonCSS} aria-busy="true" aria-label="Loading time share">
      <Skeleton width={40} height={16} />
    </span>
  );
}

/**
 * An evaluator's share of its project's evaluation time over the time range.
 * The project's total loads on its own, so the rows and stats around it show
 * first. Every evaluator of a project reads the same request.
 */
export function ProjectEvaluatorProjectTimeShare({
  projectEvaluatorId,
  projectId,
  timeRange,
  fetchKey,
  isTracingEnabled,
  size,
  fontFamily,
}: {
  projectEvaluatorId: string;
  projectId: string;
  /** Closed, since the project's activity needs a start. */
  timeRange: TimeRange;
  /** Refreshes the share in place when it changes. */
  fetchKey?: string;
  isTracingEnabled: boolean;
} & TimeShareTextProps) {
  if (!isTracingEnabled) {
    return (
      <ProjectEvaluatorTimeShareValue
        timeShare={undefined}
        isTracingEnabled={false}
        excludesUntracedEvaluators={false}
        scope="project"
        size={size}
        fontFamily={fontFamily}
      />
    );
  }
  const timeRangeISOStrings = {
    start: timeRange.start.toISOString(),
    end: timeRange.end.toISOString(),
  };
  return (
    // A failed share shows as unknown rather than taking down the table or
    // stats around it.
    <ErrorBoundary
      resetKey={`${fetchKey} ${timeRangeISOStrings.start} ${timeRangeISOStrings.end}`}
      fallback={() => (
        <ProjectEvaluatorTimeShareValue
          timeShare={undefined}
          isTracingEnabled
          excludesUntracedEvaluators={false}
          scope="project"
          size={size}
          fontFamily={fontFamily}
        />
      )}
    >
      <Suspense fallback={<ProjectEvaluatorTimeShareSkeleton />}>
        <ProjectTimeShare
          projectEvaluatorId={projectEvaluatorId}
          projectId={projectId}
          timeRange={timeRangeISOStrings}
          fetchKey={fetchKey}
          size={size}
          fontFamily={fontFamily}
        />
      </Suspense>
    </ErrorBoundary>
  );
}

function ProjectTimeShare({
  projectEvaluatorId,
  projectId,
  timeRange,
  fetchKey,
  size,
  fontFamily,
}: {
  projectEvaluatorId: string;
  projectId: string;
  timeRange: { start: string; end: string };
  fetchKey?: string;
} & TimeShareTextProps) {
  const data = useLazyLoadQuery<ProjectEvaluatorTimeShareQuery>(
    graphql`
      query ProjectEvaluatorTimeShareQuery(
        $projectId: ID!
        $timeRange: TimeRange!
      ) {
        project: node(id: $projectId) {
          ... on Project {
            evaluationActivity(timeRange: $timeRange) {
              excludesUntracedEvaluators
              groups {
                projectEvaluator {
                  id
                }
                evaluationSeconds
              }
            }
          }
        }
      }
    `,
    { projectId, timeRange },
    // Store data shows at once while a new fetch key refreshes it.
    { fetchKey, fetchPolicy: "store-and-network" }
  );
  const activity = data.project?.evaluationActivity;
  return (
    <ProjectEvaluatorTimeShareValue
      timeShare={
        activity == null
          ? undefined
          : getEvaluationTimeShares(activity.groups).get(projectEvaluatorId)
      }
      isTracingEnabled
      excludesUntracedEvaluators={activity?.excludesUntracedEvaluators ?? false}
      scope="project"
      size={size}
      fontFamily={fontFamily}
    />
  );
}
