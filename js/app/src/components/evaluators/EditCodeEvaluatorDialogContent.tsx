import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { useAdvertiseAgentContext } from "@phoenix/agent/context/useAdvertiseAgentContext";
import { createEvaluatorHostSubmit } from "@phoenix/agent/tools/approval";
import {
  applyDraftOperations,
  type CodeEvaluatorDraftHost,
  type CodeEvaluatorDraftSnapshot,
  createEditCodeEvaluatorDraftClientAction,
  createReadCodeEvaluatorDraftClientAction,
  createSubmitCodeEvaluatorDraftClientAction,
  type EditCodeEvaluatorDraftOperation,
  type EvaluatorSubmitResult,
  fromOutputConfigDraft,
  type SandboxConfigIndex,
  toOutputConfigDrafts,
} from "@phoenix/agent/tools/codeEvaluatorDraft";
import { registerUIOperations } from "@phoenix/agent/uiOperations/catalog";
import {
  editCodeEvaluatorDraftOperation,
  readCodeEvaluatorDraftOperation,
  submitCodeEvaluatorDraftOperation,
} from "@phoenix/agent/uiOperations/operations/codeEvaluatorDraft";
import { CodeAuthoringFields } from "@phoenix/components/evaluators/CodeAuthoringFields";
import {
  CodeEvaluatorFormBanners,
  UNAVAILABLE_SAVED_SANDBOX_MESSAGE,
} from "@phoenix/components/evaluators/CodeEvaluatorFormBanners";
import type { SandboxConfigOption } from "@phoenix/components/evaluators/CodeEvaluatorLanguageSandboxFields";
import {
  extractCodeEvaluatorVariables,
  extractRequiredCodeEvaluatorVariables,
} from "@phoenix/components/evaluators/codeEvaluatorUtils";
import { DatasetEvaluatorTestBench } from "@phoenix/components/evaluators/DatasetEvaluatorTestBench";
import { useDatasetEvaluatorDialogTitle } from "@phoenix/components/evaluators/evaluatorDialogTitles";
import { EvaluatorFormDialogContent } from "@phoenix/components/evaluators/EvaluatorFormDialogContent";
import { EvaluatorRecordInputMappingDock } from "@phoenix/components/evaluators/EvaluatorInputMappingDock";
import { EvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/EvaluatorInputVariablesProvider";
import { EvaluatorNameAndDescriptionFields } from "@phoenix/components/evaluators/EvaluatorNameAndDescriptionFields";
import type { RegisterDirtyCheck } from "@phoenix/components/evaluators/EvaluatorSlideover";
import {
  type EvaluatorSubmitGateInput,
  getEvaluatorSubmitRefusal,
  useEvaluatorSubmitGate,
} from "@phoenix/components/evaluators/evaluatorSubmitGate";
import { useEvaluatorFormDirtyCheck } from "@phoenix/components/evaluators/useEvaluatorFormDirtyCheck";
import { useAgentStore } from "@phoenix/contexts/AgentContext";
import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";
import type { AnnotationConfig } from "@phoenix/store/evaluatorStore";
import type { CodeEvaluatorLanguage } from "@phoenix/types";

export const EditCodeEvaluatorDialogContent = ({
  onSubmit,
  registerDirtyCheck,
  isSubmitting,
  mode,
  error,
  initialLanguage,
  initialSourceCode,
  sandboxConfigs,
  initialSandboxConfigId,
  codeEvaluatorNodeId,
}: {
  onSubmit: (payload: {
    language: CodeEvaluatorLanguage;
    sourceCode: string;
    sandboxConfigId?: string | null;
  }) => Promise<EvaluatorSubmitResult>;
  registerDirtyCheck: RegisterDirtyCheck;
  isSubmitting: boolean;
  mode: "create" | "update";
  error?: string;
  initialLanguage: CodeEvaluatorLanguage;
  initialSourceCode: string;
  sandboxConfigs: SandboxConfigOption[];
  initialSandboxConfigId?: string | null;
  /** Relay node ID of the underlying code evaluator, not an association wrapper. */
  codeEvaluatorNodeId?: string | null;
}) => {
  const store = useEvaluatorStoreInstance();
  const [showValidationError, setShowValidationError] = useState(false);
  const [sourceCode, setSourceCode] = useState(initialSourceCode);
  const [language, setLanguage] =
    useState<CodeEvaluatorLanguage>(initialLanguage);
  const [sandboxConfigId, setSandboxConfigId] = useState<string | null>(
    initialSandboxConfigId ?? null
  );
  const [localValidationError, setLocalValidationError] = useState<
    string | undefined
  >();

  const trackStoreForDirtyCheck = useEvaluatorFormDirtyCheck({
    registerDirtyCheck,
    localState: { sourceCode, language, sandboxConfigId },
  });
  trackStoreForDirtyCheck(store);

  const agentStore = useAgentStore();

  const advertisedCodeEvaluatorContext = useMemo(
    () => ({
      type: "code_evaluator" as const,
      evaluatorNodeId: codeEvaluatorNodeId ?? null,
    }),
    [codeEvaluatorNodeId]
  );
  useAdvertiseAgentContext(advertisedCodeEvaluatorContext);

  const localFieldsRef = useRef({ sourceCode, language, sandboxConfigId });
  useEffect(() => {
    localFieldsRef.current = { sourceCode, language, sandboxConfigId };
  }, [sourceCode, language, sandboxConfigId]);

  const sandboxConfigIndex: SandboxConfigIndex = useMemo(() => {
    const index: SandboxConfigIndex = {};
    for (const config of sandboxConfigs) {
      index[config.id] = { language: config.language };
    }
    return index;
  }, [sandboxConfigs]);
  const sandboxConfigIndexRef = useRef(sandboxConfigIndex);
  const sandboxConfigsRef = useRef(sandboxConfigs);
  useEffect(() => {
    sandboxConfigIndexRef.current = sandboxConfigIndex;
    sandboxConfigsRef.current = sandboxConfigs;
  }, [sandboxConfigIndex, sandboxConfigs]);

  const draftHostRef = useRef<CodeEvaluatorDraftHost | null>(null);
  const isDraftMounted = useCallback(() => draftHostRef.current != null, []);

  const handleSubmitRef = useRef<(() => Promise<EvaluatorSubmitResult>) | null>(
    null
  );

  useEffect(() => {
    const buildSnapshot = (): CodeEvaluatorDraftSnapshot => {
      const local = localFieldsRef.current;
      const state = store.getState();
      const firstOutputConfigName = state.outputConfigs[0]?.name ?? "";
      const draftName =
        state.evaluator.name ||
        state.evaluator.globalName ||
        firstOutputConfigName;
      return {
        mode: mode === "create" ? "create" : "edit",
        evaluatorNodeId: codeEvaluatorNodeId ?? null,
        name: draftName,
        description: state.evaluator.description,
        language: local.language,
        sourceCode: local.sourceCode,
        sandboxConfigId: local.sandboxConfigId,
        inputMapping: state.evaluator.inputMapping,
        testPayload: state.evaluatorMappingSource.source,
        outputConfigs: toOutputConfigDrafts(state.outputConfigs),
        availableSandboxConfigs: sandboxConfigsRef.current.map((config) => ({
          id: config.id,
          name: config.name,
          language: config.language,
          backendType: config.backendType,
        })),
      };
    };

    const previewOperations = (
      snapshot: CodeEvaluatorDraftSnapshot,
      operations: EditCodeEvaluatorDraftOperation[]
    ) =>
      applyDraftOperations({
        snapshot,
        operations,
        sandboxConfigs: sandboxConfigIndexRef.current,
      });

    const applyOperations = (operations: EditCodeEvaluatorDraftOperation[]) => {
      const current = buildSnapshot();
      const proposed = previewOperations(current, operations);
      if (!proposed.ok) return proposed;
      const next = proposed.output;
      localFieldsRef.current = {
        sourceCode: next.sourceCode,
        language: next.language,
        sandboxConfigId: next.sandboxConfigId,
      };
      if (next.sourceCode !== current.sourceCode) {
        setSourceCode(next.sourceCode);
      }
      if (next.language !== current.language) {
        setLanguage(next.language);
      }
      if (next.sandboxConfigId !== current.sandboxConfigId) {
        setSandboxConfigId(next.sandboxConfigId);
      }
      const state = store.getState();
      const currentStoredName =
        state.evaluator.name || state.evaluator.globalName;
      const proposedOutputConfigName = next.outputConfigs[0]?.name ?? "";
      const hasExplicitNameOperation = operations.some(
        (operation) => operation.type === "set_name"
      );
      const nextStoredName =
        mode === "create" && !currentStoredName && !hasExplicitNameOperation
          ? proposedOutputConfigName || next.name
          : next.name;
      if (nextStoredName && nextStoredName !== currentStoredName) {
        if (mode === "create") {
          state.setEvaluatorGlobalName(nextStoredName);
        }
        state.setEvaluatorName(nextStoredName);
      }
      if (next.description !== current.description) {
        state.setEvaluatorDescription(next.description);
      }
      if (
        JSON.stringify(next.outputConfigs) !==
        JSON.stringify(current.outputConfigs)
      ) {
        state.setOutputConfigs(next.outputConfigs.map(fromOutputConfigDraft));
      }
      if (
        JSON.stringify(next.inputMapping) !==
        JSON.stringify(current.inputMapping)
      ) {
        // Replaced, not set, so the mapping rows rebuild from it.
        state.replaceInputMapping(next.inputMapping);
      }
      if (
        JSON.stringify(next.testPayload) !== JSON.stringify(current.testPayload)
      ) {
        state.setTestPayload(next.testPayload);
      }
      return { ok: true as const, output: buildSnapshot() };
    };

    const host: CodeEvaluatorDraftHost = {
      getSnapshot: buildSnapshot,
      previewOperations,
      applyOperations,
      submit: createEvaluatorHostSubmit({
        getHandleSubmit: () => handleSubmitRef.current,
        unmountedError:
          "The code-evaluator form is not mounted; cannot submit.",
      }),
    };
    draftHostRef.current = host;

    const { setPendingCodeEvaluatorEdit } = agentStore.getState();
    const getDraftHost = () => draftHostRef.current;
    const unregister = registerUIOperations({
      agentStore,
      operations: [
        {
          descriptor: readCodeEvaluatorDraftOperation,
          handler: createReadCodeEvaluatorDraftClientAction({ getDraftHost }),
        },
        {
          descriptor: editCodeEvaluatorDraftOperation,
          handler: createEditCodeEvaluatorDraftClientAction({
            getDraftHost,
            setPendingCodeEvaluatorEdit,
            shouldAutoAccept: () =>
              agentStore.getState().permissions.edits === "bypass",
          }),
        },
        {
          descriptor: submitCodeEvaluatorDraftOperation,
          handler: createSubmitCodeEvaluatorDraftClientAction({
            getDraftHost,
            shouldAutoAccept: () =>
              agentStore.getState().permissions.edits === "bypass",
          }),
        },
      ],
    });
    return () => {
      draftHostRef.current = null;
      handleSubmitRef.current = null;
      unregister();
      for (const pendingEdit of Object.values(
        agentStore.getState().pendingCodeEvaluatorEditsByToolCallId
      )) {
        if (pendingEdit) {
          void pendingEdit.cancel?.();
        }
      }
    };
  }, [agentStore, store, mode, codeEvaluatorNodeId]);

  const variables = useMemo(
    () => extractCodeEvaluatorVariables({ language, sourceCode }),
    [language, sourceCode]
  );
  const requiredVariables = extractRequiredCodeEvaluatorVariables({
    language,
    sourceCode,
  });
  const gateInput: EvaluatorSubmitGateInput = {
    recordKind: "dataset",
    variables,
    requiredVariables,
    submitLabel: mode,
  };
  const gate = useEvaluatorSubmitGate(gateInput);

  const compatibleSandboxConfigs = useMemo(
    () =>
      sandboxConfigs.filter(
        (sandboxConfig) => sandboxConfig.language === language
      ),
    [language, sandboxConfigs]
  );

  const selectedSandboxConfigId = compatibleSandboxConfigs.some(
    (sandboxConfig) => sandboxConfig.id === sandboxConfigId
  )
    ? sandboxConfigId
    : null;
  const hasUnavailableSandboxSelection =
    sandboxConfigId != null && selectedSandboxConfigId == null;
  const unavailableSandboxSelectionMessage = hasUnavailableSandboxSelection
    ? UNAVAILABLE_SAVED_SANDBOX_MESSAGE
    : undefined;
  const hasNoSandboxConfigs = sandboxConfigs.length === 0;

  const handleSubmit = async (): Promise<EvaluatorSubmitResult> => {
    const isValid = await store.getState().validateAll();
    const configError = getCodeEvaluatorValidationError({
      outputConfigs: store.getState().outputConfigs,
      sourceCode,
      mode,
      sandboxConfigId: selectedSandboxConfigId,
    });
    if (!isValid || configError) {
      setShowValidationError(true);
      setLocalValidationError(configError);
      return {
        ok: false,
        error:
          configError ?? "Please fix the highlighted errors before submitting.",
      };
    }
    setShowValidationError(false);
    setLocalValidationError(undefined);
    const refusal = getEvaluatorSubmitRefusal({ gate: gateInput, store });
    if (refusal) {
      return refusal;
    }
    const hasSandboxChanged =
      sandboxConfigId !== (initialSandboxConfigId ?? null);
    const nextSandboxConfigId =
      selectedSandboxConfigId != null
        ? selectedSandboxConfigId
        : mode === "create" || hasSandboxChanged
          ? null
          : undefined;
    return onSubmit({
      language,
      sourceCode,
      sandboxConfigId: nextSandboxConfigId,
    });
  };
  // eslint-disable-next-line react/refs
  handleSubmitRef.current = handleSubmit;
  const title = useDatasetEvaluatorDialogTitle({ mode, kindLabel: "code" });

  return (
    <EvaluatorFormDialogContent
      title={title}
      submitLabel={mode === "create" ? "Create" : "Update"}
      onSubmit={() => void handleSubmit()}
      isSubmitting={isSubmitting}
      isSubmitDisabled={gate.isSubmitDisabled}
      submitHint={gate.submitHint}
      error={error}
      errorTitle={
        mode === "create"
          ? "Failed to create evaluator"
          : "Failed to update evaluator"
      }
      banner={
        <CodeEvaluatorFormBanners
          showValidationError={showValidationError}
          configError={localValidationError}
          hasNoSandboxConfigs={hasNoSandboxConfigs}
          unavailableSandboxMessage={unavailableSandboxSelectionMessage}
          sharedMappingScope={mode === "update" ? "dataset" : undefined}
        />
      }
      renderInputVariables={(form) => (
        <EvaluatorInputVariablesProvider variables={variables}>
          {form}
        </EvaluatorInputVariablesProvider>
      )}
      left={
        <>
          <EvaluatorNameAndDescriptionFields
            isNameRequired
            descriptionPlaceholder="e.g. code evaluator description"
          />
          <CodeAuthoringFields
            language={language}
            onLanguageChange={setLanguage}
            sandboxConfigs={sandboxConfigs}
            selectedSandboxConfigId={selectedSandboxConfigId}
            onSandboxChange={setSandboxConfigId}
            sourceCode={sourceCode}
            onSourceCodeChange={setSourceCode}
            isLanguageDisabled={mode !== "create"}
            isSandboxRequired={mode === "create"}
            resetSource={
              mode === "update"
                ? {
                    language: initialLanguage,
                    sourceCode: initialSourceCode,
                    kind: "saved",
                  }
                : null
            }
          />
        </>
      }
      leftDock={
        <EvaluatorRecordInputMappingDock
          recordKind="dataset"
          requiredVariables={requiredVariables}
          evaluatorKind="code"
        />
      }
      right={
        <DatasetEvaluatorTestBench
          requiredVariables={requiredVariables}
          inlineCode={{
            language,
            sourceCode,
            sandboxConfigId: selectedSandboxConfigId,
          }}
          agentTest={{ kind: "code", isDraftMounted }}
        />
      }
    />
  );
};

// Validation helper
const getCodeEvaluatorValidationError = ({
  outputConfigs,
  sourceCode,
  mode,
  sandboxConfigId,
}: {
  outputConfigs: AnnotationConfig[];
  sourceCode: string;
  mode: "create" | "update";
  sandboxConfigId: string | null;
}) => {
  if (sourceCode.trim().length === 0) {
    return "Source code is required.";
  }
  if (outputConfigs.length === 0) {
    return "At least one output config is required.";
  }
  // Require sandbox selection when creating a new evaluator
  if (mode === "create" && sandboxConfigId == null) {
    return "Please select a sandbox configuration.";
  }
  return undefined;
};
