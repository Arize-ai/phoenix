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

/**
 * A decision draft as a bench previews it: its definition, or why it cannot
 * be tested yet.
 */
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
 * The evaluator a bench previews, one of: a saved code evaluator, a built-in
 * evaluator, a code draft, a decision draft, or (with none of those) the LLM
 * draft in the playground store.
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
 * Stands in for the evaluator's name until the author types one. The name
 * doubles as the annotation's, so a test needs some name, but an unnamed
 * draft is not a reason to keep the author from seeing what it returns:
 * the name is only checked when the evaluator is saved.
 */
export const UNTITLED_EVALUATOR_NAME = "untitled-evaluator";

/** The name the bench runs a draft's previews, and names their results, under. */
export function selectPreviewEvaluatorName(
  state: Pick<EvaluatorStore, "evaluator">
): string {
  return state.evaluator.globalName.trim() || UNTITLED_EVALUATOR_NAME;
}

/** The definition with the stand-in name filled in wherever a name is blank. */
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
 * The evaluator the preview runs, built the same way at render time
 * for the fingerprint and at click time for the request, so a run's
 * fingerprint and the bench's current one can only differ when the
 * definition did.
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

/**
 * What a preview result was run against; a result goes stale when the
 * bench's current fingerprint no longer matches its run's.
 */
export function fingerprintDefinition(
  evaluator: PreviewEvaluatorInput | null,
  inputMapping: EvaluatorInputMapping
): string {
  // A decision's optimization direction only says which answer is good, so
  // a result stays current across a direction edit; the bench recolours it.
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

/**
 * What a row's result was run against: the definition and the data sent for
 * the row. Editing either leaves the row's result stale.
 */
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
 * The rows to send, one request's worth per batch. A record can be listed
 * twice under one key (an in-progress trace with two root spans) and the
 * server rejects a repeated key, so each key is sent once; and the server
 * takes at most EVALUATOR_PREVIEW_MAX_SUBJECTS subjects per request.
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

/** The preview runs, keyed by row; results survive a load-more. */
export function useEvaluatorPreviewRuns({
  codeEvaluatorId,
  builtInEvaluatorId,
  inlineCode,
  decision,
  playgroundStore,
}: EvaluatorPreviewDefinition) {
  // The fingerprint reads the playground store at render, which the compiler
  // cannot see through; left unmemoized, every render recomputes it from
  // whatever the stores hold now.
  "use no memo";
  const evaluatorStore = useEvaluatorStoreInstance();
  const credentials = useCredentialsContext((state) => state);
  const [runs, setRuns] = useState<Record<string, RecordedRun>>({});
  const [runError, setRunError] = useState<string | null>(null);
  const startPreview = useEvaluatorPreviewStream();
  // Closing the bench closes its streams, and the server stops their work.
  // Each stream's cancel also settles its batch, since a disposed stream
  // reports nothing more and a caller (PXI) would otherwise wait forever.
  const activePreviewsRef = useRef(new Map<Disposable, () => void>());
  // The run that owns each row: the latest one started on it. A row tested
  // again (or caught by a second Test all) while a stream is still running
  // belongs to the newer run, and the older stream's results and errors for
  // it are ignored.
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
  // Subscribed so an edit to the prompt, model, mapping, or annotation config
  // re-renders the bench and the fingerprint below moves with it.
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
  // Checked with the stand-in name in place: a blank name is not what stops
  // a test, only a configuration that would fail on the server.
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
  const isRunnable = outputConfigErrors.length === 0 && decisionBlocker == null;
  const runBlocker = isRunnable
    ? null
    : (decisionBlocker ??
      "Fix the evaluator's annotation configuration to test");

  /**
   * Tests one request's worth of rows, each key once, in one stream; resolves
   * with each row's finished run once the stream has settled them all.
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
    // What each row's run came to, for a caller (PXI) awaiting the batch;
    // a row a newer run has taken over still reports this run's result.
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
        // Rows a newer run has taken over are that run's to report on.
        const ownedKeys = [...pendingKeys].filter(ownsRow);
        if (ownedKeys.length === 0) {
          return;
        }
        for (const rowKey of ownedKeys) {
          rowRunIdsRef.current.delete(rowKey);
        }
        // The definition could not run at all, so no row has a verdict
        // from it: the error shows once, and the rows keep what they had.
        setRunError(message);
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
   * Tests the rows in as few streams as the server's subject cap allows;
   * each row fills in as its result arrives.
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
    runError,
    isRunnable,
    runBlocker,
    definitionFingerprint,
  };
}
