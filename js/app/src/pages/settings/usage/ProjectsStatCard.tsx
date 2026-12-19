import { graphql, useFragment } from "react-relay";

import { Card, Text, View } from "@phoenix/components";
import { formatIntCompact } from "@phoenix/utils/numberFormatUtils";

import type { ProjectsStatCard_query$key } from "./__generated__/ProjectsStatCard_query.graphql";
import { UsageStat } from "./UsageStat";

/**
 * How many projects sent traces recently. When only some projects are
 * counted, the number is a lower bound.
 */
function getActiveProjectsText({
  numActiveProjects,
  isCountingSomeProjects,
}: {
  numActiveProjects: number;
  isCountingSomeProjects: boolean;
}): string {
  const numText = formatIntCompact(numActiveProjects);
  return isCountingSomeProjects
    ? `At least ${numText} sent traces in the last hour`
    : `${numText} sent traces in the last hour`;
}

/**
 * The number of projects, and how many of them received a trace since
 * `activeSince`.
 */
export function ProjectsStatCard({
  query,
  activeSince,
}: {
  query: ProjectsStatCard_query$key;
  activeSince: Date;
}) {
  const data = useFragment<ProjectsStatCard_query$key>(
    graphql`
      fragment ProjectsStatCard_query on Query {
        numProjects
        projects(
          first: 1000
          filter: { kinds: [STANDARD, PLAYGROUND, EXPERIMENT, EVALUATOR] }
        ) {
          pageInfo {
            hasNextPage
          }
          edges {
            node {
              endTime
            }
          }
        }
      }
    `,
    query
  );
  const activeSinceTime = activeSince.getTime();
  const numActiveProjects = data.projects.edges.filter(
    ({ node }) =>
      node.endTime != null &&
      new Date(node.endTime).getTime() >= activeSinceTime
  ).length;
  return (
    <Card title="Projects">
      <View padding="size-200">
        <UsageStat value={formatIntCompact(data.numProjects)}>
          <Text size="XS" color="text-700">
            {getActiveProjectsText({
              numActiveProjects,
              isCountingSomeProjects: data.projects.pageInfo.hasNextPage,
            })}
          </Text>
        </UsageStat>
      </View>
    </Card>
  );
}
