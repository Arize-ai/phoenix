import { graphql } from "react-relay";

import { CircleStack } from "@phoenix/components";
import { GenerativeProviderIcon } from "@phoenix/components/generative";
import { useIsAdminOrAuthDisabled } from "@phoenix/contexts";
import { useCredentialsContext } from "@phoenix/contexts/CredentialsContext";
import { formatInt } from "@phoenix/utils/numberFormatUtils";

import type { AIProvidersOverviewCardQuery } from "./__generated__/AIProvidersOverviewCardQuery.graphql";
import { listConfiguredProviders } from "./configuredProviders";
import type { RenderOverviewSummary } from "./OverviewCard";
import { NONE_SUMMARY } from "./OverviewCard";
import { SettingsTabOverviewCard } from "./SettingsTabOverviewCard";
import { type OverviewQueryRef, useOverviewQuery } from "./useOverviewQuery";

export const aiProvidersOverviewCardGql = graphql`
  query AIProvidersOverviewCardQuery {
    modelProviders {
      key
      name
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

type AIProvidersOverviewCardProps = {
  queryRef: OverviewQueryRef<AIProvidersOverviewCardQuery>;
};

function AIProvidersSummary({
  queryRef,
  canManageProviders,
  children,
}: AIProvidersOverviewCardProps & {
  canManageProviders: boolean;
  children: RenderOverviewSummary;
}) {
  const data = useOverviewQuery<AIProvidersOverviewCardQuery>({
    query: aiProvidersOverviewCardGql,
    queryRef,
  });
  const localCredentials = useCredentialsContext((state) => state);
  const { configuredProviders, isBrowserOnly } = listConfiguredProviders({
    builtInProviders: data.modelProviders,
    customProviders: data.generativeModelCustomProviders.edges.map(
      ({ node }) => node
    ),
    localCredentials,
  });
  if (configuredProviders.length === 0) {
    return children({
      ...NONE_SUMMARY,
      nextStep: canManageProviders ? "Add" : undefined,
    });
  }
  return children({
    value: formatInt(configuredProviders.length),
    qualifier: isBrowserOnly ? "this browser only" : undefined,
    visual: (
      <CircleStack
        items={configuredProviders.map(({ id, name, iconKey }) => ({
          id,
          label: name,
          visual: <GenerativeProviderIcon provider={iconKey} />,
        }))}
      />
    ),
  });
}

/**
 * The AI providers that have credentials, on the server or in this browser.
 */
export function AIProvidersOverviewCard({
  queryRef,
}: AIProvidersOverviewCardProps) {
  // Everyone else can only save keys in their own browser.
  const canManageProviders = useIsAdminOrAuthDisabled();
  return (
    <SettingsTabOverviewCard
      tabId="providers"
      linkLabel={canManageProviders ? "Manage" : "View"}
      renderSummary={(render) => (
        <AIProvidersSummary
          queryRef={queryRef}
          canManageProviders={canManageProviders}
        >
          {render}
        </AIProvidersSummary>
      )}
    />
  );
}
