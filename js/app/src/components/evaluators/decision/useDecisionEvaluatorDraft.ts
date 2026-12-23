import { useEffect, useState } from "react";

import { DECISION_EVALUATOR_DRAFT_INSTANCE_ID } from "@phoenix/components/evaluators/decision/DecisionEvaluatorDraftProvider";
import {
  type DecisionEvaluatorData,
  inputNamesFromSchema,
} from "@phoenix/components/evaluators/decision/decisionEvaluatorUtils";
import {
  type DecisionQuestionDefinition,
  type DecisionScoringConfigValue,
  isPolicyValid,
  normalizePolicy,
  policyOutputToInput,
  toDecisionQuestionDefinitions,
  validatePolicy,
} from "@phoenix/components/evaluators/decision/decisionPolicyUtils";
import type { DecisionVersionSelection } from "@phoenix/components/evaluators/decision/DecisionVersionPicker";
import { extractDecisionVariables } from "@phoenix/components/playground/decisionUtils";
import { fetchPlaygroundDecisionAsInstance } from "@phoenix/components/playground/fetchPlaygroundDecision";
import { toDecisionVersionInput } from "@phoenix/components/playground/savedDecisionUtils";
import {
  usePlaygroundContext,
  usePlaygroundStore,
} from "@phoenix/contexts/PlaygroundContext";
import type { DecisionQuestionDraft } from "@phoenix/store/playground";
import { selectPlaygroundInstanceDecisionPrompt } from "@phoenix/store/playground/selectors";
import { getMutationErrorMessage } from "@phoenix/utils/errorUtils";

type DecisionVersionInput = ReturnType<typeof toDecisionVersionInput>;

/** The questions of a decision draft as the scoring config reads them. */
export function toDecisionQuestionDefinitionsFromDrafts(
  questions: readonly DecisionQuestionDraft[]
): DecisionQuestionDefinition[] {
  return questions.map((question) =>
    question.type === "choice"
      ? {
          type: "choice",
          name: question.name,
          choices: question.choices.map(({ value }) => value),
        }
      : question.type === "scale"
        ? {
            type: "scale",
            name: question.name,
            levels: question.levels.map(({ label }) => label),
          }
        : { type: "predicate", name: question.name }
  );
}

/** Selects the source evaluator's decision version, as the version picker would. */
function toSourceSelection(
  sourceEvaluator: DecisionEvaluatorData
): DecisionVersionSelection {
  const { decisionVersion } = sourceEvaluator;
  return {
    decisionId: decisionVersion.decision.id,
    decisionName: decisionVersion.decision.name,
    versionId: decisionVersion.id,
    tagName: null,
    questions: toDecisionQuestionDefinitions(decisionVersion.questions),
    variables: inputNamesFromSchema(sourceEvaluator.inputSchema),
  };
}

/**
 * Must render inside a {@link DecisionEvaluatorDraftProvider}.
 *
 * `initialEvaluator` edits an existing evaluator. `sourceEvaluator` starts a
 * new one with that evaluator's decision version and scoring.
 * `initialPolicy` starts a new one with that scoring.
 */
export function useDecisionEvaluatorDraft({
  initialEvaluator,
  sourceEvaluator,
  initialPolicy,
}: {
  initialEvaluator?: DecisionEvaluatorData;
  sourceEvaluator?: DecisionEvaluatorData;
  initialPolicy?: DecisionScoringConfigValue;
}) {
  const playground = usePlaygroundStore();
  const instance = usePlaygroundContext((state) => state.instances[0]);
  const decisionPrompt = usePlaygroundContext(
    selectPlaygroundInstanceDecisionPrompt(instance.id)
  );
  const templateFormat = usePlaygroundContext((state) => state.templateFormat);
  const [selection, setSelection] = useState<DecisionVersionSelection | null>(
    () => (sourceEvaluator ? toSourceSelection(sourceEvaluator) : null)
  );
  const seedEvaluator = initialEvaluator ?? sourceEvaluator;
  const [policyDraft, setPolicyDraft] =
    useState<DecisionScoringConfigValue | null>(
      seedEvaluator
        ? policyOutputToInput(seedEvaluator.scoringConfig)
        : (initialPolicy ?? null)
    );
  const [selectedTagName, setSelectedTagName] = useState<string | null>(null);
  const [loadedVersionId, setLoadedVersionId] = useState(
    initialEvaluator?.decisionVersion.id
  );
  const [loadedVersion, setLoadedVersion] = useState<string | null>(null);
  const [isVersionReady, setIsVersionReady] = useState(!seedEvaluator);
  const [isLoading, setIsLoading] = useState(!!seedEvaluator);
  const [loadError, setLoadError] = useState<string | undefined>();
  const selectedDecisionId =
    selection?.decisionId ?? initialEvaluator?.decisionVersion.decision.id;
  const selectedVersionId = selectedTagName
    ? undefined
    : (selection?.versionId ?? initialEvaluator?.decisionVersion.id);

  useEffect(() => {
    if (!selectedDecisionId || (!selectedVersionId && !selectedTagName)) {
      return () => undefined;
    }
    let isCurrent = true;
    // eslint-disable-next-line react/set-state-in-effect -- fetch starts after this render
    setIsLoading(true);
    setIsVersionReady(false);
    setLoadError(undefined);
    void fetchPlaygroundDecisionAsInstance({
      decisionId: selectedDecisionId,
      decisionVersionId: selectedVersionId,
      tagName: selectedTagName,
      templateFormat: null,
    })
      .then((loaded) => {
        if (!isCurrent) return;
        if (!loaded)
          throw new Error("The Decision version could not be loaded.");
        const state = playground.getState();
        state.setTemplateFormat(loaded.templateFormat);
        state.loadInstance({
          instanceId: DECISION_EVALUATOR_DRAFT_INSTANCE_ID,
          instance: loaded.instance,
        });
        setLoadedVersionId(loaded.instance.decision?.versionId);
        setLoadedVersion(
          JSON.stringify(
            toDecisionVersionInput({
              instance: {
                model: loaded.instance.model,
                decisionPrompt: loaded.instance.decisionPrompt,
              },
              templateFormat: loaded.templateFormat,
            })
          )
        );
        setIsLoading(false);
        setIsVersionReady(true);
      })
      .catch((error: unknown) => {
        if (!isCurrent) return;
        setLoadError(getMutationErrorMessage(error));
        setIsLoading(false);
      });
    return () => {
      isCurrent = false;
    };
  }, [playground, selectedDecisionId, selectedVersionId, selectedTagName]);

  const questions = toDecisionQuestionDefinitionsFromDrafts(
    decisionPrompt?.questions ?? []
  );
  const variables = extractDecisionVariables({
    draft: decisionPrompt!,
    templateFormat,
  });
  const policy = normalizePolicy(questions, policyDraft);
  const readVersion = (purpose: "save" | "test") =>
    toDecisionVersionInput({
      instance: { model: instance.model, decisionPrompt },
      templateFormat,
      purpose,
    });
  let version: DecisionVersionInput | null = null;
  let draftError: string | null = null;
  try {
    version = readVersion("save");
  } catch (error) {
    draftError = getMutationErrorMessage(error);
  }
  const hasDecisionChanges =
    loadedVersion == null || JSON.stringify(version) !== loadedVersion;

  const getDefinition = (name: string, purpose: "save" | "test" = "save") => {
    if (isLoading || !isVersionReady)
      throw new Error("Load a Decision version before continuing.");
    const current = purpose === "test" ? readVersion("test") : version;
    if (!current)
      throw new Error(draftError ?? "Complete the Decision definition.");
    if (!isPolicyValid(validatePolicy(policy)))
      throw new Error("Fix the scoring settings before continuing.");
    return { name, decisionVersion: current, scoringConfig: policy };
  };

  /** The unsaved definition a test runs, without the name a binding gives it. */
  const getTestDefinition = () => {
    const { decisionVersion, scoringConfig } = getDefinition("", "test");
    return { decisionVersion, scoringConfig };
  };

  const getCreateDecisionSource = () =>
    hasDecisionChanges
      ? { decisionVersion: version, decisionId: selectedDecisionId }
      : { decisionVersionId: loadedVersionId };

  const getUpdateDecisionSource = () =>
    hasDecisionChanges
      ? { decisionVersion: version }
      : loadedVersionId !== initialEvaluator?.decisionVersion.id
        ? { decisionVersionId: loadedVersionId }
        : {};

  return {
    initialEvaluator,
    selection,
    selectedTagName,
    loadedVersionId,
    hasDecisionChanges,
    isLoading,
    isVersionReady,
    loadError,
    questions,
    variables,
    policy,
    setPolicy: setPolicyDraft,
    pickVersion: (next: DecisionVersionSelection | null) => {
      setSelection(next);
      setPolicyDraft(null);
    },
    selectVersion: (versionId: string) => {
      if (!initialEvaluator) return;
      setSelectedTagName(null);
      setSelection({
        decisionId: initialEvaluator.decisionVersion.decision.id,
        decisionName: initialEvaluator.decisionVersion.decision.name,
        versionId,
        tagName: null,
        variables: [],
        questions: [],
      });
    },
    selectTag: setSelectedTagName,
    getDefinition,
    getTestDefinition,
    getCreateDecisionSource,
    getUpdateDecisionSource,
  };
}

export type DecisionEvaluatorDraft = ReturnType<
  typeof useDecisionEvaluatorDraft
>;

/** Why a form whose Decision version is still loading cannot save yet. */
export function getDecisionPendingReason(
  draft: DecisionEvaluatorDraft
): string | null {
  return draft.isLoading || !draft.isVersionReady
    ? "the form is still loading its Decision version; try again in a moment."
    : null;
}
