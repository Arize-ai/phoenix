import { Icon, Icons, Text } from "@phoenix/components";

import { formatNumProjects } from "./formatNumProjects";
import { UsageStat } from "./UsageStat";

/**
 * The rule of the default retention policy and the number of projects it
 * applies to. It warns when the rule keeps every trace and the database is
 * close to its capacity.
 */
export function DefaultRetentionStat({
  ruleText,
  numProjects,
  hasMoreProjects,
  isWarning,
}: {
  /** A summary of the default policy's rule, e.g. "30 days" or "Infinite". */
  ruleText: string;
  /** The number of projects counted on the default policy. */
  numProjects: number;
  /** Whether more projects are on the default policy than were counted. */
  hasMoreProjects: boolean;
  isWarning: boolean;
}) {
  return (
    <UsageStat
      label="Default retention"
      labelIcon={
        isWarning ? (
          <Icon svg={<Icons.AlertTriangle />} color="warning" />
        ) : undefined
      }
      value={ruleText}
    >
      <Text size="XS" color="text-700">
        {`Applies to ${formatNumProjects({ numProjects, hasMoreProjects })} without their own policy.`}
      </Text>
    </UsageStat>
  );
}
