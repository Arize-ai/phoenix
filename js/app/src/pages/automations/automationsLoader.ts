import { graphql, loadQuery } from "react-relay";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { automationsLoaderQuery } from "./__generated__/automationsLoaderQuery.graphql";

export const automationsLoaderGql = graphql`
  query automationsLoaderQuery {
    ...AutomationsTable_automations
  }
`;

export function automationsLoader() {
  return loadQuery<automationsLoaderQuery>(
    RelayEnvironment,
    automationsLoaderGql,
    {},
    { fetchPolicy: "network-only" }
  );
}

export type AutomationsLoaderType = ReturnType<typeof automationsLoader>;
