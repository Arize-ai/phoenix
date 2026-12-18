import {
  createClient,
  HttpError,
  type PhoenixClient,
} from "@arizeai/phoenix-client";

import { createOAuthFetch, hasOAuthCredentials } from "./authFetch";
import type { PhoenixConfig } from "./config";

export interface CreatePhoenixClientOptions {
  /**
   * Resolved Phoenix CLI configuration.
   */
  config: PhoenixConfig;
  /**
   * Transport override, for tests. Defaults to the global fetch.
   */
  fetch?: typeof fetch;
}

/**
 * Create a Phoenix client from configuration
 */
export function createPhoenixClient({
  config,
  fetch,
}: CreatePhoenixClientOptions): PhoenixClient {
  const baseUrl = config.endpoint;

  if (!baseUrl) {
    throw new Error("Phoenix endpoint not configured");
  }

  const headers: Record<string, string> = {
    ...(config.headers || {}),
  };

  if (config.apiKey) {
    headers["Authorization"] = `Bearer ${config.apiKey}`;
  } else if (config.oauthTokens) {
    headers["Authorization"] = `Bearer ${config.oauthTokens.accessToken}`;
  }

  return createClient({
    options: {
      baseUrl,
      headers,
      fetch: hasOAuthCredentials(config) ? createOAuthFetch({ config }) : fetch,
    },
  });
}

export interface ResolveProjectIdOptions {
  /**
   * Phoenix API client.
   */
  client: PhoenixClient;
  /**
   * Project identifier to resolve.
   *
   * Phoenix project IDs are hex-encoded strings. If `projectIdentifier` looks like a hex string,
   * it's treated as an ID; otherwise it's treated as a name and resolved via the API.
   */
  projectIdentifier: string;
}

function looksLikePhoenixProjectId(projectIdentifier: string): boolean {
  // Project IDs are hex-encoded strings (e.g., "a1b2c3d4e5f6...")
  const trimmed = projectIdentifier.trim();
  if (!trimmed) return false;

  // Check if the string is a valid hex string (only 0-9, a-f, A-F)
  return /^[0-9a-fA-F]+$/.test(trimmed);
}

/**
 * Resolve project identifier to project ID
 * If the identifier looks like a Phoenix project ID (hex string), returns it as-is; otherwise fetches by name.
 */
export async function resolveProjectId({
  client,
  projectIdentifier,
}: ResolveProjectIdOptions): Promise<string> {
  if (looksLikePhoenixProjectId(projectIdentifier)) {
    return projectIdentifier;
  }

  // Otherwise, fetch the project by name to get its ID
  try {
    const response = await client.GET("/v1/projects/{project_identifier}", {
      params: {
        path: {
          project_identifier: projectIdentifier,
        },
      },
    });

    if (response.error || !response.data) {
      throw new Error(
        `Failed to resolve project "${projectIdentifier}": ${response.error}`
      );
    }

    return response.data.data.id;
  } catch (error) {
    throw new Error(
      `Failed to resolve project "${projectIdentifier}": ${error instanceof Error ? error.message : String(error)}`
    );
  }
}

export interface ResolveDatasetIdOptions {
  /**
   * Phoenix API client.
   */
  client: PhoenixClient;
  /**
   * Dataset identifier to resolve.
   *
   * Phoenix dataset IDs are Relay GlobalIDs: base64-encoded `"<Type>:<id>"` strings
   * (e.g. `"RGF0YXNldDox"` for `Dataset:1`). If `datasetIdentifier` looks like a GlobalID
   * (or a legacy hex string), it's treated as an ID; otherwise it's resolved as a name.
   */
  datasetIdentifier: string;
}

function looksLikePhoenixDatasetId(datasetIdentifier: string): boolean {
  const trimmed = datasetIdentifier.trim();
  if (!trimmed) return false;

  // Legacy hex-encoded IDs (e.g., "a1b2c3d4e5f6..."), kept for backwards compatibility.
  if (/^[0-9a-fA-F]+$/.test(trimmed)) return true;

  // The server issues dataset IDs as Relay GlobalIDs: base64("Dataset:<int>"),
  // e.g. "RGF0YXNldDox" -> "Dataset:1".
  return isBase64DatasetGlobalId(trimmed);
}

function isBase64DatasetGlobalId(value: string): boolean {
  if (value.length % 4 !== 0 || !/^[A-Za-z0-9+/]+={0,2}$/.test(value)) {
    return false;
  }
  const decoded = Buffer.from(value, "base64").toString("utf8");
  // A dataset GlobalID decodes to "Dataset:<int>": the server's Dataset node has
  // an integer row id, so no other type name or id shape can be a dataset ID.
  // Narrower than a generic "<Type>:<id>" so that another type's GlobalID (e.g.
  // "Experiment:1") and names that happen to base64-decode fall through to name
  // resolution instead of being sent to /v1/datasets/{id}.
  return /^Dataset:\d+$/.test(decoded);
}

/**
 * Resolve dataset identifier to dataset ID
 * If the identifier looks like a Phoenix dataset ID (a base64 GlobalID or a legacy hex
 * string), returns it as-is; otherwise fetches the dataset by name.
 */
export async function resolveDatasetId({
  client,
  datasetIdentifier,
}: ResolveDatasetIdOptions): Promise<string> {
  if (looksLikePhoenixDatasetId(datasetIdentifier)) {
    // looksLikePhoenixDatasetId trims before matching, so return the trimmed
    // value — the ID is interpolated into a request path and must not carry
    // surrounding whitespace.
    return datasetIdentifier.trim();
  }

  // Otherwise, fetch the dataset by name to get its ID
  try {
    const response = await client.GET("/v1/datasets", {
      params: {
        query: {
          name: datasetIdentifier,
          limit: 1,
        },
      },
    });

    if (response.error || !response.data) {
      throw new Error(
        `Failed to resolve dataset "${datasetIdentifier}": ${response.error}`
      );
    }

    const datasets = response.data.data;
    if (datasets.length === 0) {
      throw new Error(`Dataset not found: "${datasetIdentifier}"`);
    }

    return datasets[0].id;
  } catch (error) {
    // Network and HTTP failures keep their type, so the exit code and the server's reason survive.
    if (error instanceof TypeError || error instanceof HttpError) {
      throw error;
    }
    throw new Error(
      `Failed to resolve dataset "${datasetIdentifier}": ${error instanceof Error ? error.message : String(error)}`
    );
  }
}
