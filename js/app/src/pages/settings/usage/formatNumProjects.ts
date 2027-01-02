import { formatInt } from "@phoenix/utils/numberFormatUtils";

/**
 * Formats a count of projects, e.g. "1 project" or "1,200 projects".
 */
export function formatNumProjects(numProjects: number): string {
  return `${formatInt(numProjects)} ${numProjects === 1 ? "project" : "projects"}`;
}
