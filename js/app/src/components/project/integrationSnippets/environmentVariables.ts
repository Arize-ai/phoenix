import { BASE_URL } from "@phoenix/config";
import type { EnvVar } from "@phoenix/pages/project/integrationDefinitions";

import { HOSTED_PHOENIX_URL } from "../hosting";

const API_KEY_PLACEHOLDER = "<your-api-key>";

/**
 * The Phoenix endpoint traces are sent to, and the API key to send them with.
 * The key is null when the deployment needs none, and a placeholder until one
 * is generated.
 */
export function getPhoenixConnection({
  isAuthEnabled,
  isHosted,
  apiKey,
}: {
  isAuthEnabled: boolean;
  isHosted: boolean;
  apiKey?: string;
}): { endpoint: string; apiKey: string | null } {
  const isApiKeyRequired = isHosted || isAuthEnabled;
  return {
    endpoint: isHosted ? HOSTED_PHOENIX_URL : BASE_URL,
    apiKey: isApiKeyRequired ? apiKey || API_KEY_PLACEHOLDER : null,
  };
}

export function getEnvironmentVariables({
  isAuthEnabled,
  isHosted,
  apiKey,
  extraEnvVars,
}: {
  isAuthEnabled: boolean;
  isHosted: boolean;
  apiKey?: string;
  extraEnvVars?: readonly EnvVar[];
}): string {
  const connection = getPhoenixConnection({ isAuthEnabled, isHosted, apiKey });
  let vars: string;
  if (isHosted) {
    vars = `PHOENIX_CLIENT_HEADERS='api_key=${connection.apiKey}'\nPHOENIX_COLLECTOR_ENDPOINT='${connection.endpoint}'`;
  } else if (isAuthEnabled) {
    vars = `PHOENIX_API_KEY='${connection.apiKey}'\nPHOENIX_COLLECTOR_ENDPOINT='${connection.endpoint}'`;
  } else {
    vars = `PHOENIX_COLLECTOR_ENDPOINT='${connection.endpoint}'`;
  }
  if (extraEnvVars?.length) {
    vars += "\n" + extraEnvVars.map((v) => `${v.name}='${v.value}'`).join("\n");
  }
  return vars;
}
