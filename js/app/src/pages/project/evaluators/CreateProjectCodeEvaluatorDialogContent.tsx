import { useState } from "react";
import {
  graphql,
  useLazyLoadQuery,
  useMutation,
  useRelayEnvironment,
} from "react-relay";

import type { EvaluatorSubmitResult } from "@phoenix/agent/tools/approval";
import { Alert, LinkButton } from "@phoenix/components";
import { useTimeRange } from "@phoenix/components/datetime";
import { CodeAuthoringFields } from "@phoenix/components/evaluators/CodeAuthoringFields";
import { mapSandboxConfigOptions } from "@phoenix/components/evaluators/CodeEvaluatorLanguageSandboxFields";
import {
  getDefaultCodeEvaluatorSource,
  extractCodeEvaluatorVariables,
  extractRequiredCodeEvaluatorVariables,
} from "@phoenix/components/evaluators/codeEvaluatorUtils";
import { commitAsync } from "@phoenix/components/evaluators/decision/decisionEvaluatorUtils";
import { EvaluatorFormDialogContent } from "@phoenix/components/evaluators/EvaluatorFormDialogContent";
import { EvaluatorRecordInputMappingDock } from "@phoenix/components/evaluators/EvaluatorInputMappingDock";
import { CodeEvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/CodeEvaluatorInputVariablesProvider";
import {
  buildInputSchemaInput,
  buildOutputConfigsInput,
  getOutputConfigValidationErrors,
} from "@phoenix/components/evaluators/utils";
import { EVALUATOR_FILTER_PARAM } from "@phoenix/constants/searchParams";
import { useEvaluatorStoreInstance } from "@phoenix/contexts/EvaluatorContext";
import { useFilterSearchParam } from "@phoenix/hooks";
import type { CreateProjectCodeEvaluatorDialogContentMutation } from "@phoenix/pages/project/evaluators/__generated__/CreateProjectCodeEvaluatorDialogContentMutation.graphql";
import type { CreateProjectCodeEvaluatorDialogContentQuery } from "@phoenix/pages/project/evaluators/__generated__/CreateProjectCodeEvaluatorDialogContentQuery.graphql";
import { ProjectCodeEvaluatorFormSections } from "@phoenix/pages/project/evaluators/ProjectEvaluatorFormSections";
import { ProjectEvaluatorScopePanel } from "@phoenix/pages/project/evaluators/ProjectEvaluatorScopePanel";
import {
  getProjectEvaluatorSubmitRefusal,
  useProjectEvaluatorFilterValidity,
  type ProjectEvaluatorSubmitGateInput,
  useProjectEvaluatorSubmitGate,
} from "@phoenix/pages/project/evaluators/projectEvaluatorSubmitGate";
import {
  toEvaluationDelayInput,
  toEvaluatorRecordKind,
  type ProjectEvaluatorScope,
} from "@phoenix/pages/project/evaluators/projectEvaluatorTypes";
import { refetchProjectEvaluators } from "@phoenix/pages/project/evaluators/refetchProjectEvaluators";
import {
  type EvaluatorFormDirtyCheck,
  useEvaluatorFormDirtyCheck,
} from "@phoenix/pages/project/evaluators/useEvaluatorFormDirtyCheck";
import { useProjectCodeEvaluatorDraftRegistration } from "@phoenix/pages/project/evaluators/useProjectCodeEvaluatorDraftRegistration";
import type { CodeEvaluatorLanguage } from "@phoenix/types";
import { getMutationErrorMessage } from "@phoenix/utils/errorUtils";

export const CreateProjectCodeEvaluatorDialogContent = ({
  title,
  projectId,
  scope,
  onScopeChange,
  onSuccess,
  registerDirtyCheck,
  initialValues,
}: {
  title: string;
  projectId: string;
  scope: ProjectEvaluatorScope;
  onScopeChange: (scope: ProjectEvaluatorScope) => void;
  onSuccess: () => void;
  registerDirtyCheck: (check: EvaluatorFormDirtyCheck) => void;
  initialValues?: {
    language: CodeEvaluatorLanguage;
    sourceCode: string;
    sandboxConfigId: string | null;
  };
}) => {
  const store = useEvaluatorStoreInstance();
  const environment = useRelayEnvironment();
  const { timeRange } = useTimeRange();
  const [filter] = useFilterSearchParam(EVALUATOR_FILTER_PARAM);
  const data = useLazyLoadQuery<CreateProjectCodeEvaluatorDialogContentQuery>(
    graphql`
      query CreateProjectCodeEvaluatorDialogContentQuery {
        sandboxProviders {
          backendType
          supportedLanguages
          enabled
          configs {
            id
            name
            description
            language
            timeout
            config {
              envVars {
                name
                secretKey
              }
              internetAccess {
                mode
              }
              dependencies {
                packages
              }
            }
          }
        }
        sandboxBackends {
          backendType
          status
          supportsEnvVars
          internetAccess
          supportsDependencies
        }
      }
    `,
    {}
  );
  const sandboxConfigs = mapSandboxConfigOptions(
    data.sandboxProviders,
    data.sandboxBackends
  );

  const recordKind = toEvaluatorRecordKind(scope.targetType);
  const [language, setLanguage] = useState<CodeEvaluatorLanguage>(
    initialValues?.language ?? "PYTHON"
  );
  const [sourceCode, setSourceCode] = useState(
    () =>
      initialValues?.sourceCode ??
      getDefaultCodeEvaluatorSource("PYTHON", recordKind)
  );
  const [sandboxConfigId, setSandboxConfigId] = useState<string | null>(
    initialValues?.sandboxConfigId ?? null
  );
  const trackStoreForDirtyCheck = useEvaluatorFormDirtyCheck({
    registerDirtyCheck,
    scope,
    localState: { language, sourceCode, sandboxConfigId },
  });
  trackStoreForDirtyCheck(store);
  const [error, setError] = useState<string | undefined>();
  const [validationMessage, setValidationMessage] = useState<
    string | undefined
  >();
  const filterValidity = useProjectEvaluatorFilterValidity();

  const variables = extractCodeEvaluatorVariables({ language, sourceCode });
  const requiredVariables = extractRequiredCodeEvaluatorVariables({
    language,
    sourceCode,
  });
  const gateInput: ProjectEvaluatorSubmitGateInput = {
    targetType: scope.targetType,
    filterValidity,
    variables,
    requiredVariables,
    submitLabel: "create",
  };
  const gate = useProjectEvaluatorSubmitGate(gateInput);

  // A sandbox config is only valid for its own language.
  const selectedSandboxConfigId = sandboxConfigs.some(
    (config) => config.id === sandboxConfigId && config.language === language
  )
    ? sandboxConfigId
    : null;
  const hasNoSandboxConfigs = sandboxConfigs.length === 0;
  const isInitialSandboxUnavailable =
    initialValues?.sandboxConfigId != null &&
    !sandboxConfigs.some(
      (config) =>
        config.id === initialValues.sandboxConfigId &&
        config.language === initialValues.language
    );

  const [createEvaluator, isCreating] =
    useMutation<CreateProjectCodeEvaluatorDialogContentMutation>(graphql`
      mutation CreateProjectCodeEvaluatorDialogContentMutation(
        $input: CreateProjectCodeEvaluatorInput!
      ) {
        createProjectCodeEvaluator(input: $input) {
          evaluator {
            id
            name
            evaluationTarget
            filterCondition
            samplingRate
            enabled
            tracingEnabled
            evaluator {
              kind
            }
          }
        }
      }
    `);

  const clearValidationMessage = () => setValidationMessage(undefined);

  /** Validates and creates the evaluator; the Create button and PXI share it. */
  const submit = async (): Promise<EvaluatorSubmitResult> => {
    setError(undefined);
    const refusal = await getProjectEvaluatorSubmitRefusal({
      gate: gateInput,
      store,
    });
    if (refusal) {
      return refusal;
    }
    const state = store.getState();
    // Lets the name field show its own empty error beside the message below.
    void state.validateAll();
    const name = state.evaluator.globalName.trim();
    const outputConfigErrors = getOutputConfigValidationErrors(
      state.outputConfigs
    );
    const nextValidationMessage = !name
      ? "Evaluator name is required."
      : sourceCode.trim().length === 0
        ? "Source code is required."
        : selectedSandboxConfigId == null
          ? "Please select a sandbox configuration."
          : outputConfigErrors.length
            ? outputConfigErrors.join("\n")
            : undefined;
    if (nextValidationMessage || selectedSandboxConfigId == null) {
      const message =
        nextValidationMessage ?? "Please select a sandbox configuration.";
      setValidationMessage(message);
      return { ok: false, error: message };
    }
    setValidationMessage(undefined);
    try {
      const response = await commitAsync(createEvaluator, {
        input: {
          projectId,
          name,
          sourceCode,
          language,
          sandboxConfigId: selectedSandboxConfigId,
          evaluatorInputMapping: state.evaluator.inputMapping,
          inputSchema: buildInputSchemaInput({
            variables,
            inputDescriptions: state.evaluator.inputDescriptions,
          }),
          samplingRate: scope.samplingRate,
          evaluationTarget: scope.targetType,
          description: state.evaluator.description.trim() || null,
          outputConfigs: buildOutputConfigsInput(state.outputConfigs),
          // A null per-project mapping inherits the evaluator's own mapping.
          inputMapping: null,
          filterCondition: scope.filterCondition,
          ...toEvaluationDelayInput(scope),
          tracingEnabled: scope.tracingEnabled,
          enabled: true,
        },
      });
      await refetchProjectEvaluators({
        environment,
        projectId,
        filter,
        timeRange,
      });
      onSuccess();
      const { evaluator } = response.createProjectCodeEvaluator;
      return {
        ok: true,
        acceptedBy: "user",
        evaluator: { id: evaluator.id, name: evaluator.name },
      };
    } catch (submissionError) {
      const message = getMutationErrorMessage(submissionError);
      setError(message);
      return { ok: false, error: message };
    }
  };

  useProjectCodeEvaluatorDraftRegistration({
    mode: "create",
    evaluatorNodeId: null,
    fields: { language, sourceCode, sandboxConfigId: selectedSandboxConfigId },
    setSourceCode,
    setLanguage,
    setSandboxConfigId,
    sandboxConfigs,
    submit,
  });

  return (
    <EvaluatorFormDialogContent
      title={title}
      submitLabel="Create"
      onSubmit={() => void submit()}
      isSubmitting={isCreating}
      isSubmitDisabled={gate.isSubmitDisabled}
      submitHint={gate.submitHint}
      error={error}
      errorTitle="Failed to create evaluator"
      banner={
        <>
          {hasNoSandboxConfigs ? (
            <Alert
              variant="warning"
              banner
              extra={
                <LinkButton size="S" to="/settings/sandboxes">
                  Configure a sandbox
                </LinkButton>
              }
            >
              No sandboxes configured. Configure a sandbox before creating,
              testing, or executing a code evaluator.
            </Alert>
          ) : null}
          {isInitialSandboxUnavailable &&
          selectedSandboxConfigId == null &&
          !hasNoSandboxConfigs ? (
            <Alert variant="warning" banner>
              The original evaluator&apos;s sandbox is unavailable. Select a
              sandbox before creating this evaluator.
            </Alert>
          ) : null}
          {validationMessage ? (
            <Alert
              variant="danger"
              title="Invalid code evaluator configuration"
            >
              {validationMessage}
            </Alert>
          ) : null}
        </>
      }
      renderInputVariables={(form) => (
        <CodeEvaluatorInputVariablesProvider variables={variables}>
          {form}
        </CodeEvaluatorInputVariablesProvider>
      )}
      left={
        <ProjectCodeEvaluatorFormSections
          projectId={projectId}
          scope={scope}
          onScopeChange={onScopeChange}
          onFilterValidityChange={filterValidity.onFilterValidityChange}
          onFieldChange={clearValidationMessage}
          codeDefinition={
            <CodeAuthoringFields
              language={language}
              onLanguageChange={setLanguage}
              sandboxConfigs={sandboxConfigs}
              selectedSandboxConfigId={selectedSandboxConfigId}
              onSandboxChange={setSandboxConfigId}
              sourceCode={sourceCode}
              onSourceCodeChange={setSourceCode}
              onFieldChange={clearValidationMessage}
              resetSource={
                initialValues
                  ? {
                      language: initialValues.language,
                      sourceCode: initialValues.sourceCode,
                      kind: "copied",
                    }
                  : null
              }
            />
          }
        />
      }
      leftDock={
        <EvaluatorRecordInputMappingDock
          recordKind={toEvaluatorRecordKind(scope.targetType)}
          requiredVariables={requiredVariables}
          evaluatorKind="code"
        />
      }
      right={
        <ProjectEvaluatorScopePanel
          projectId={projectId}
          scope={scope}
          inlineCode={{
            language,
            sourceCode,
            sandboxConfigId: selectedSandboxConfigId,
          }}
          requiredVariables={requiredVariables}
        />
      }
    />
  );
};
