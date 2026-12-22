import { DEFAULT_RETENTION_POLICY_NAME } from "@phoenix/constants";
import type { RetentionPolicyRule } from "@phoenix/utils/retentionPolicyUtils";
import { isRetentionRuleInfinite } from "@phoenix/utils/retentionPolicyUtils";

export type ProjectUsage = {
  id: string;
  name: string;
  gradientStartColor: string;
  gradientEndColor: string;
  numSpans: number;
  retentionPolicyId: string;
  retentionPolicyName: string;
  /** A summary of the policy's rule, e.g. "30 days" or "Infinite". */
  retentionRuleText: string;
  /** Whether the project is on the default policy and keeps traces forever. */
  isRetainedForever: boolean;
  /** When the project's oldest trace started, or null without traces. */
  oldestTraceStartTime: Date | null;
};

export type RankedProjectUsage = ProjectUsage & {
  /** The project's share of all listed projects' spans, from 0 to 1. */
  share: number;
};

/**
 * Order projects by spans, most first, then by name, and compute each
 * project's share of the spans.
 */
export function rankProjectsBySpans(
  projects: readonly ProjectUsage[]
): RankedProjectUsage[] {
  const numSpans = projects.reduce(
    (total, project) => total + project.numSpans,
    0
  );
  return [...projects]
    .sort(
      (left, right) =>
        right.numSpans - left.numSpans || left.name.localeCompare(right.name)
    )
    .map((project) => ({
      ...project,
      share: numSpans > 0 ? project.numSpans / numSpans : 0,
    }));
}

/**
 * Whether a project is on the default policy and that policy keeps every
 * trace.
 */
export function isProjectRetainedForever({
  policyName,
  rule,
}: {
  policyName: string;
  rule: RetentionPolicyRule;
}): boolean {
  return (
    policyName === DEFAULT_RETENTION_POLICY_NAME &&
    isRetentionRuleInfinite(rule)
  );
}
