import { Command } from "commander";

import { createOAuthFetch, hasOAuthCredentials } from "../authFetch";
import type { PhoenixConfig } from "../config";
import {
  getConfigErrorMessage,
  resolveConfig,
  validateConfig,
} from "../config";
import { renderCurlCommand } from "../curl";
import { ExitCode, getExitCodeForError } from "../exitCodes";
import { writeError, writeOutput } from "../io";
import type { ConnectionOptions } from "./options";

/**
 * Returns true if the query string is a GraphQL mutation or subscription.
 * Strips # comments first to avoid false positives.
 */
export function isNonQuery({ query }: { query: string }): boolean {
  const stripped = query.replace(/#[^\n]*/g, "");
  return /^\s*(mutation|subscription)[\s({]/m.test(stripped);
}

/**
 * Options for `px api graphql`.
 */
interface ApiGraphqlOptions extends ConnectionOptions {
  /**
   * `--curl`: Print the equivalent curl command instead of executing the
   * request.
   *
   * @example true // px api graphql '{ projects(first: 50) { edges { node { name } } } }' --curl
   */
  curl?: boolean;
  /**
   * `--show-token`: Reveal the raw `Authorization` token in the printed curl
   * command instead of masking it. Only valid together with `--curl`; the
   * handler rejects it otherwise. Handle with care — the printed command
   * contains a usable, plaintext API key, so it's easy to accidentally leak
   * via shell history, a pasted bug report, or a chat log.
   *
   * @example true // px api graphql '...' --curl --show-token
   */
  showToken?: boolean;
}

export interface ApiGraphqlRequest {
  url: string;
  method: "POST";
  headers: Record<string, string>;
  body: string;
}

/**
 * Builds the exact outbound GraphQL request used by both live execution and
 * `--curl` preview mode so the two paths cannot drift apart.
 */
export function buildGraphqlRequest({
  query,
  config,
}: {
  query: string;
  config: PhoenixConfig;
}): ApiGraphqlRequest {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(config.headers ?? {}),
  };
  if (config.apiKey) {
    headers["Authorization"] = `Bearer ${config.apiKey}`;
  } else if (config.oauthTokens) {
    headers["Authorization"] = `Bearer ${config.oauthTokens.accessToken}`;
  }

  return {
    url: `${config.endpoint?.replace(/\/$/, "")}/graphql`,
    method: "POST",
    headers,
    body: JSON.stringify({ query }),
  };
}

async function apiGraphqlHandler(
  query: string,
  options: ApiGraphqlOptions
): Promise<void> {
  try {
    if (options.showToken && !options.curl) {
      writeError({
        message: "Error: --show-token can only be used with --curl.",
      });
      process.exit(ExitCode.INVALID_ARGUMENT);
    }

    // 1. Reject mutations and subscriptions
    if (isNonQuery({ query })) {
      writeError({
        message:
          "Error: Only queries are permitted. Mutations and subscriptions are not allowed.",
      });
      process.exit(ExitCode.INVALID_ARGUMENT);
    }

    // 2. Resolve config (endpoint only — no project required)
    const config = resolveConfig({
      cliOptions: { endpoint: options.endpoint, apiKey: options.apiKey },
    });

    const validation = validateConfig({ config, projectRequired: false });
    if (!validation.valid) {
      writeError({
        message: getConfigErrorMessage({ errors: validation.errors }),
      });
      process.exit(ExitCode.INVALID_ARGUMENT);
    }

    const request = buildGraphqlRequest({
      query,
      config,
    });

    if (options.curl) {
      writeOutput({
        message: renderCurlCommand({
          method: request.method,
          url: request.url,
          headers: request.headers,
          body: request.body,
          maskTokens: !options.showToken,
        }),
      });
      return;
    }

    // 4. POST using Node 22 built-in fetch
    const apiFetch = hasOAuthCredentials(config)
      ? createOAuthFetch({ config })
      : fetch;
    const response = await apiFetch(request.url, {
      method: request.method,
      headers: request.headers,
      body: request.body,
    });

    if (!response.ok) {
      writeError({
        message: `Error: HTTP ${response.status} ${response.statusText} from ${request.url}`,
      });
      if (response.status === 401 && config.credentialSource === "oauth") {
        writeError({ message: "Session expired. Run: px auth login" });
        process.exit(ExitCode.AUTH_REQUIRED);
      }
      if (response.status === 401 || response.status === 403) {
        process.exit(ExitCode.AUTH_REQUIRED);
      }
      process.exit(ExitCode.FAILURE);
    }

    // 5. Parse and output response
    const json = (await response.json()) as {
      data?: unknown;
      errors?: Array<{ message: string }>;
    };

    if (json.errors && json.errors.length > 0) {
      const msgs = json.errors.map((e) => `  • ${e.message}`).join("\n");
      writeError({ message: `GraphQL Errors:\n${msgs}` });
    }

    // Always write full response to stdout (2-space indent, pipeable)
    writeOutput({ message: JSON.stringify(json, null, 2) });

    if (json.errors && json.errors.length > 0 && json.data == null) {
      process.exit(ExitCode.FAILURE);
    }
  } catch (error) {
    writeError({
      message: `Error: ${error instanceof Error ? error.message : String(error)}`,
    });
    process.exit(getExitCodeForError(error));
  }
}

function createApiGraphqlCommand(): Command {
  return new Command("graphql")
    .description(
      "Execute a GraphQL query against the Phoenix API.\n" +
        "\n" +
        "  Only queries are permitted — mutations are rejected.\n" +
        "\n" +
        "  List fields such as projects require first (at most 1000).\n" +
        "  Pass pageInfo.endCursor as after to get the next page.\n" +
        "\n" +
        "  Examples:\n" +
        "\n" +
        "    # List project names\n" +
        "    px api graphql '{ projects(first: 50) { edges { node { name } } } }'\n" +
        "\n" +
        "    # Filter inline\n" +
        "    px api graphql '{ datasets(first: 5) { edges { node { name } } } }'\n" +
        "\n" +
        "    # Pipe to jq to extract fields\n" +
        "    px api graphql '{ projects(first: 50) { edges { node { name } } } }' | \\\n" +
        "      jq '.data.projects.edges[].node.name'\n" +
        "\n" +
        "    # Print the equivalent curl command without executing it\n" +
        "    px api graphql '{ projects(first: 50) { edges { node { name } } } }' --curl\n" +
        "\n" +
        "    # Reveal the raw token in curl output\n" +
        "    px api graphql '{ projects(first: 50) { edges { node { name } } } }' --curl --show-token\n" +
        "\n" +
        "  Curl mode prints the request without executing it.\n" +
        "  Auth tokens are masked by default. Use --show-token with --curl to reveal them."
    )
    .argument("<query>", "GraphQL query string")
    .option(
      "--endpoint <url>",
      "Phoenix API endpoint (or set PHOENIX_ENDPOINT)"
    )
    .option("--api-key <key>", "Phoenix API key (or set PHOENIX_API_KEY)")
    .option(
      "--curl",
      "Print the equivalent curl command instead of executing the request"
    )
    .option(
      "--show-token",
      "Show the raw Authorization token in curl output (requires --curl)"
    )
    .action(apiGraphqlHandler);
}

export function createApiCommand(): Command {
  const command = new Command("api");
  command.description("Make authenticated requests to the Phoenix API");
  command.addCommand(createApiGraphqlCommand());
  return command;
}
