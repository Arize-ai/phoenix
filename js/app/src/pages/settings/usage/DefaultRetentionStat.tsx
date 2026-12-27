import { Icon, Icons, Link, Text } from "@phoenix/components";
import { formatInt } from "@phoenix/utils/numberFormatUtils";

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
  policiesHref,
}: {
  /** A summary of the default policy's rule, e.g. "30 days" or "Infinite". */
  ruleText: string;
  /** The number of projects counted on the default policy. */
  numProjects: number;
  /** Whether more projects are on the default policy than were counted. */
  hasMoreProjects: boolean;
  isWarning: boolean;
  /** Where to manage retention policies. Without it, no link is shown. */
  policiesHref?: string;
}) {
  const numProjectsText = `${formatInt(numProjects)}${hasMoreProjects ? "+" : ""}`;
  const projectsNoun =
    numProjects === 1 && !hasMoreProjects ? "project" : "projects";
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
        {`Applies to ${numProjectsText} ${projectsNoun} without their own policy.`}
        {policiesHref && (
          <>
            {" "}
            <Link to={policiesHref}>Manage policies</Link>
          </>
        )}
      </Text>
    </UsageStat>
  );
}
