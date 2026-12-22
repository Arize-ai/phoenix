import { Icon, Icons, Link, Text } from "@phoenix/components";
import { formatInt } from "@phoenix/utils/numberFormatUtils";

import { UsageStat } from "./UsageStat";

/**
 * The number of projects that keep their traces forever. It warns when the
 * database is also close to its capacity.
 */
export function KeptForeverStat({
  numProjectsRetainedForever,
  numProjects,
  isCountingSomeProjects,
  isDatabaseUsageHigh,
  policiesHref,
}: {
  numProjectsRetainedForever: number;
  /** The number of projects counted. */
  numProjects: number;
  /** Whether more projects exist than were counted. */
  isCountingSomeProjects: boolean;
  isDatabaseUsageHigh: boolean;
  /** Where to assign retention policies. Without it, no link is shown. */
  policiesHref?: string;
}) {
  const hasProjectsRetainedForever = numProjectsRetainedForever > 0;
  const isWarning = hasProjectsRetainedForever && isDatabaseUsageHigh;
  const numProjectsText = formatInt(numProjects);
  return (
    <UsageStat
      label="Kept forever"
      labelIcon={
        isWarning ? (
          <Icon svg={<Icons.AlertTriangle />} color="warning" />
        ) : undefined
      }
      value={formatInt(numProjectsRetainedForever)}
      valueDetail={
        isCountingSomeProjects
          ? `of the first ${numProjectsText} projects`
          : `of ${numProjectsText} projects`
      }
    >
      <Text size="XS" color="text-700">
        {getKeptForeverDescription({ hasProjectsRetainedForever, isWarning })}
        {hasProjectsRetainedForever && policiesHref && (
          <>
            {" "}
            <Link to={policiesHref}>Assign policies</Link>
          </>
        )}
      </Text>
    </UsageStat>
  );
}

function getKeptForeverDescription({
  hasProjectsRetainedForever,
  isWarning,
}: {
  hasProjectsRetainedForever: boolean;
  isWarning: boolean;
}): string {
  if (!hasProjectsRetainedForever) {
    return "Every project has a retention limit.";
  }
  if (isWarning) {
    return "These projects keep growing.";
  }
  return "Their traces are never deleted.";
}
