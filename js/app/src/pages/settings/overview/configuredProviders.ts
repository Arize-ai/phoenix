import type {
  LocalProviderCredentials,
  ProviderCredentialStatus,
} from "@phoenix/components/generative/modelProviderUtils";
import { isProviderProvisioned } from "@phoenix/components/generative/modelProviderUtils";
import type { GenerativeModelSDK } from "@phoenix/constants/generativeConstants";
import { isModelProvider } from "@phoenix/utils/generativeUtils";

import { resolveProviderIconKey } from "../customProviderIcon";

type ConfiguredProvider = {
  id: string;
  name: string;
  iconKey: ModelProvider;
};

/**
 * Lists the providers somebody has configured: the installed built-in ones
 * with credentials on the server or in this browser, then the custom ones. A
 * provider that needs no credentials, such as Ollama, is ready on every
 * install and so is not listed.
 * @param params.builtInProviders - every built-in provider
 * @param params.customProviders - every custom provider
 * @param params.localCredentials - the credentials stored in this browser
 */
export function listConfiguredProviders({
  builtInProviders,
  customProviders,
  localCredentials,
}: {
  builtInProviders: readonly (ProviderCredentialStatus & {
    readonly name: string;
  })[];
  customProviders: readonly {
    readonly id: string;
    readonly name: string;
    readonly provider: string;
    readonly sdk: GenerativeModelSDK;
  }[];
  localCredentials: LocalProviderCredentials;
}): {
  configuredProviders: ConfiguredProvider[];
  /** Whether no configured provider works outside this browser. */
  isBrowserOnly: boolean;
} {
  const provisionedProviders = builtInProviders.filter(
    (provider) =>
      provider.dependenciesInstalled &&
      isProviderProvisioned({ provider, localCredentials })
  );
  const configuredProviders = [
    ...provisionedProviders.flatMap(({ key, name }) =>
      isModelProvider(key) ? [{ id: key, name, iconKey: key }] : []
    ),
    ...customProviders.map(({ id, name, provider, sdk }) => ({
      id,
      name,
      iconKey: resolveProviderIconKey({ providerString: provider, sdk }),
    })),
  ];
  return {
    configuredProviders,
    isBrowserOnly:
      configuredProviders.length > 0 &&
      customProviders.length === 0 &&
      provisionedProviders.every((provider) => !provider.credentialsSet),
  };
}
