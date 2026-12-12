import { graphql, useMutation, useRelayEnvironment } from "react-relay";

import { refetchEvaluatorCounts } from "@phoenix/pages/evaluators/refetchEvaluatorCounts";
import type { useDeleteProjectEvaluatorsMutation } from "@phoenix/pages/project/evaluators/__generated__/useDeleteProjectEvaluatorsMutation.graphql";
import { getErrorMessagesFromRelayMutationError } from "@phoenix/utils/errorUtils";

/**
 * Deletes project evaluators and removes them from the given connections.
 * Other lists showing them must be refetched.
 *
 * @returns `deleteProjectEvaluators`, which resolves once the evaluators are
 * deleted and rejects with the server's error messages, and `isDeleting`.
 */
export function useDeleteProjectEvaluators() {
  const environment = useRelayEnvironment();
  const [commitDelete, isDeleting] =
    useMutation<useDeleteProjectEvaluatorsMutation>(graphql`
      mutation useDeleteProjectEvaluatorsMutation(
        $input: DeleteProjectEvaluatorsInput!
        $connectionIds: [ID!]!
      ) {
        deleteProjectEvaluators(input: $input) {
          projectEvaluatorIds @deleteEdge(connections: $connectionIds)
        }
      }
    `);
  const deleteProjectEvaluators = ({
    projectEvaluatorIds,
    deleteAssociatedPromptOrDecision,
    connectionIds = [],
    refetchCounts = true,
  }: {
    projectEvaluatorIds: ReadonlyArray<string>;
    deleteAssociatedPromptOrDecision: boolean;
    connectionIds?: ReadonlyArray<string>;
    /**
     * Refetches the evaluator counts once deleted. Pass false when the
     * caller refetches them after several deletes.
     */
    refetchCounts?: boolean;
  }) =>
    new Promise<void>((resolve, reject) => {
      commitDelete({
        variables: {
          input: {
            projectEvaluatorIds,
            deleteAssociatedPromptOrDecision,
          },
          connectionIds,
        },
        onCompleted: (_response, errors) => {
          if (errors?.length) {
            reject(new Error(errors.map(({ message }) => message).join("\n")));
            return;
          }
          if (refetchCounts) {
            refetchEvaluatorCounts({ environment });
          }
          resolve();
        },
        onError: (mutationError) =>
          reject(
            new Error(
              getErrorMessagesFromRelayMutationError(mutationError)?.join(
                "\n"
              ) ?? mutationError.message
            )
          ),
      });
    });
  return { deleteProjectEvaluators, isDeleting };
}
