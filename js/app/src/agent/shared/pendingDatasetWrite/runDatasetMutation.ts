import { commitMutation, type GraphQLTaggedNode } from "react-relay";
import type { MutationParameters, VariablesOf } from "relay-runtime";

import RelayEnvironment from "@phoenix/RelayEnvironment";

import type { DatasetWriteApplyResult } from "./types";

function formatRelayMutationError(error: Error): string {
  const bracketIndex = error.message.indexOf("[");
  if (bracketIndex !== -1) {
    try {
      const parsed: unknown = JSON.parse(error.message.slice(bracketIndex));
      if (Array.isArray(parsed)) {
        const messages = parsed
          .map((item) =>
            typeof item === "object" &&
            item !== null &&
            "message" in item &&
            typeof (item as { message: unknown }).message === "string"
              ? (item as { message: string }).message
              : null
          )
          .filter((msg): msg is string => msg !== null && msg.length > 0);
        if (messages.length > 0) {
          return messages.join("; ");
        }
      }
    } catch {
      // Fall back to raw error message when the suffix is not valid JSON.
    }
  }
  return error.message;
}

/**
 * Run a Relay mutation and resolve to a {@link DatasetWriteApplyResult}: the
 * shared error-extraction + ok/error wrapping that every dataset-write commit
 * function needs. Pass `onSuccess` to build the success message from the typed
 * response; it may be async (for example to refetch a root list before the
 * result is reported). Generic over the relay-generated mutation type, so
 * variables and response stay fully type-checked at the call site.
 */
export function runDatasetMutation<T extends MutationParameters>({
  mutation,
  variables,
  onSuccess,
}: {
  mutation: GraphQLTaggedNode;
  variables: VariablesOf<T>;
  onSuccess: (response: T["response"]) => string | Promise<string>;
}): Promise<DatasetWriteApplyResult> {
  return new Promise((resolve) => {
    commitMutation<T>(RelayEnvironment, {
      mutation,
      variables,
      onCompleted: (response, errors) => {
        const message = errors?.find((error) => error.message)?.message;
        if (message) {
          resolve({ ok: false, error: message });
          return;
        }
        void Promise.resolve(onSuccess(response)).then(
          (output) => resolve({ ok: true, output }),
          (error: unknown) =>
            resolve({
              ok: false,
              error: error instanceof Error ? error.message : String(error),
            })
        );
      },
      onError: (error) =>
        resolve({
          ok: false,
          error: formatRelayMutationError(error),
        }),
    });
  });
}
