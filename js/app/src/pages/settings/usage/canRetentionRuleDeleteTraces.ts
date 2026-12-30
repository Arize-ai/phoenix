import { ONE_DAY_MS } from "@phoenix/constants/timeConstants";
import { assertUnreachable } from "@phoenix/typeUtils";
import {
  isRetentionRuleInfinite,
  type RetentionPolicyRule,
} from "@phoenix/utils/retentionPolicyUtils";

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
        oldestTraceStartTime.getTime() <
        now.getTime() - rule.maxDays * ONE_DAY_MS
      );
    case "TraceRetentionRuleMaxCount":
    case "TraceRetentionRuleMaxDaysOrCount":
    case "%other":
      return true;
    default:
      return assertUnreachable(rule);
  }
}
