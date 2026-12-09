import type { BadgeVariant } from "@phoenix/components/core/badge";
import type {
  EvaluationTarget,
  EvaluatorKind,
  ProjectEvaluatorRunStatus,
} from "@phoenix/pages/project/evaluators/__generated__/ProjectEvaluatorsTable_row.graphql";
import { formatQueueCount } from "@phoenix/pages/project/evaluators/evaluationQueueCounts";
import {
  formatEvaluationDelay,
  formatEvaluationTargetPlural,
  formatSamplingRate,
} from "@phoenix/pages/project/evaluators/projectEvaluatorFormat";
import { assertUnreachable } from "@phoenix/typeUtils";
import { formatElapsedShort } from "@phoenix/utils/timeFormatUtils";

/** The run summary fields a status cell reads. */
export type ProjectEvaluatorStatusFields = {
  status: ProjectEvaluatorRunStatus;
  allArrivalsDeclined: boolean;
  lastRunAt: string | null;
  queuedCount: number;
  evaluatedCount: number;
  failedCount: number;
  clearedCount: number;
  oldestWaitingOrRetryingAt?: string | null;
};

/** The evaluator fields that say whether a CODE evaluator's sandbox can run it. */
export type ProjectEvaluatorSandboxSource = {
  kind: EvaluatorKind;
  /** Absent for evaluators that are not CODE; null when the config was removed. */
  sandboxConfig?: {
    enabled: boolean;
    provider: { enabled: boolean };
  } | null;
};

/** The fields of a project evaluator its status reads. */
export type ProjectEvaluatorStatusSource = {
  evaluationTarget: EvaluationTarget;
  filterCondition: string;
  samplingRate: number;
  evaluationDelaySeconds: number;
  evaluator: ProjectEvaluatorSandboxSource;
  runSummary: Pick<
    ProjectEvaluatorStatusFields,
    | "status"
    | "allArrivalsDeclined"
    | "queuedCount"
    | "oldestWaitingOrRetryingAt"
  >;
};

export type ProjectEvaluatorStatus = {
  label: string;
  color: string;
  variant: BadgeVariant;
  /** Why the evaluator is in this state, for states whose label doesn't say. */
  explanation: string | null;
  /**
   * Drawn with no fill or color. Only the states that need someone to act
   * keep their color, as the trace tree marks only errors.
   */
  isQuiet: boolean;
};

/** `Badge` takes the variant; `Token` takes the color. One choice, two spellings. */
const STATUS_COLOR_BY_VARIANT: Record<BadgeVariant, string> = {
  warning: "var(--global-color-warning)",
  danger: "var(--global-color-danger)",
  success: "var(--global-color-success)",
  info: "var(--global-color-info)",
  default: "var(--global-color-gray-300)",
};

/**
 * The server reports an unavailable sandbox as ERROR; this tells it apart from a
 * failed evaluation.
 */
export function isProjectEvaluatorSandboxUnavailable(
  evaluator: ProjectEvaluatorSandboxSource
): boolean {
  if (evaluator.kind !== "CODE") {
    return false;
  }
  const { sandboxConfig } = evaluator;
  return (
    sandboxConfig == null ||
    !sandboxConfig.enabled ||
    !sandboxConfig.provider.enabled
  );
}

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
      return {
        label: "Disabled",
        variant: "default",
        explanation: null,
        isQuiet: false,
      };
    case "ERROR":
      return isProjectEvaluatorSandboxUnavailable(projectEvaluator.evaluator)
        ? {
            label: "Blocked",
            variant: "danger",
            explanation: "Its sandbox is turned off or was removed",
            isQuiet: false,
          }
        : {
            label: "Error",
            variant: "danger",
            explanation: "Last evaluation failed",
            isQuiet: false,
          };
    case "DEGRADED":
      return {
        label: "Degraded",
        variant: "warning",
        explanation: "Its next evaluation has waited more than 10 minutes",
        isQuiet: false,
      };
    case "HEALTHY":
      return {
        label: "Healthy",
        variant: "success",
        explanation: null,
        isQuiet: true,
      };
    case "STARTING": {
      const { oldestWaitingOrRetryingAt } = runSummary;
      return {
        label: `Queued (${formatQueueCount(runSummary.queuedCount)})`,
        variant: "info",
        explanation:
          oldestWaitingOrRetryingAt == null
            ? "None finished yet"
            : `None finished yet. Oldest waited ${formatElapsedShort({ since: oldestWaitingOrRetryingAt, now })}`,
        isQuiet: true,
      };
    }
    case "NEVER_RUN":
      if (runSummary.allArrivalsDeclined) {
        return {
          label: `No matching ${targets}`,
          variant: "default",
          explanation: explainNoMatches({ projectEvaluator, targets }),
          isQuiet: false,
        };
      }
      return {
        label: `Waiting for ${targets}`,
        variant: "default",
        explanation:
          evaluationTarget === "SPAN"
            ? `No new ${targets} yet`
            : `No new ${targets} yet. Each is evaluated ${formatEvaluationDelay(projectEvaluator.evaluationDelaySeconds)} after its last span`,
        isQuiet: true,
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
