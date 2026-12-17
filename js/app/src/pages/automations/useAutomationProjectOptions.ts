import { graphql, useFragment } from "react-relay";

import type { AutomationProjectOptions_projects$key } from "./__generated__/AutomationProjectOptions_projects.graphql";

/** The projects an automation can be scoped to, as form options. */
export function useAutomationProjectOptions(
  query: AutomationProjectOptions_projects$key
): ReadonlyArray<{ id: string; name: string }> {
  const data = useFragment(
    graphql`
      fragment AutomationProjectOptions_projects on Query {
        projects(first: 1000) {
          edges {
            node {
              id
              name
            }
          }
        }
      }
    `,
    query
  );
  return data.projects.edges.map((edge) => edge.node);
}
