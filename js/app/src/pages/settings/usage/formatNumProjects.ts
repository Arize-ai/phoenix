import { formatInt } from "@phoenix/utils/numberFormatUtils";

/**
 * Formats a count of projects, e.g. "1 project" or "1,000+ projects".
 * @param params.numProjects - the number of projects counted
 * @param params.hasMoreProjects - whether there are more than were counted
 */
export function formatNumProjects({
  numProjects,
  hasMoreProjects,
}: {
  numProjects: number;
  hasMoreProjects: boolean;
}): string {
  if (hasMoreProjects) {
    return `${formatInt(numProjects)}+ projects`;
  }
  return `${formatInt(numProjects)} ${numProjects === 1 ? "project" : "projects"}`;
}
