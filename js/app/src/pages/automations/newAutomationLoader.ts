import { graphql, loadQuery } from "react-relay";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { newAutomationLoaderQuery } from "./__generated__/newAutomationLoaderQuery.graphql";

export const newAutomationLoaderGql = graphql`
  query newAutomationLoaderQuery {
    ...AutomationProjectOptions_projects
  }
`;

export function newAutomationLoader() {
  return loadQuery<newAutomationLoaderQuery>(
    RelayEnvironment,
    newAutomationLoaderGql,
    {},
    { fetchPolicy: "store-and-network" }
  );
}

export type NewAutomationLoaderType = ReturnType<typeof newAutomationLoader>;
