import type { StatusIndicatorProps } from "@phoenix/components";
import { StatusIndicator } from "@phoenix/components";
import { assertUnreachable } from "@phoenix/typeUtils";

export type AutomationRunStatus =
  | "RUNNING"
  | "SUCCEEDED"
  | "FAILED"
  | "TIMED_OUT";

function getStatusDisplay(status: AutomationRunStatus): {
  category: StatusIndicatorProps["category"];
  label: string;
} {
  switch (status) {
    case "RUNNING":
      return { category: "running", label: "Running" };
    case "SUCCEEDED":
      return { category: "succeeded", label: "Succeeded" };
    case "FAILED":
      return { category: "failed", label: "Failed" };
    case "TIMED_OUT":
      return { category: "stopped", label: "Timed out" };
    default:
      return assertUnreachable(status);
  }
}

export function AutomationRunStatusIndicator({
  status,
  detail,
}: {
  status: AutomationRunStatus;
  /** A further fact shown after the status word, such as when the run ran. */
  detail?: string;
}) {
  const { category, label } = getStatusDisplay(status);
  return <StatusIndicator category={category} label={label} detail={detail} />;
}
