import { graphql } from "react-relay";

import { CircleStack } from "@phoenix/components";
import { GenerativeProviderIcon } from "@phoenix/components/generative";
import { useAgentContext } from "@phoenix/contexts/AgentContext";
import { getProviderName } from "@phoenix/utils/generativeUtils";

import { resolveProviderIconKey } from "../customProviderIcon";
import type { AssistantOverviewCardQuery } from "./__generated__/AssistantOverviewCardQuery.graphql";
import { getAssistantModelProblem } from "./assistantSummaries";
import type { RenderOverviewSummary } from "./OverviewCard";
import { OFF_SUMMARY } from "./OverviewCard";
import { SettingsTabOverviewCard } from "./SettingsTabOverviewCard";
import { type OverviewQueryRef, useOverviewQuery } from "./useOverviewQuery";

export const assistantOverviewCardGql = graphql`
  query AssistantOverviewCardQuery {
    modelProviders {
      key
      dependenciesInstalled
      credentialsSet
    }
    generativeModelCustomProviders(first: 1000) {
      edges {
        node {
          id
          name
          provider
          sdk
        }
      }
    }
  }
`;

type AssistantOverviewCardProps = {
  queryRef: OverviewQueryRef<AssistantOverviewCardQuery>;
};

function AssistantSummary({
  queryRef,
  children,
}: AssistantOverviewCardProps & {
  children: RenderOverviewSummary;
}) {
  // The query is read even when the assistant is off, because reading it is
  // what releases the reference the route loader made.
  const data = useOverviewQuery<AssistantOverviewCardQuery>({
    query: assistantOverviewCardGql,
    queryRef,
  });
  const isAssistantEnabled = useAgentContext(
    (state) => state.agentsConfig.assistantEnabled
  );
  const { provider, modelName, customProvider } = useAgentContext(
    (state) => state.defaultModelConfig
  );
  if (!isAssistantEnabled) {
    return children(OFF_SUMMARY);
  }
  if (modelName == null) {
    return children({ value: "No model", isWord: true, isDimmed: true });
  }

  const savedCustomProviders = data.generativeModelCustomProviders.edges.map(
    ({ node }) => node
  );
  const savedCustomProvider = savedCustomProviders.find(
    ({ id }) => id === customProvider?.id
  );
  const problem = getAssistantModelProblem({
    builtInProvider: data.modelProviders.find(({ key }) => key === provider),
    customProviderId: customProvider?.id ?? null,
    savedCustomProviderIds: savedCustomProviders.map(({ id }) => id),
  });
  const iconKey = savedCustomProvider
    ? resolveProviderIconKey({
        providerString: savedCustomProvider.provider,
        sdk: savedCustomProvider.sdk,
      })
    : provider;

  return children({
    value: modelName,
    isWord: true,
    isDimmed: problem !== null,
    qualifier: problem ?? undefined,
    visual: (
      <CircleStack
        items={[
          {
            id: iconKey,
            label:
              savedCustomProvider?.name ??
              customProvider?.name ??
              getProviderName(iconKey),
            visual: <GenerativeProviderIcon provider={iconKey} />,
          },
        ]}
      />
    ),
  });
}

/**
 * The assistant's default model, or that the assistant is off.
 */
export function AssistantOverviewCard({
  queryRef,
}: AssistantOverviewCardProps) {
  return (
    <SettingsTabOverviewCard
      tabId="agents"
      linkLabel="Manage"
      renderSummary={(render) => (
        <AssistantSummary queryRef={queryRef}>{render}</AssistantSummary>
      )}
    />
  );
}
