import { graphql, loadQuery } from "react-relay";
import type { LoaderFunctionArgs } from "react-router";
import invariant from "tiny-invariant";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { automationLoaderQuery } from "./__generated__/automationLoaderQuery.graphql";

export const automationLoaderGql = graphql`
  query automationLoaderQuery($id: ID!) {
    automation: node(id: $id) {
      __typename
      ... on Automation {
        id
        ...AutomationPage_automation
      }
    }
  }
`;

export function automationLoader({ params }: LoaderFunctionArgs) {
  invariant(params.automationId, "automationId is required");
  return loadQuery<automationLoaderQuery>(
    RelayEnvironment,
    automationLoaderGql,
    { id: params.automationId },
    { fetchPolicy: "network-only" }
  );
}

export type AutomationLoaderType = ReturnType<typeof automationLoader>;
