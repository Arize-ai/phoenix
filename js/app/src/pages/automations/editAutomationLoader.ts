import { graphql, loadQuery } from "react-relay";
import type { LoaderFunctionArgs } from "react-router";
import invariant from "tiny-invariant";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { editAutomationLoaderQuery } from "./__generated__/editAutomationLoaderQuery.graphql";

export const editAutomationLoaderGql = graphql`
  query editAutomationLoaderQuery($id: ID!) {
    automation: node(id: $id) {
      __typename
      ... on Automation {
        id
        name
        cronExpression
        timeZone
        reuseSession
        webhookUrl
        timeoutSeconds
        project {
          id
        }
        agent {
          instructions
          effortLevel
          readOnly
          model {
            __typename
            ... on AgentBuiltinProviderModelSelection {
              provider
              modelName
            }
            ... on AgentCustomProviderModelSelection {
              providerId
              modelName
            }
          }
        }
      }
    }
    ...AutomationProjectOptions_projects
  }
`;

export function editAutomationLoader({ params }: LoaderFunctionArgs) {
  invariant(params.automationId, "automationId is required");
  return loadQuery<editAutomationLoaderQuery>(
    RelayEnvironment,
    editAutomationLoaderGql,
    { id: params.automationId },
    { fetchPolicy: "network-only" }
  );
}

export type EditAutomationLoaderType = ReturnType<typeof editAutomationLoader>;
