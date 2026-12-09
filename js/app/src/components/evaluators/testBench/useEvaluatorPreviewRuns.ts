import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import type { Disposable } from "relay-runtime";
import invariant from "tiny-invariant";
import { useShallow } from "zustand/react/shallow";

import type {
  InlineCodeEvaluatorInput,
  InlineDecisionEvaluatorInput,
  InlineLLMEvaluatorInput,
} from "@phoenix/components/evaluators/__generated__/useEvaluatorPreviewSubscription.graphql";
import { withoutOptimizationDirections } from "@phoenix/components/evaluators/decision/decisionPolicyUtils";
import type { DecisionEvaluatorDraft } from "@phoenix/components/evaluators/decision/useDecisionEvaluatorDraft";
import { hasInvalidEvaluatorPath } from "@phoenix/components/evaluators/evaluatorJsonPath";
import type {
  FinishedRecordedRun,
  RecordedRun,
  RecordedRunRow,
} from "@phoenix/components/evaluators/testBench/evaluatorTestBenchTypes";
import {
  EVALUATOR_PREVIEW_MAX_SUBJECTS,
  useEvaluatorPreviewStream,
} from "@phoenix/components/evaluators/useEvaluatorPreview";
import {
  buildOutputConfigsInput,
  createLLMEvaluatorPayload,
  getOutputConfigValidationErrors,
} from "@phoenix/components/evaluators/utils";
import { toGqlCredentials } from "@phoenix/components/playground/playgroundInstanceUtils";
import { useCredentialsContext } from "@phoenix/contexts/CredentialsContext";
import {
  useEvaluatorStore,
  useEvaluatorStoreInstance,
} from "@phoenix/contexts/EvaluatorContext";
import type { usePlaygroundStore } from "@phoenix/contexts/PlaygroundContext";
import type { EvaluatorStore } from "@phoenix/store/evaluatorStore";
import type {
  CodeEvaluatorLanguage,
  EvaluatorInputMapping,
} from "@phoenix/types";
import { getMutationErrorMessage } from "@phoenix/utils/errorUtils";

export type EvaluatorPreviewInlineCode = {
  language: CodeEvaluatorLanguage;
  sourceCode: string;
  sandboxConfigId: string | null;
};

export type EvaluatorPreviewDecision =
  | { definition: Omit<InlineDecisionEvaluatorInput, "name"> }
  | { blocker: string };

/** Returns a decision draft's test definition, or why it can't be tested yet. */
export function toDecisionPreview(
  draft: DecisionEvaluatorDraft
): EvaluatorPreviewDecision {
  try {
    return { definition: draft.getTestDefinition() };
  } catch (error) {
    return { blocker: getMutationErrorMessage(error).replace(/\.$/, "") };
  }
}

/**
 * The evaluator to preview: a saved code evaluator, a built-in evaluator, a
 * code draft, a decision draft, or, if none is set, the playground's LLM draft.
 */
export type EvaluatorPreviewDefinition = {
  codeEvaluatorId?: string;
  builtInEvaluatorId?: string;
  inlineCode?: EvaluatorPreviewInlineCode;
  decision?: EvaluatorPreviewDecision;
  playgroundStore?: ReturnType<typeof usePlaygroundStore>;
};

export type PreviewEvaluatorInput =
  | { codeEvaluatorId: string }
  | { builtInEvaluatorId: string }
  | { inlineCodeEvaluator: InlineCodeEvaluatorInput }
  | { inlineLlmEvaluator: InlineLLMEvaluatorInput }
  | { inlineDecisionEvaluator: InlineDecisionEvaluatorInput };

/**
 * The preview name for an evaluator with no name yet. Previews need a name
 * because it is also the annotation name; a blank name only blocks saving.
 */
export const UNTITLED_EVALUATOR_NAME = "untitled-evaluator";

/** The evaluator name used for previews and their results. */
export function selectPreviewEvaluatorName(
  state: Pick<EvaluatorStore, "evaluator">
): string {
  return state.evaluator.globalName.trim() || UNTITLED_EVALUATOR_NAME;
}

/** Fills in the preview name for the evaluator and any unnamed output configs. */
function withPreviewName(
  state: Pick<EvaluatorStore, "evaluator" | "outputConfigs">
): { name: string; outputConfigs: EvaluatorStore["outputConfigs"] } {
  const name = selectPreviewEvaluatorName(state);
  return {
    name,
    outputConfigs: state.outputConfigs.map((config) =>
      config.name.trim() ? config : { ...config, name }
    ),
  };
}

/**
 * Builds the preview's evaluator input. Used for both the render-time
 * fingerprint and the request, so the two differ only when the definition
 * changed.
 */
function buildPreviewEvaluator({
  codeEvaluatorId,
  builtInEvaluatorId,
  inlineCode,
  decision,
  playgroundStore,
  state,
}: EvaluatorPreviewDefinition & {
  state: Pick<EvaluatorStore, "evaluator" | "outputConfigs">;
}): PreviewEvaluatorInput | null {
  if (codeEvaluatorId) {
    return { codeEvaluatorId };
  }
  if (builtInEvaluatorId) {
    return { builtInEvaluatorId };
  }
  const { name, outputConfigs } = withPreviewName(state);
  if (decision) {
    if ("definition" in decision) {
      return { inlineDecisionEvaluator: { ...decision.definition, name } };
    }
    return null;
  }
  if (inlineCode) {
    return {
      inlineCodeEvaluator: {
        name,
        language: inlineCode.language,
        sourceCode: inlineCode.sourceCode,
        outputConfigs: buildOutputConfigsInput(outputConfigs),
        sandboxConfigId: inlineCode.sandboxConfigId,
        description: state.evaluator.description || null,
      },
    };
  }
  const instanceId = playgroundStore?.getState().instances[0]?.id;
  if (playgroundStore == null || instanceId == null) {
    return null;
  }
  const payload = createLLMEvaluatorPayload({
    playgroundStore,
    instanceId,
    name,
    description: state.evaluator.description,
    outputConfigs,
    inputMapping: state.evaluator.inputMapping,
    includeExplanation: state.evaluator.includeExplanation,
    datasetId: "",
  });
  return {
    inlineLlmEvaluator: {
      name: payload.name,
      description: payload.description,
      outputConfigs: payload.outputConfigs,
      promptVersion: payload.promptVersion,
    },
  };
}

/** Fingerprints the evaluator definition and input mapping. */
export function fingerprintDefinition(
  evaluator: PreviewEvaluatorInput | null,
  inputMapping: EvaluatorInputMapping
): string {
  // Optimization direction only changes how a result is colored, so editing it
  // should not make results stale.
  const decision =
    evaluator != null && "inlineDecisionEvaluator" in evaluator
      ? evaluator.inlineDecisionEvaluator
      : null;
  const fingerprinted = decision?.scoringConfig
    ? {
        inlineDecisionEvaluator: {
          ...decision,
          scoringConfig: withoutOptimizationDirections(decision.scoringConfig),
        },
      }
    : evaluator;
  return JSON.stringify({ evaluator: fingerprinted, inputMapping });
}

/** Fingerprints a row's run: the definition plus the row's context. */
export function fingerprintRowRun({
  definitionFingerprint,
  context,
}: {
  definitionFingerprint: string;
  context: unknown;
}): string {
  return JSON.stringify({ definition: definitionFingerprint, context });
}

/**
 * Splits rows into request batches of at most EVALUATOR_PREVIEW_MAX_SUBJECTS.
 * Rows are deduplicated by key: a record can be listed twice (an in-progress
 * trace with two root spans), and the server rejects duplicate keys.
 */
export function previewSubjectBatches<Row extends { key: string }>(
  rows: readonly Row[]
): Row[][] {
  const unique = [...new Map(rows.map((row) => [row.key, row])).values()];
  const batches: Row[][] = [];
  for (
    let start = 0;
    start < unique.length;
    start += EVALUATOR_PREVIEW_MAX_SUBJECTS
  ) {
    batches.push(unique.slice(start, start + EVALUATOR_PREVIEW_MAX_SUBJECTS));
  }
  return batches;
}

const subscribeToNothing = () => () => {};

/** Runs evaluator previews on rows and keeps each row's latest run by key. */
export function useEvaluatorPreviewRuns({
  codeEvaluatorId,
  builtInEvaluatorId,
  inlineCode,
  decision,
  playgroundStore,
}: EvaluatorPreviewDefinition) {
  // The fingerprint reads the playground store during render, which the
  // compiler can't track, so it must be recomputed on every render.
  "use no memo";
  const evaluatorStore = useEvaluatorStoreInstance();
  const credentials = useCredentialsContext((state) => state);
  const [runs, setRuns] = useState<Record<string, RecordedRun>>({});
  const [runError, setRunError] = useState<{
    message: string;
    definitionFingerprint: string;
  } | null>(null);
  const startPreview = useEvaluatorPreviewStream();
  // Open streams are disposed on unmount. Each cancel callback also resolves
  // its batch, since a disposed stream emits nothing and an awaiting caller
  // (PXI) would hang.
  const activePreviewsRef = useRef(new Map<Disposable, () => void>());
  // The latest run id per row. When a row is re-tested before an older stream
  // finishes, the older stream's results for that row are ignored.
  const rowRunIdsRef = useRef(new Map<string, number>());
  const nextRunIdRef = useRef(0);
  useEffect(() => {
    const activePreviews = activePreviewsRef.current;
    return () => {
      for (const [preview, cancel] of activePreviews) {
        preview.dispose();
        cancel();
      }
      activePreviews.clear();
    };
  }, []);
  // Subscribed so definition edits re-render and update the fingerprint.
  const definitionState = useEvaluatorStore(
    useShallow((state) => ({
      evaluator: state.evaluator,
      outputConfigs: state.outputConfigs,
    }))
  );
  useSyncExternalStore(
    playgroundStore?.subscribe ?? subscribeToNothing,
    () => playgroundStore?.getState().instances
  );
  const definitionFingerprint = fingerprintDefinition(
    buildPreviewEvaluator({
      codeEvaluatorId,
      builtInEvaluatorId,
      inlineCode,
      decision,
      playgroundStore,
      state: definitionState,
    }),
    definitionState.evaluator.inputMapping
  );
  // Validated with the preview name filled in, so a blank name doesn't block
  // testing.
  const outputConfigErrors =
    codeEvaluatorId != null ||
    builtInEvaluatorId != null ||
    inlineCode != null ||
    decision != null
      ? []
      : getOutputConfigValidationErrors(
          withPreviewName(definitionState).outputConfigs
        );
  const decisionBlocker =
    decision != null && "blocker" in decision ? decision.blocker : null;
  const hasInvalidPath = hasInvalidEvaluatorPath(
    definitionState.evaluator.inputMapping.pathMapping
  );
  const isRunnable =
    outputConfigErrors.length === 0 &&
    decisionBlocker == null &&
    !hasInvalidPath;
  const runBlocker = isRunnable
    ? null
    : (decisionBlocker ??
      (hasInvalidPath
        ? "Fix the input mapping to test"
        : "Fix the evaluator's annotation configuration to test"));

  /**
   * Tests one batch of rows in a single stream. Resolves with each row's
   * finished run once all have settled.
   */
  const runOnBatch = (
    rows: readonly RecordedRunRow[]
  ): Promise<Map<string, FinishedRecordedRun>> => {
    const state = evaluatorStore.getState();
    const evaluator = buildPreviewEvaluator({
      codeEvaluatorId,
      builtInEvaluatorId,
      inlineCode,
      decision,
      playgroundStore,
      state,
    });
    invariant(evaluator, "a playground instance is required");
    const batchDefinitionFingerprint = fingerprintDefinition(
      evaluator,
      state.evaluator.inputMapping
    );
    const subjectContextByKey = new Map(
      rows.map(({ key, context }) => [key, context])
    );
    const fingerprintOf = (rowKey: string) =>
      fingerprintRowRun({
        definitionFingerprint: batchDefinitionFingerprint,
        context: subjectContextByKey.get(rowKey),
      });
    const pendingKeys = new Set(subjectContextByKey.keys());
    const runId = ++nextRunIdRef.current;
    for (const rowKey of pendingKeys) {
      rowRunIdsRef.current.set(rowKey, runId);
    }
    const ownsRow = (rowKey: string) =>
      rowRunIdsRef.current.get(rowKey) === runId;
    setRunError(null);
    setRuns((current) => {
      const next = { ...current };
      for (const rowKey of pendingKeys) {
        const previous = current[rowKey];
        next[rowKey] = {
          status: "running",
          fingerprint: fingerprintOf(rowKey),
          previous:
            previous?.status === "running" ? previous.previous : previous,
        };
      }
      return next;
    });
    // Returned to an awaiting caller (PXI). Includes rows a newer run has
    // taken over.
    const finishedRuns = new Map<string, FinishedRecordedRun>();
    let resolveBatch: (
      runs: Map<string, FinishedRecordedRun>
    ) => void = () => {};
    const settled = new Promise<Map<string, FinishedRecordedRun>>((resolve) => {
      resolveBatch = resolve;
    });
    const settle = (rowKey: string, run: FinishedRecordedRun) => {
      pendingKeys.delete(rowKey);
      finishedRuns.set(rowKey, run);
      if (!ownsRow(rowKey)) {
        return;
      }
      rowRunIdsRef.current.delete(rowKey);
      setRuns((current) => ({ ...current, [rowKey]: run }));
    };
    let isFinished = false;
    let preview: Disposable | null = null;
    const finish = () => {
      isFinished = true;
      if (preview != null) {
        activePreviewsRef.current.delete(preview);
      }
    };
    preview = startPreview({
      input: {
        evaluator,
        inputMapping: state.evaluator.inputMapping,
        subjects: [...subjectContextByKey].map(([key, context]) => ({
          key,
          context,
        })),
        credentials: toGqlCredentials(credentials),
      },
      onSubjectResult(result) {
        settle(
          result.key,
          result.error != null
            ? {
                status: "error",
                fingerprint: fingerprintOf(result.key),
                message: result.error,
              }
            : {
                status: "done",
                fingerprint: fingerprintOf(result.key),
                results: [...result.results],
              }
        );
      },
      onError(message) {
        finish();
        for (const rowKey of pendingKeys) {
          finishedRuns.set(rowKey, {
            status: "error",
            fingerprint: fingerprintOf(rowKey),
            message,
          });
        }
        resolveBatch(finishedRuns);
        // Rows taken over by a newer run are left to that run.
        const ownedKeys = [...pendingKeys].filter(ownsRow);
        if (ownedKeys.length === 0) {
          return;
        }
        for (const rowKey of ownedKeys) {
          rowRunIdsRef.current.delete(rowKey);
        }
        // The evaluator could not run at all, so show one error and restore
        // each row's previous result.
        setRunError({
          message,
          definitionFingerprint: batchDefinitionFingerprint,
        });
        setRuns((current) => {
          const next = { ...current };
          for (const rowKey of ownedKeys) {
            const run = current[rowKey];
            if (run?.status !== "running") {
              continue;
            }
            if (run.previous) {
              next[rowKey] = run.previous;
            } else {
              delete next[rowKey];
            }
          }
          return next;
        });
      },
      onCompleted() {
        finish();
        for (const rowKey of [...pendingKeys]) {
          settle(rowKey, {
            status: "error",
            fingerprint: fingerprintOf(rowKey),
            message: "The preview returned no result for this record",
          });
        }
        resolveBatch(finishedRuns);
      },
    });
    if (!isFinished) {
      activePreviewsRef.current.set(preview, () => {
        for (const rowKey of pendingKeys) {
          finishedRuns.set(rowKey, {
            status: "error",
            fingerprint: fingerprintOf(rowKey),
            message: "The evaluator form closed before the test finished",
          });
        }
        resolveBatch(finishedRuns);
      });
    }
    return settled;
  };

  /**
   * Tests rows in as few streams as the server's subject limit allows. Each
   * row updates as its result arrives.
   */
  const runOnRows = async (
    rows: readonly RecordedRunRow[]
  ): Promise<FinishedRecordedRun[]> => {
    const batches = await Promise.all(
      previewSubjectBatches(rows).map(runOnBatch)
    );
    const finishedByKey = new Map(batches.flatMap((batch) => [...batch]));
    return rows.map(
      (row) =>
        finishedByKey.get(row.key) ?? {
          status: "error",
          fingerprint: fingerprintRowRun({
            definitionFingerprint,
            context: row.context,
          }),
          message: "The preview returned no result for this record",
        }
    );
  };

  return {
    runs,
    runOnRows,
    runError:
      runError?.definitionFingerprint === definitionFingerprint
        ? runError.message
        : null,
    isRunnable,
    runBlocker,
    definitionFingerprint,
  };
}
