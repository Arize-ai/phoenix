import CronExpressionParser from "cron-parser";
import cronstrue from "cronstrue";

import { assertUnreachable } from "@phoenix/typeUtils";
/**
 * Creates a summary text for a retention policy's deletion rule.
 * @param numberOfDays - The number of days after which traces will be deleted.
 * @param numberOfTraces - The maximum number of traces that will be deleted.
 * @returns A string describing the deletion rule.
 */
export const createPolicyDeletionSummaryText = ({
  numberOfDays,
  numberOfTraces,
}: {
  numberOfDays?: number;
  numberOfTraces?: number;
}) => {
  if (numberOfDays === 0 && !numberOfTraces) {
    return "This policy will not delete any traces.";
  }
  const daysPolicyString =
    numberOfDays != null && !isNaN(numberOfDays)
      ? `older than ${numberOfDays} days`
      : "";
  const tracesPolicyString =
    numberOfTraces != null && !isNaN(numberOfTraces)
      ? `when there are more than ${numberOfTraces} traces`
      : "";

  const policyString =
    daysPolicyString && tracesPolicyString
      ? `${daysPolicyString} or ${tracesPolicyString}`
      : daysPolicyString || tracesPolicyString;

  if (policyString === "") {
    return "Enter a number of days or a number of traces, or both, to configure this policy.";
  }
  return `This policy will delete traces ${policyString}`;
};
/**
 * A retention policy rule as selected by Relay queries: the concrete rule
 * variants plus the "%other" fallback Relay generates for unions.
 */
export type RetentionPolicyRule =
  | {
      readonly __typename: "TraceRetentionRuleMaxCount";
      readonly maxCount: number;
    }
  | {
      readonly __typename: "TraceRetentionRuleMaxDays";
      readonly maxDays: number;
    }
  | {
      readonly __typename: "TraceRetentionRuleMaxDaysOrCount";
      readonly maxCount: number;
      readonly maxDays: number;
    }
  | { readonly __typename: "%other" };

/**
 * Creates a summary text for a retention policy's rule.
 * @param rule - The retention rule with a GraphQL __typename discriminator.
 * @returns A string describing the rule.
 */
export const createPolicyRuleSummaryText = (
  rule: RetentionPolicyRule
): string => {
  switch (rule.__typename) {
    case "TraceRetentionRuleMaxCount":
      return `${rule.maxCount} traces`;
    case "TraceRetentionRuleMaxDays":
      return rule.maxDays === 0 ? "Infinite" : `${rule.maxDays} days`;
    case "TraceRetentionRuleMaxDaysOrCount":
      return `${rule.maxDays} days or ${rule.maxCount} traces`;
    case "%other":
      return "Unknown";
    default:
      return assertUnreachable(rule);
  }
};
/**
 * Creates a summary text for a retention policy's enforcement schedule.
 * @param schedule - The cron expression for the enforcement schedule.
 * @returns A string describing the enforcement schedule.
 */
export const createPolicyScheduleSummaryText = ({
  schedule,
}: {
  schedule: string;
}): string => {
  let scheduleString = "unknown";
  try {
    CronExpressionParser.parse(schedule);
  } catch {
    return "invalid schedule";
  }
  try {
    scheduleString = cronstrue.toString(schedule);
  } catch {
    return "invalid schedule";
  }
  return `${scheduleString} (UTC)`;
};

const DAY_MS = 24 * 60 * 60 * 1000;

/**
 * Whether a rule keeps every trace, so it never deletes one.
 */
export function isRetentionRuleInfinite(rule: RetentionPolicyRule): boolean {
  return rule.__typename === "TraceRetentionRuleMaxDays" && rule.maxDays === 0;
}

/**
 * Whether applying a rule to a project can delete traces the project holds
 * now. A rule that limits the trace count can delete from any project with
 * traces, because the count is not known here.
 * @param params.rule - the rule to apply
 * @param params.oldestTraceStartTime - when the project's oldest trace
 * started, or null without traces
 * @param params.now - the time to measure trace age from
 */
export function canRetentionRuleDeleteTraces({
  rule,
  oldestTraceStartTime,
  now = new Date(),
}: {
  rule: RetentionPolicyRule;
  oldestTraceStartTime: Date | null;
  now?: Date;
}): boolean {
  if (oldestTraceStartTime == null || isRetentionRuleInfinite(rule)) {
    return false;
  }
  switch (rule.__typename) {
    case "TraceRetentionRuleMaxDays":
      return (
        oldestTraceStartTime.getTime() < now.getTime() - rule.maxDays * DAY_MS
      );
    case "TraceRetentionRuleMaxCount":
    case "TraceRetentionRuleMaxDaysOrCount":
    case "%other":
      return true;
    default:
      return assertUnreachable(rule);
  }
}
