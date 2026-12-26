import { formatDistanceToNow } from "date-fns";

import type { EvaluationTarget } from "@phoenix/pages/project/evaluators/__generated__/createProjectLlmEvaluatorMutation.graphql";
import { formatQueueCount } from "@phoenix/pages/project/evaluators/evaluationQueueCounts";
import type { ProjectEvaluatorStatusFields } from "@phoenix/pages/project/evaluators/projectEvaluatorStatus";
import type { ProjectEvaluatorRecordKind } from "@phoenix/types";

/** "SPAN" -> "Span", for display in the evaluators table and details page. */
export function formatEvaluationTarget(target: EvaluationTarget): string {
  return `${target.charAt(0)}${target.slice(1).toLowerCase()}`;
}

/** "span" -> "Span", for a column or token that names the record kind. */
export function formatEvaluationRecordKind(
  recordKind: ProjectEvaluatorRecordKind
): string {
  return `${recordKind.charAt(0).toUpperCase()}${recordKind.slice(1)}`;
}

/** "SPAN" -> "spans", for prose that names what an evaluator runs on. */
export function formatEvaluationTargetPlural(target: EvaluationTarget): string {
  return `${target.toLowerCase()}s`;
}

/** A result label for display, with a stand-in for an empty one. */
export function formatResultLabel(label: string): string {
  return label === "" ? "(empty label)" : label;
}

/** "300" -> "5 minutes"; whole minutes read better than raw seconds. */
export function formatEvaluationDelay(seconds: number): string {
  if (seconds < 60 || seconds % 60 !== 0) {
    return `${seconds.toLocaleString()} second${seconds === 1 ? "" : "s"}`;
  }
  const minutes = seconds / 60;
  return `${minutes.toLocaleString()} minute${minutes === 1 ? "" : "s"}`;
}

// Hoisted: Intl.NumberFormat construction does locale resolution, and the
// evaluators table calls this per row per render.
const samplingRateFormatter = new Intl.NumberFormat(undefined, {
  style: "percent",
  maximumFractionDigits: 2,
});

/** Formats a sampling fraction (0-1) as a percentage for display. */
export function formatSamplingRate(samplingRate: number): string {
  return samplingRateFormatter.format(samplingRate);
}

/** "5 minutes ago", or "Never" without a time. */
export function formatRelativeOrNever(at: string | null): string {
  return at == null
    ? "Never"
    : formatDistanceToNow(new Date(at), { addSuffix: true });
}

const countFormatter = new Intl.NumberFormat();

/** A lag in its two largest units: "42s", "3m 50s", "2h 35m", "1d 4h". */
export function formatLag(seconds: number): string {
  const total = Math.max(0, Math.round(seconds));
  const days = Math.floor(total / 86_400);
  const hours = Math.floor((total % 86_400) / 3_600);
  const minutes = Math.floor((total % 3_600) / 60);
  const secs = total % 60;
  if (days > 0) {
    return hours > 0 ? `${days}d ${hours}h` : `${days}d`;
  }
  if (hours > 0) {
    return minutes > 0 ? `${hours}h ${minutes}m` : `${hours}h`;
  }
  if (minutes > 0) {
    return secs > 0 ? `${minutes}m ${secs}s` : `${minutes}m`;
  }
  return `${secs}s`;
}

/**
 * "118 evaluated · 2 failed · 3 cleared · 4 in queue", dropping the parts that
 * are zero. Outcomes count every retained evaluation; in queue is now.
 */
export function formatRetainedOutcomeCounts(
  runSummary: Pick<
    ProjectEvaluatorStatusFields,
    "evaluatedCount" | "failedCount" | "clearedCount" | "queuedCount"
  >
): string {
  const { evaluatedCount, failedCount, clearedCount, queuedCount } = runSummary;
  return [
    evaluatedCount > 0 && `${countFormatter.format(evaluatedCount)} evaluated`,
    failedCount > 0 && `${countFormatter.format(failedCount)} failed`,
    clearedCount > 0 && `${countFormatter.format(clearedCount)} cleared`,
    queuedCount > 0 && `${formatQueueCount(queuedCount)} in queue`,
  ]
    .filter((part): part is string => part !== false)
    .join(" · ");
}

const recentCountFormatter = new Intl.NumberFormat(undefined, {
  maximumFractionDigits: 1,
});

/**
 * An evaluator's evaluations over the last `days` days, averaged per day. An
 * evaluator created within those days shows its whole counts since then, so a
 * new one doesn't read as a week of history. Counts are null while loading.
 */
export function formatRecentEvaluationCounts({
  createdAt,
  rangeStart,
  days,
  evaluatedCount,
  failedCount,
}: {
  createdAt: string;
  rangeStart: string;
  days: number;
  evaluatedCount: number | null;
  failedCount: number | null;
}): { label: string; counts: { evaluated: string; failed: string } | null } {
  const isCreatedInRange =
    new Date(createdAt).getTime() > new Date(rangeStart).getTime();
  const divisor = isCreatedInRange ? 1 : days;
  return {
    label: isCreatedInRange ? "since created" : `per day (${days}d)`,
    counts:
      evaluatedCount == null || failedCount == null
        ? null
        : {
            evaluated: recentCountFormatter.format(evaluatedCount / divisor),
            failed: recentCountFormatter.format(failedCount / divisor),
          },
  };
}

/** How many project names a usage line spells out before "+N". */
const MAX_NAMED_USAGE_PROJECTS = 2;

/**
 * e.g. "Used in this project, support-bot +1 · 2 datasets". Tells apart
 * evaluators with similar names and shows what editing a shared one reaches.
 */
export function formatEvaluatorUsage({
  projects,
  currentProjectId,
  numDatasets,
}: {
  projects: ReadonlyArray<{ id: string; name: string }>;
  currentProjectId: string;
  numDatasets: number;
}): string {
  const isInCurrentProject = projects.some(
    (project) => project.id === currentProjectId
  );
  const projectNames = [
    ...(isInCurrentProject ? ["this project"] : []),
    ...projects
      .filter((project) => project.id !== currentProjectId)
      .map((project) => project.name),
  ];
  const namedProjects = projectNames.slice(0, MAX_NAMED_USAGE_PROJECTS);
  const numUnnamedProjects = projectNames.length - namedProjects.length;
  const parts: string[] = [];
  if (namedProjects.length > 0) {
    const unnamedSuffix =
      numUnnamedProjects > 0 ? ` +${numUnnamedProjects}` : "";
    parts.push(`${namedProjects.join(", ")}${unnamedSuffix}`);
  }
  if (numDatasets > 0) {
    parts.push(`${numDatasets} dataset${numDatasets === 1 ? "" : "s"}`);
  }
  return parts.length > 0 ? `Used in ${parts.join(" · ")}` : "Not used yet";
}
