import type { BadgeVariant } from "@phoenix/components/core/badge";
import type {
  EvaluationTarget,
  ProjectEvaluatorRunStatus,
} from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorsTable_row.graphql";
import { formatQueueCount } from "@phoenix/pages/project/evaluators/evaluationQueueCounts";
import {
  formatDurationShort,
  formatEvaluationDelay,
  formatEvaluationTargetPlural,
  formatSamplingRate,
} from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { assertUnreachable } from "@phoenix/typeUtils";

/** The run summary fields a status cell reads. */
export type ProjectEvaluatorStatusFields = {
  status: ProjectEvaluatorRunStatus;
  lastRunAt: string | null;
  queuedCount: number;
  evaluatedCount: number;
  failedCount: number;
  clearedCount: number;
  oldestWaitingOrRetryingAt?: string | null;
};

/** The fields of a project evaluator its status reads. */
export type ProjectEvaluatorStatusSource = {
  evaluationTarget: EvaluationTarget;
  filterCondition: string;
  samplingRate: number;
  evaluationDelaySeconds: number;
  runSummary: Pick<
    ProjectEvaluatorStatusFields,
    "status" | "queuedCount" | "oldestWaitingOrRetryingAt"
  >;
};

export type ProjectEvaluatorStatus = {
  label: string;
  color: string;
  variant: BadgeVariant;
  /** Why the evaluator is in this state, for states whose label doesn't say. */
  explanation: string | null;
};

/** `Badge` takes the variant; `Token` takes the color. One choice, two spellings. */
const STATUS_COLOR_BY_VARIANT: Record<BadgeVariant, string> = {
  warning: "var(--global-color-warning)",
  danger: "var(--global-color-danger)",
  success: "var(--global-color-success)",
  info: "var(--global-color-info)",
  default: "var(--global-color-gray-300)",
};

/** The one status a row reports, as the server derives it. */
export function getProjectEvaluatorStatus({
  projectEvaluator,
  now = Date.now(),
}: {
  projectEvaluator: ProjectEvaluatorStatusSource;
  now?: number;
}): ProjectEvaluatorStatus {
  const status = describeProjectEvaluatorStatus({ projectEvaluator, now });
  return { ...status, color: STATUS_COLOR_BY_VARIANT[status.variant] };
}

function describeProjectEvaluatorStatus({
  projectEvaluator,
  now,
}: {
  projectEvaluator: ProjectEvaluatorStatusSource;
  now: number;
}): Omit<ProjectEvaluatorStatus, "color"> {
  const { evaluationTarget, runSummary } = projectEvaluator;
  const targets = formatEvaluationTargetPlural(evaluationTarget);
  switch (runSummary.status) {
    case "DISABLED":
      return { label: "Disabled", variant: "default", explanation: null };
    case "BLOCKED":
      return {
        label: "Blocked",
        variant: "danger",
        explanation: "Its sandbox is turned off or was removed",
      };
    case "ERROR":
      return {
        label: "Error",
        variant: "danger",
        explanation: "Last evaluation failed",
      };
    case "DEGRADED":
      return {
        label: "Degraded",
        variant: "warning",
        explanation: "Its next evaluation has waited more than 10 minutes",
      };
    case "HEALTHY":
      return { label: "Healthy", variant: "success", explanation: null };
    case "STARTING": {
      const { oldestWaitingOrRetryingAt } = runSummary;
      return {
        label: `Queued (${formatQueueCount(runSummary.queuedCount)})`,
        variant: "info",
        explanation:
          oldestWaitingOrRetryingAt == null
            ? "None finished yet"
            : `None finished yet. Oldest waited ${formatDurationShort(now - new Date(oldestWaitingOrRetryingAt).getTime())}`,
      };
    }
    case "NO_MATCHES":
      return {
        label: `No matching ${targets}`,
        variant: "default",
        explanation: explainNoMatches({ projectEvaluator, targets }),
      };
    case "NEVER_RUN":
      return {
        label: `Waiting for ${targets}`,
        variant: "default",
        explanation:
          evaluationTarget === "SPAN"
            ? `No new ${targets} yet`
            : `No new ${targets} yet. Each is evaluated ${formatEvaluationDelay(projectEvaluator.evaluationDelaySeconds)} after its last span`,
      };
    default:
      return assertUnreachable(runSummary.status);
  }
}

function explainNoMatches({
  projectEvaluator,
  targets,
}: {
  projectEvaluator: ProjectEvaluatorStatusSource;
  targets: string;
}): string {
  const { filterCondition, samplingRate } = projectEvaluator;
  const isSampled = samplingRate < 1;
  if (filterCondition && isSampled) {
    return `New ${targets} arrived, but none matched the filter and were sampled (${formatSamplingRate(samplingRate)})`;
  }
  if (isSampled) {
    return `New ${targets} arrived, but none were sampled (${formatSamplingRate(samplingRate)})`;
  }
  return `New ${targets} arrived, but none match the filter`;
}
