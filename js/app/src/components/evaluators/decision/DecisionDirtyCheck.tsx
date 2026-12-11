import { DECISION_EVALUATOR_DRAFT_INSTANCE_ID } from "@phoenix/components/evaluators/decision/DecisionEvaluatorDraftProvider";
import type { DecisionEvaluatorDraft } from "@phoenix/components/evaluators/decision/useDecisionEvaluatorDraft";
import {
  type EvaluatorFormDirtyCheck,
  useEvaluatorFormDirtyCheck,
} from "@phoenix/components/evaluators/useEvaluatorFormDirtyCheck";
import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";
import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { selectPlaygroundInstanceDecisionPrompt } from "@phoenix/store/playground/selectors";

/** Mount once the starting version has loaded, so loading it is not an edit. */
export function DecisionDirtyCheck({
  draft,
  scope,
  registerDirtyCheck,
}: {
  draft: DecisionEvaluatorDraft;
  /** A project evaluator's scope fields. */
  scope?: unknown;
  registerDirtyCheck: (check: EvaluatorFormDirtyCheck) => void;
}) {
  const store = useEvaluatorStoreInstance();
  const model = usePlaygroundContext((state) => state.instances[0].model);
  const decisionPrompt = usePlaygroundContext(
    selectPlaygroundInstanceDecisionPrompt(DECISION_EVALUATOR_DRAFT_INSTANCE_ID)
  );
  const templateFormat = usePlaygroundContext((state) => state.templateFormat);
  const trackStoreForDirtyCheck = useEvaluatorFormDirtyCheck({
    registerDirtyCheck,
    scope,
    localState: {
      model,
      decisionPrompt,
      templateFormat,
      versionId: draft.loadedVersionId,
      tag: draft.selectedTagName,
      policy: draft.policy,
    },
  });
  trackStoreForDirtyCheck(store);
  return null;
}
