import { createContext, useContext, useMemo } from "react";
import { graphql, useLazyLoadQuery } from "react-relay";
import type { FetchPolicy } from "relay-runtime";

import { useCredentialsContext } from "@phoenix/contexts/CredentialsContext";

import type {
  GenerativeModelSDK,
  GenerativeProviderKey,
  useModelMenuDataQuery,
} from "./__generated__/useModelMenuDataQuery.graphql";
import {
  getChatModelProviders,
  getProviderKeyForGenerativeModelSDK,
  isProviderProvisioned,
  isProviderReady,
  type LocalProviderCredentials,
  providerNeedsCredentials,
} from "./modelProviderUtils";

export type { GenerativeModelSDK, GenerativeProviderKey };

export type CustomProviderInfo = {
  id: string;
  name: string;
  sdk: GenerativeModelSDK;
  modelNames: readonly string[];
};

type CustomProviderEdge =
  useModelMenuDataQuery["response"]["generativeModelCustomProviders"]["edges"][number];

type ModelProviderRow =
  useModelMenuDataQuery["response"]["modelProviders"][number];

export function getCustomProviders({
  edges,
  modelType,
}: {
  edges: readonly CustomProviderEdge[];
  modelType: ModelType;
}): CustomProviderInfo[] {
  return edges
    .filter((edge) => edge.node.modelTypes.includes(modelType))
    .map(({ node }) =>
      modelType === "DECISION"
        ? {
            id: node.id,
            name: node.name,
            sdk: node.sdk,
            modelNames: node.decisionModelNames ?? [],
          }
        : {
            id: node.id,
            name: node.name,
            sdk: node.sdk,
            modelNames: node.modelNames,
          }
    );
}

export type AvailableBuiltinModel = {
  provider: ModelProvider;
  modelName: string;
};

export type AvailableCustomModel = {
  customProviderId: string;
  customProviderName: string;
  provider: ModelProvider;
  modelName: string;
};

export type ModelCatalog = {
  installedBuiltInProviders: ReadonlySet<ModelProvider>;
  customProviders: readonly CustomProviderInfo[];
};

export type ModelProviderInfo = {
  readonly key: GenerativeProviderKey;
  readonly name: string;
  readonly dependenciesInstalled: boolean;
  readonly credentialsSet: boolean;
  /**
   * The model types the provider offers, as the server derives them from its
   * registered clients: chat (LLM), decision, or both.
   */
  readonly modelTypes: readonly ModelType[];
  /**
   * True when the provider requires credentials and none are explicitly set
   * on the server or in the browser. Drives the "Needs credentials" hint.
   */
  readonly needsCredentials?: boolean;
};

/**
 * Flagship providers surfaced in the picker when no provider has been
 * provisioned, in display order.
 */
const FALLBACK_PROVIDER_KEYS: readonly GenerativeProviderKey[] = [
  "OPENAI",
  "ANTHROPIC",
  "AZURE_OPENAI",
  "AWS",
  "GOOGLE",
];

type CatalogModel = {
  readonly name: string;
  readonly providerKey: string;
};

// Stable empty catalog so an omitted decision list does not invalidate the
// memoized grouping on every render.
const NO_CATALOG_MODELS: readonly {
  readonly name: string;
  readonly providerKey: GenerativeProviderKey;
}[] = [];

export function getModelsByProvider(
  playgroundModels: readonly CatalogModel[]
): Map<string, string[]> {
  const grouped = new Map<string, string[]>();
  for (const model of playgroundModels) {
    const existing = grouped.get(model.providerKey) ?? [];
    existing.push(model.name);
    grouped.set(model.providerKey, existing);
  }
  return grouped;
}

/**
 * Where a surface's model executions resolve credentials from. Playground
 * passes browser-local credentials with its requests, so local keys make a
 * provider genuinely usable there ("any"). Surfaces that send through the
 * server's `/v1/chat/completions` proxy authenticate exclusively with
 * server-side credentials ("server") — browser-local keys must not make a
 * provider look ready or count as provisioned, or the menu offers models the
 * execution path cannot authenticate.
 */
export type ModelCredentialSource = "any" | "server";

/** Surfaces that preload and retain the catalog can let nested pickers reuse it. */
/**
 * The built-in providers to list for decision models: those that offer them,
 * including decision-only providers (TypeSafe) that the chat lists leave out.
 * A provider is enabled only when its decision client's dependencies are
 * installed, which can differ from its chat client's.
 * @param params.modelProviders - built-in providers, as the query returns them
 * @param params.localCredentials - credentials saved in the browser
 */
export function getDecisionModelProviders({
  modelProviders,
  localCredentials,
}: {
  modelProviders: readonly ModelProviderRow[];
  localCredentials: LocalProviderCredentials;
}): ModelProviderInfo[] {
  return modelProviders
    .filter((provider) => provider.modelTypes.includes("DECISION"))
    .map((provider) => ({
      ...provider,
      dependenciesInstalled: provider.decisionDependenciesInstalled ?? false,
      needsCredentials: providerNeedsCredentials({
        provider,
        localCredentials,
      }),
    }));
}

export const ModelMenuFetchPolicyContext =
  createContext<FetchPolicy>("store-and-network");

// Stable empty store so the "server" credential source doesn't invalidate
// the memoized readiness computations on every render.
const NO_LOCAL_CREDENTIALS: LocalProviderCredentials = {};

/**
 * Loads the model catalog (built-in providers, custom providers, playground
 * models) shared by the model pickers and the agent session model readers.
 *
 * @param params - hook options
 * @param params.fetchPolicy - Relay fetch policy for the catalog query.
 *   Defaults to the surface policy ("store-and-network" unless overridden by
 *   ModelMenuFetchPolicyContext) so pickers stay fresh; consumers that
 *   mount alongside a picker on the same surface can pass "store-or-network"
 *   to reuse its response instead of issuing a duplicate network fetch.
 * @param params.credentialSource - which credential store the surface's
 *   execution path can actually use; see {@link ModelCredentialSource}.
 * @param params.modelType - which catalog `modelsByProvider` and
 *   `visibleProviders` describe. Defaults to chat (LLM) models.
 * @param params.includeDecisionModels - also fetch the decision catalog.
 *   Only surfaces with a decision execution path need it; the flag is a
 *   query variable, so toggling `modelType` never refetches.
 */
export function useModelMenuData({
  fetchPolicy,
  credentialSource = "any",
  modelType = "CHAT",
  includeDecisionModels = false,
}: {
  fetchPolicy?: FetchPolicy;
  credentialSource?: ModelCredentialSource;
  modelType?: ModelType;
  includeDecisionModels?: boolean;
} = {}) {
  const defaultFetchPolicy = useContext(ModelMenuFetchPolicyContext);

  const data = useLazyLoadQuery<useModelMenuDataQuery>(
    graphql`
      query useModelMenuDataQuery($includeDecisionModels: Boolean!) {
        generativeModelCustomProviders(first: 1000) {
          edges {
            node {
              id
              name
              sdk
              modelTypes
              modelNames
              decisionModelNames: modelNames(modelType: DECISION)
                @include(if: $includeDecisionModels)
            }
          }
        }
        modelProviders {
          key
          name
          dependenciesInstalled
          decisionDependenciesInstalled: dependenciesInstalled(
            modelType: DECISION
          ) @include(if: $includeDecisionModels)
          credentialsSet
          modelTypes
        }
        playgroundModels {
          name
          providerKey
          modelType
        }
        decisionModels: playgroundModels(
          input: { providerKey: null, modelType: DECISION }
        ) @include(if: $includeDecisionModels) {
          name
          providerKey
          modelType
        }
      }
    `,
    { includeDecisionModels },
    { fetchPolicy: fetchPolicy ?? defaultFetchPolicy }
  );

  const decisionModels = data.decisionModels ?? NO_CATALOG_MODELS;
  const catalogModels =
    modelType === "DECISION" ? decisionModels : data.playgroundModels;
  const modelsByProvider = useMemo(
    () => getModelsByProvider(catalogModels),
    [catalogModels]
  );

  const chatCustomProviders = useMemo(
    () =>
      getCustomProviders({
        edges: data.generativeModelCustomProviders.edges,
        modelType: "CHAT",
      }),
    [data.generativeModelCustomProviders]
  );
  const decisionCustomProviders = useMemo(
    () =>
      getCustomProviders({
        edges: data.generativeModelCustomProviders.edges,
        modelType: "DECISION",
      }),
    [data.generativeModelCustomProviders]
  );

  const customProviders =
    modelType === "DECISION" ? decisionCustomProviders : chatCustomProviders;

  const installedBuiltInProviders = useMemo(
    () =>
      new Set(
        data.modelProviders
          .filter((provider) => provider.dependenciesInstalled)
          .map((provider) => provider.key as ModelProvider)
      ),
    [data.modelProviders]
  );

  const availableBuiltinModels = useMemo<AvailableBuiltinModel[]>(
    () =>
      data.playgroundModels
        .filter((model) =>
          installedBuiltInProviders.has(model.providerKey as ModelProvider)
        )
        .map((model) => ({
          provider: model.providerKey as ModelProvider,
          modelName: model.name,
        })),
    [data.playgroundModels, installedBuiltInProviders]
  );

  const availableCustomModels = useMemo<AvailableCustomModel[]>(
    () =>
      chatCustomProviders.flatMap((provider) => {
        const providerKey = getProviderKeyForGenerativeModelSDK(provider.sdk);
        return provider.modelNames.map((modelName) => ({
          customProviderId: provider.id,
          customProviderName: provider.name,
          provider: providerKey,
          modelName,
        }));
      }),
    [chatCustomProviders]
  );

  const modelCatalog = useMemo<ModelCatalog>(
    () => ({
      installedBuiltInProviders,
      customProviders: chatCustomProviders,
    }),
    [chatCustomProviders, installedBuiltInProviders]
  );

  const storedLocalCredentials: LocalProviderCredentials =
    useCredentialsContext((state) => state);
  // Server-proxied surfaces cannot authenticate with browser-local keys, so
  // readiness/provisioned/needs-credentials all compute as if none exist.
  const localCredentials: LocalProviderCredentials =
    credentialSource === "server"
      ? NO_LOCAL_CREDENTIALS
      : storedLocalCredentials;

  // The pickers choose chat models, so built-in providers that serve decision
  // models only (TypeSafe) are left out, as decision-only custom providers are.
  // Credentials set for one must not change which chat providers are shown.
  const chatModelProviders = useMemo(
    () => getChatModelProviders(data.modelProviders),
    [data.modelProviders]
  );

  // Every chat provider annotated with whether it still needs credentials, so
  // menu items can hint at unconfigured providers.
  const providersWithStatus = useMemo<ModelProviderInfo[]>(
    () =>
      chatModelProviders.map((provider) => ({
        ...provider,
        needsCredentials: providerNeedsCredentials({
          provider,
          localCredentials,
        }),
      })),
    [chatModelProviders, localCredentials]
  );

  // Providers that are usable right now: dependencies installed and
  // credentials satisfied on the server or in the browser.
  const readyProviders = useMemo<ModelProviderInfo[]>(
    () =>
      providersWithStatus.filter((provider) =>
        isProviderReady({ provider, localCredentials })
      ),
    [providersWithStatus, localCredentials]
  );

  // Whether the user has explicitly set up any LLM provider — credentials for
  // a built-in provider with chat models, or a custom provider. Zero-credential
  // providers (e.g. Ollama) are always ready but do not count as provisioned.
  const hasProvisionedProvider = useMemo(
    () =>
      chatCustomProviders.length > 0 ||
      chatModelProviders.some((provider) =>
        isProviderProvisioned({ provider, localCredentials })
      ),
    [chatCustomProviders, chatModelProviders, localCredentials]
  );

  // Providers to list in the picker for the selected model type. For chat,
  // once the user has provisioned a provider only ready chat providers are
  // shown; before that, fall back to the flagship providers so the picker is
  // not empty. Fallback providers with missing server dependencies render
  // disabled.
  const visibleProviders = useMemo<ModelProviderInfo[]>(() => {
    if (modelType === "DECISION") {
      return getDecisionModelProviders({
        modelProviders: data.modelProviders,
        localCredentials,
      });
    }
    if (hasProvisionedProvider) {
      return readyProviders.filter((provider) =>
        provider.modelTypes.includes("CHAT")
      );
    }
    const providersByKey = new Map(
      providersWithStatus.map((provider) => [provider.key, provider])
    );
    return FALLBACK_PROVIDER_KEYS.flatMap(
      (key) => providersByKey.get(key) ?? []
    );
  }, [
    hasProvisionedProvider,
    readyProviders,
    providersWithStatus,
    modelType,
    data.modelProviders,
    localCredentials,
  ]);

  return {
    availableBuiltinModels,
    /** The built-in models of the selected model type, in server order */
    catalogModels,
    chatModelProviders,
    availableCustomModels,
    customProviders,
    data,
    modelCatalog,
    modelsByProvider,
    visibleProviders,
  };
}
