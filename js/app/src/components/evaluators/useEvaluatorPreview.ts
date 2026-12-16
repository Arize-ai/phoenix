import { graphql, useRelayEnvironment } from "react-relay";
import type { Disposable } from "relay-runtime";
import { requestSubscription } from "relay-runtime";

import type {
  EvaluatorPreviewInput,
  useEvaluatorPreviewSubscription,
} from "@phoenix/components/evaluators/__generated__/useEvaluatorPreviewSubscription.graphql";
import { getErrorMessagesFromRelaySubscriptionError } from "@phoenix/utils/errorUtils";

export type { EvaluatorPreviewInput };

/**
 * The most subjects the server takes in one preview request
 * (MAX_EVALUATOR_PREVIEW_SUBJECTS); larger sets go in several requests.
 */
export const EVALUATOR_PREVIEW_MAX_SUBJECTS = 100;

/** What the evaluator returned for one subject of a preview. */
export type EvaluatorPreviewSubjectResult =
  useEvaluatorPreviewSubscription["response"]["evaluatorPreview"];

const subscription = graphql`
  subscription useEvaluatorPreviewSubscription($input: EvaluatorPreviewInput!) {
    evaluatorPreview(input: $input) {
      key
      error
      results {
        evaluatorName
        annotation {
          ...decisionAnnotation_annotation @relay(mask: false)
          id
          name
          label
          score
          explanation
        }
        error
      }
    }
  }
`;

export type EvaluatorPreviewHandlers = {
  /** One subject finished; subjects report in the order they finish. */
  onSubjectResult: (result: EvaluatorPreviewSubjectResult) => void;
  /**
   * The preview could not run at all: the definition is invalid, or the
   * connection failed. It is the same for every subject, so it arrives once.
   */
  onError: (message: string) => void;
  /** Every subject has reported. */
  onCompleted?: () => void;
};

/**
 * Runs one evaluator definition against many subjects over the
 * `evaluatorPreview` subscription. Disposing the returned handle closes the
 * stream, and the server stops the subjects still running.
 */
export function useEvaluatorPreviewStream() {
  const environment = useRelayEnvironment();
  return ({
    input,
    onSubjectResult,
    onError,
    onCompleted,
  }: {
    input: EvaluatorPreviewInput;
  } & EvaluatorPreviewHandlers): Disposable =>
    requestSubscription<useEvaluatorPreviewSubscription>(environment, {
      subscription,
      variables: { input },
      onNext: (response) => {
        if (response) {
          onSubjectResult(response.evaluatorPreview);
        }
      },
      onCompleted,
      onError: (error) => {
        const messages = getErrorMessagesFromRelaySubscriptionError(error);
        onError(
          messages != null && messages.length > 0
            ? messages.join("\n")
            : error.message || "An unknown error occurred"
        );
      },
    });
}
