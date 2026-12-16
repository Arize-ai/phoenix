import { css } from "@emotion/react";
import type { RefObject } from "react";
import { Suspense, useEffect, useRef, useState } from "react";
import type { Key } from "react-aria-components";
import { graphql, useLazyLoadQuery } from "react-relay";

import {
  Button,
  Flex,
  Icon,
  Icons,
  Label,
  ListBox,
  Loading,
  Popover,
  Select,
  SelectChevronUpDownIcon,
  SelectItem,
  SelectValue,
  Tab,
  TabList,
  TabPanel,
  Tabs,
  Text,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
  View,
} from "@phoenix/components";
import { AlphabeticIndexIcon } from "@phoenix/components/AlphabeticIndexIcon";
import { Truncate } from "@phoenix/components/core/utility/Truncate";
import { getDefaultCodeEvaluatorSource } from "@phoenix/components/evaluators/codeEvaluatorDefaults";
import {
  CodeEvaluatorLanguageField,
  CodeEvaluatorSandboxField,
  mapSandboxConfigOptions,
} from "@phoenix/components/evaluators/CodeEvaluatorLanguageSandboxFields";
import { CodeEvaluatorSourceEditor } from "@phoenix/components/evaluators/CodeEvaluatorSourceEditor";
import { extractCodeEvaluatorVariables } from "@phoenix/components/evaluators/codeEvaluatorUtils";
import { EvaluatorInputMapping } from "@phoenix/components/evaluators/EvaluatorInputMapping";
import { CodeEvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/CodeEvaluatorInputVariablesProvider";
import { LLMEvaluatorInputVariablesProvider } from "@phoenix/components/evaluators/EvaluatorInputVariablesContext/LLMEvaluatorInputVariablesProvider";
import { EvaluatorNameInput } from "@phoenix/components/evaluators/EvaluatorNameInput";
import { PlaygroundInstanceModelControls } from "@phoenix/components/playground/model/PlaygroundInstanceModelControls";
import {
  AddMessageButton,
  ChatTemplateFooter,
  ChatTemplateMessages,
} from "@phoenix/components/playground/template";
import { TemplateEvaluatorContextProvider } from "@phoenix/components/templateEditor/TemplateEvaluatorContext";
import {
  useEvaluatorStore,
  useEvaluatorStoreInstance,
  EvaluatorStoreProvider,
} from "@phoenix/contexts/EvaluatorContext";
import {
  usePlaygroundContext,
  usePlaygroundStore,
} from "@phoenix/contexts/PlaygroundContext";
import { PlaygroundInstanceDeleteButton } from "@phoenix/pages/playground/PlaygroundInstanceDeleteButton";
import { TaskMenu } from "@phoenix/pages/playground/TaskMenu";
import type {
  PlaygroundEvaluatorTask,
  PlaygroundEvaluatorTaskCode,
  PlaygroundEvaluatorTaskKind,
} from "@phoenix/store/playground";
import { getPlaygroundEvaluatorTask } from "@phoenix/store/playground";
import { selectPlaygroundInstance } from "@phoenix/store/playground/selectors";
import { extractPathsFromDatasetExamples } from "@phoenix/utils/objectUtils";

import type { EvaluatorTaskEditorQuery } from "./__generated__/EvaluatorTaskEditorQuery.graphql";
import { createEvaluatorTaskAgentHost } from "./evaluatorTaskAgent";
import { useEvaluatorTaskAgentRegistry } from "./EvaluatorTaskAgentContext";
import { EvaluatorTaskMappingSource } from "./EvaluatorTaskMappingSource";
import { EvaluatorTaskOutput } from "./EvaluatorTaskOutput";
import type { EvaluatorTaskSaveApi } from "./EvaluatorTaskSaveButton";
import { EvaluatorTaskSaveButton } from "./EvaluatorTaskSaveButton";
import {
  buildEvaluatorTaskFromStore,
  createEvaluatorTaskStoreState,
  buildEvaluatorTaskDefinition,
  getEvaluatorTaskContentKey,
} from "./evaluatorTaskSnapshot";
import {
  getDefaultSandboxConfigId,
  getEvaluatorTaskValidationError,
} from "./evaluatorTaskValidation";

type SandboxConfigs = ReturnType<typeof mapSandboxConfigOptions>;

/** One example as the template path extractor reads it. */
type PathSample = Parameters<typeof extractPathsFromDatasetExamples>[0][number];

const EMPTY_SANDBOX_CONFIGS: SandboxConfigs = [];

/**
 * Why a draft of the task cannot run or be saved yet, or null. The judge
 * prompt is checked by building its payload from the instance.
 */
function getTaskValidationError({
  evaluator,
  sandboxConfigs,
  playgroundStore,
  instanceId,
  datasetId,
}: {
  evaluator: PlaygroundEvaluatorTask;
  sandboxConfigs: SandboxConfigs;
  playgroundStore: ReturnType<typeof usePlaygroundStore>;
  instanceId: number;
  datasetId: string | null;
}): string | null {
  return getEvaluatorTaskValidationError({
    evaluator,
    sandboxConfigs,
    buildPreview: () =>
      buildEvaluatorTaskDefinition({
        evaluator,
        name: evaluator.name.trim() || "evaluator",
        playgroundStore,
        instanceId,
        datasetId,
      }),
  });
}

/**
 * The editor for an evaluator task. The shared evaluator components read
 * an evaluator store, so each task mounts its own, seeded from the task on
 * the instance; every change is mirrored back onto the instance, which
 * stays the source for runs, the URL and PXI.
 */
export function EvaluatorTaskEditor({
  instanceId,
  datasetId,
  splitIds,
}: {
  instanceId: number;
  datasetId: string | null;
  splitIds?: string[];
}) {
  const evaluator = usePlaygroundContext((state) =>
    getPlaygroundEvaluatorTask(selectPlaygroundInstance(instanceId)(state))
  );

  if (!evaluator) {
    throw new Error(`Playground instance ${instanceId} is not an evaluator`);
  }

  return (
    <EvaluatorStoreProvider
      initialState={createEvaluatorTaskStoreState(evaluator)}
    >
      {evaluator.kind === "CODE" ? (
        <CodeEvaluatorTaskEditor
          instanceId={instanceId}
          datasetId={datasetId}
          splitIds={splitIds}
        />
      ) : (
        <EvaluatorTaskEditorContent
          instanceId={instanceId}
          datasetId={datasetId}
          splitIds={splitIds}
          kind="LLM"
          sandboxConfigs={EMPTY_SANDBOX_CONFIGS}
        />
      )}
    </EvaluatorStoreProvider>
  );
}

function CodeEvaluatorTaskEditor({
  instanceId,
  datasetId,
  splitIds,
}: {
  instanceId: number;
  datasetId: string | null;
  splitIds?: string[];
}) {
  const data = useLazyLoadQuery<EvaluatorTaskEditorQuery>(
    graphql`
      query EvaluatorTaskEditorQuery {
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

  return (
    <EvaluatorTaskEditorContent
      instanceId={instanceId}
      datasetId={datasetId}
      splitIds={splitIds}
      kind="CODE"
      sandboxConfigs={sandboxConfigs}
    />
  );
}

const FALLBACK_CODE: PlaygroundEvaluatorTaskCode = {
  language: "PYTHON",
  sourceCode: "",
  sandboxConfigId: null,
};

/** Minimum pane width (px) to show the side-by-side Config inspector drawer. */
const SPLIT_INSPECTOR_MIN_WIDTH = 860;

function useIsWideEnough({
  ref,
  minWidth,
}: {
  ref: RefObject<HTMLDivElement | null>;
  minWidth: number;
}): boolean {
  const [isWideEnough, setIsWideEnough] = useState(false);

  useEffect(() => {
    const element = ref.current;
    if (!element) {
      return undefined;
    }

    const update = (width: number) => {
      setIsWideEnough(width >= minWidth);
    };

    update(element.getBoundingClientRect().width);

    if (typeof ResizeObserver === "undefined") {
      return undefined;
    }

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0];
      if (entry) {
        update(entry.contentRect.width);
      }
    });
    observer.observe(element);
    return () => observer.disconnect();
  }, [ref, minWidth]);

  return isWideEnough;
}

function EvaluatorTaskEditorContent({
  instanceId,
  datasetId,
  splitIds,
  kind,
  sandboxConfigs,
}: {
  instanceId: number;
  datasetId: string | null;
  splitIds?: string[];
  kind: PlaygroundEvaluatorTaskKind;
  sandboxConfigs: SandboxConfigs;
}) {
  const playgroundStore = usePlaygroundStore();
  const store = useEvaluatorStoreInstance();

  const evaluator = usePlaygroundContext((state) =>
    getPlaygroundEvaluatorTask(selectPlaygroundInstance(instanceId)(state))
  );

  const index = usePlaygroundContext((state) =>
    state.instances.findIndex((instance) => instance.id === instanceId)
  );

  const hasSiblings = usePlaygroundContext(
    (state) => state.instances.length > 1
  );

  const isDirty = usePlaygroundContext(
    (state) => !!state.dirtyInstances[instanceId]
  );

  if (!evaluator) {
    throw new Error(`Playground instance ${instanceId} is not an evaluator`);
  }

  // The code fields live beside the evaluator store; a fresh draft takes the
  // first sandbox that fits its language so it is runnable without a pick.
  const [code, setCode] = useState<PlaygroundEvaluatorTaskCode>(() => {
    const initial = evaluator.code ?? FALLBACK_CODE;

    return kind === "CODE"
      ? {
          ...initial,
          sandboxConfigId: getDefaultSandboxConfigId({
            sandboxConfigs,
            language: initial.language,
            preferredId: initial.sandboxConfigId,
          }),
        }
      : initial;
  });

  const containerRef = useRef<HTMLDivElement | null>(null);
  const canSplitInspector = useIsWideEnough({
    ref: containerRef,
    minWidth: SPLIT_INSPECTOR_MIN_WIDTH,
  });
  const [isInspectorOpen, setIsInspectorOpen] = useState(true);
  const [selectedTab, setSelectedTab] = useState<Key>("editor");
  const [inspectorTab, setInspectorTab] = useState<Key>("mapping");
  const [selectedOutput, setSelectedOutput] = useState("");
  const [validationError, setValidationError] = useState<string | null>(null);

  // The sandbox the task was loaded with; a save rebinds only on change.
  const [loadedSandboxConfigId, setLoadedSandboxConfigId] = useState(
    evaluator.code?.sandboxConfigId ?? null
  );

  // The code of the saved evaluator the task stands for, which Reset
  // restores; a draft has none, so Reset gives it the default.
  const [savedCode, setSavedCode] = useState(() =>
    evaluator.source.evaluatorId != null ? (evaluator.code ?? null) : null
  );

  // The mount's mirror only fills in defaults (the sandbox above); it is not
  // an edit, so it leaves the dirty flag alone.
  const isFirstPublish = useRef(true);

  // PXI: the Save button owns the save target and the write, and hands them
  // over once its query resolves; the task's adapter registers only then.
  const registry = useEvaluatorTaskAgentRegistry();
  const [saveApi, setSaveApi] = useState<EvaluatorTaskSaveApi | null>(null);
  // The adapter reads the editor's latest state through this ref, so it is
  // created and registered once instead of on every render.
  const agentState = useRef({ code, sandboxConfigs, datasetId });
  useEffect(() => {
    agentState.current = { code, sandboxConfigs, datasetId };
  });
  useEffect(() => {
    if (!saveApi) {
      return undefined;
    }

    const host = createEvaluatorTaskAgentHost({
      instanceId,
      store,
      playgroundStore,
      getCode: () => (kind === "CODE" ? agentState.current.code : null),
      setCode,
      getSandboxConfigs: () => agentState.current.sandboxConfigs,
      getDatasetId: () => agentState.current.datasetId,
      getValidationError: (task) =>
        getTaskValidationError({
          evaluator: task,
          sandboxConfigs: agentState.current.sandboxConfigs,
          playgroundStore,
          instanceId,
          datasetId: agentState.current.datasetId,
        }),
      getSaveTarget: saveApi.getSaveTarget,
      save: saveApi.save,
    });

    return registry.register(instanceId, host);
  }, [registry, instanceId, kind, store, playgroundStore, saveApi]);

  useEffect(() => {
    function publish() {
      const current = getPlaygroundEvaluatorTask(
        selectPlaygroundInstance(instanceId)(playgroundStore.getState())
      );

      if (!current) {
        return;
      }

      const next = buildEvaluatorTaskFromStore({
        state: store.getState(),
        code: kind === "CODE" ? code : null,
        current,
      });

      setValidationError(
        getTaskValidationError({
          evaluator: next,
          sandboxConfigs,
          playgroundStore,
          instanceId,
          datasetId,
        })
      );

      if (
        getEvaluatorTaskContentKey(next) !== getEvaluatorTaskContentKey(current)
      ) {
        playgroundStore.getState().updateInstance({
          instanceId,
          patch: { task: { type: "evaluator", evaluator: next } },
          dirty: isFirstPublish.current ? null : true,
        });
      }

      isFirstPublish.current = false;
    }

    publish();

    const unsubscribeEvaluator = store.subscribe((current, previous) => {
      if (
        current.evaluator !== previous.evaluator ||
        current.outputConfigs !== previous.outputConfigs
      ) {
        publish();
      }
    });

    // The judge prompt is the instance's template and model; its validity
    // changes with them.
    const unsubscribePlayground =
      kind === "LLM"
        ? playgroundStore.subscribe((current, previous) => {
            if (
              current.instances !== previous.instances ||
              current.allInstanceMessages !== previous.allInstanceMessages ||
              current.templateFormat !== previous.templateFormat
            ) {
              publish();
            }
          })
        : undefined;

    return () => {
      unsubscribeEvaluator();
      unsubscribePlayground?.();
    };
  }, [
    store,
    playgroundStore,
    instanceId,
    kind,
    code,
    sandboxConfigs,
    datasetId,
  ]);

  const outputNames = evaluator.outputConfigs.map((config) => config.name);

  const selectedOutputName = outputNames.includes(selectedOutput)
    ? selectedOutput
    : (outputNames[0] ?? "");

  const status = getEvaluatorTaskStatus({ evaluator, isDirty });

  const handleNameRequired = () => {
    if (canSplitInspector) {
      setIsInspectorOpen(true);
      setInspectorTab("output");
    } else {
      setSelectedTab("output");
    }
  };

  const primaryEditor = (
    <Flex direction="column" gap="size-200">
      <EvaluatorTaskNameField />
      {kind === "LLM" ? (
        <JudgePromptEditor instanceId={instanceId} />
      ) : (
        <CodeEditor
          code={code}
          savedCode={savedCode}
          onChange={setCode}
          sandboxConfigs={sandboxConfigs}
          // A saved code evaluator keeps its language; only a draft may
          // switch.
          isLanguageLocked={evaluator.source.evaluatorId != null}
        />
      )}
    </Flex>
  );

  const mappingPanel = <EvaluatorInputMappingPanel />;

  const outputPanel = (
    <EvaluatorOutputConfigPanel
      outputNames={outputNames}
      selectedOutputName={selectedOutputName}
      onSelectOutput={setSelectedOutput}
    />
  );

  const content = (
    <div ref={containerRef} css={editorContainerCSS}>
      <Flex direction="column" gap="size-100">
        <Flex
          direction="row"
          justifyContent="space-between"
          alignItems="center"
          gap="size-100"
          wrap="wrap"
        >
          <Flex
            direction="row"
            gap="size-100"
            alignItems="center"
            minWidth={0}
            flex="1 1 auto"
            css={css`
              overflow: hidden;
            `}
          >
            <View flex="none">
              <AlphabeticIndexIcon index={index} />
            </View>
            <TaskMenu instanceId={instanceId} />
            <Suspense
              fallback={
                <Button
                  size="S"
                  isDisabled
                  leadingVisual={<Icon svg={<Icons.Save />} />}
                >
                  Save
                </Button>
              }
            >
              <EvaluatorTaskSaveButton
                instanceId={instanceId}
                datasetId={datasetId}
                code={code}
                loadedSandboxConfigId={loadedSandboxConfigId}
                validationError={validationError}
                onNameRequired={handleNameRequired}
                onSaved={(saved) => {
                  setLoadedSandboxConfigId(saved.sandboxConfigId);
                  setSavedCode(saved);
                }}
                onSaveApiChange={setSaveApi}
              />
            </Suspense>
            {validationError ? (
              <Flex
                direction="row"
                gap="size-50"
                alignItems="center"
                minWidth={0}
                css={validationCSS}
              >
                <Icon svg={<Icons.AlertTriangle />} />
                <Truncate maxWidth="100%">
                  <Text size="S" color="inherit">
                    {validationError}
                  </Text>
                </Truncate>
              </Flex>
            ) : status ? (
              <Text size="S" color="text-500">
                {status}
              </Text>
            ) : null}
          </Flex>
          <Flex direction="row" gap="size-100" alignItems="center" flex="none">
            {kind === "LLM" ? (
              <PlaygroundInstanceModelControls
                instanceId={instanceId}
                routing="configured"
              />
            ) : null}
            {canSplitInspector ? (
              <TooltipTrigger delay={350}>
                <Button
                  size="S"
                  variant={isInspectorOpen ? "default" : "quiet"}
                  leadingVisual={<Icon svg={<Icons.SidebarAttachRight />} />}
                  aria-pressed={isInspectorOpen}
                  onPress={() => setIsInspectorOpen((prev) => !prev)}
                >
                  Config
                </Button>
                <Tooltip>
                  <TooltipArrow />
                  {isInspectorOpen
                    ? "Hide input mapping & output schema"
                    : "Show input mapping & output schema"}
                </Tooltip>
              </TooltipTrigger>
            ) : null}
            {hasSiblings ? (
              <PlaygroundInstanceDeleteButton instanceId={instanceId} />
            ) : null}
          </Flex>
        </Flex>
        {/* Renders nothing; it keeps the mapping sample on the dataset's first
            example, and suspends on its own so the editor stays put. */}
        <Suspense fallback={null}>
          <EvaluatorTaskMappingSource
            datasetId={datasetId}
            splitIds={splitIds}
          />
        </Suspense>
        {canSplitInspector ? (
          <div css={splitBodyCSS}>
            <div css={splitPrimaryCSS}>{primaryEditor}</div>
            {isInspectorOpen ? (
              <aside
                css={splitInspectorCSS}
                aria-label="Evaluator configuration"
              >
                <Tabs
                  css={taskTabsCSS}
                  selectedKey={inspectorTab}
                  onSelectionChange={setInspectorTab}
                >
                  <TabList>
                    <Tab id="mapping">Input mapping</Tab>
                    <Tab id="output">Output schema</Tab>
                  </TabList>
                  <TabPanel id="mapping" css={taskTabPanelCSS}>
                    {mappingPanel}
                  </TabPanel>
                  <TabPanel id="output" css={taskTabPanelCSS}>
                    {outputPanel}
                  </TabPanel>
                </Tabs>
              </aside>
            ) : null}
          </div>
        ) : (
          <Tabs
            css={taskTabsCSS}
            selectedKey={selectedTab}
            onSelectionChange={(key) => {
              setSelectedTab(key);
              if (key === "mapping" || key === "output") {
                setInspectorTab(key);
              }
            }}
          >
            <TabList>
              <Tab id="editor">{kind === "CODE" ? "Code" : "Prompt"}</Tab>
              <Tab id="mapping">Input mapping</Tab>
              <Tab id="output">Output schema</Tab>
            </TabList>
            <TabPanel id="editor" css={taskTabPanelCSS}>
              {primaryEditor}
            </TabPanel>
            <TabPanel id="mapping" css={taskTabPanelCSS}>
              {mappingPanel}
            </TabPanel>
            <TabPanel id="output" css={taskTabPanelCSS}>
              {outputPanel}
            </TabPanel>
          </Tabs>
        )}
      </Flex>
    </div>
  );

  return kind === "LLM" ? (
    <LLMEvaluatorInputVariablesProvider instanceId={instanceId}>
      {content}
    </LLMEvaluatorInputVariablesProvider>
  ) : (
    <CodeEvaluatorInputVariablesProvider
      variables={extractCodeEvaluatorVariables(code)}
    >
      {content}
    </CodeEvaluatorInputVariablesProvider>
  );
}

function EvaluatorInputMappingPanel() {
  return (
    <Flex direction="column" gap="size-100">
      <Text color="text-500" size="S">
        Map the evaluator&apos;s variables to fields of the dataset example.
        Variables left blank are matched to fields of the same name.
      </Text>
      <View
        borderRadius="medium"
        borderWidth="thin"
        borderColor="default"
        padding="size-200"
      >
        <EvaluatorInputMapping />
      </View>
    </Flex>
  );
}

function EvaluatorOutputConfigPanel({
  outputNames,
  selectedOutputName,
  onSelectOutput,
}: {
  outputNames: string[];
  selectedOutputName: string;
  onSelectOutput: (name: string) => void;
}) {
  return (
    <Flex direction="column" gap="size-200">
      {outputNames.length > 1 ? (
        <Select
          aria-label="Output"
          value={selectedOutputName || null}
          onChange={(key) => {
            if (key != null) onSelectOutput(String(key));
          }}
        >
          <Label>Output</Label>
          <Button>
            <SelectValue />
            <SelectChevronUpDownIcon />
          </Button>
          <Popover>
            <ListBox>
              {outputNames.map((name) => (
                <SelectItem key={name} id={name}>
                  {name}
                </SelectItem>
              ))}
            </ListBox>
          </Popover>
        </Select>
      ) : null}
      <EvaluatorTaskOutput name={selectedOutputName} />
    </Flex>
  );
}

/** The judge prompt: the instance's own chat template, without prompt tools. */
function JudgePromptEditor({ instanceId }: { instanceId: number }) {
  const source = useEvaluatorStore(
    (state) => state.evaluatorMappingSource.source
  );

  const sample: PathSample = {
    input: source.input,
    taskOutput: source.output,
    metadata: "metadata" in source ? source.metadata : {},
  };

  if ("reference" in source) {
    sample.reference = source.reference;
  }

  const availablePaths = extractPathsFromDatasetExamples([sample], null);

  return (
    <TemplateEvaluatorContextProvider value={null}>
      <Suspense fallback={<Loading size="S" />}>
        <ChatTemplateMessages
          playgroundInstanceId={instanceId}
          availablePaths={availablePaths}
        />
        <ChatTemplateFooter>
          <AddMessageButton instanceId={instanceId} />
        </ChatTemplateFooter>
      </Suspense>
    </TemplateEvaluatorContextProvider>
  );
}

function CodeEditor({
  code,
  savedCode,
  onChange,
  sandboxConfigs,
  isLanguageLocked,
}: {
  code: PlaygroundEvaluatorTaskCode;
  savedCode: PlaygroundEvaluatorTaskCode | null;
  onChange: (code: PlaygroundEvaluatorTaskCode) => void;
  sandboxConfigs: SandboxConfigs;
  isLanguageLocked: boolean;
}) {
  return (
    <Flex direction="column" gap="size-200">
      <Flex direction="row" gap="size-100" alignItems="center">
        <CodeEvaluatorLanguageField
          hideLabel
          isDisabled={isLanguageLocked}
          language={code.language}
          onChange={(language) =>
            onChange({
              language,
              sandboxConfigId: getDefaultSandboxConfigId({
                sandboxConfigs,
                language,
              }),
              sourceCode: getDefaultCodeEvaluatorSource(language, "dataset"),
            })
          }
        />
        <CodeEvaluatorSandboxField
          hideLabel
          sandboxConfigs={sandboxConfigs}
          language={code.language}
          selectedSandboxConfigId={code.sandboxConfigId}
          onSelectionChange={(sandboxConfigId) =>
            onChange({ ...code, sandboxConfigId })
          }
        />
      </Flex>
      <CodeEvaluatorSourceEditor
        hideDescription
        language={code.language}
        sourceCode={code.sourceCode}
        resetSource={
          savedCode
            ? {
                language: savedCode.language,
                sourceCode: savedCode.sourceCode,
                kind: "saved",
              }
            : null
        }
        onChange={(sourceCode) => onChange({ ...code, sourceCode })}
      />
    </Flex>
  );
}

function EvaluatorTaskNameField() {
  return (
    <EvaluatorNameInput
      aria-label="Evaluator name"
      autoFocus={false}
      placeholder="e.g. correctness"
      description="Annotations from this evaluator are stored under this name."
    />
  );
}

/**
 * A clean, never-saved draft says nothing; only a change worth saving, or a
 * successful save, earns a status.
 */
function getEvaluatorTaskStatus({
  evaluator,
  isDirty,
}: {
  evaluator: PlaygroundEvaluatorTask;
  isDirty: boolean;
}): string | null {
  if (isDirty) return "Unsaved changes";

  return evaluator.savedContentKey != null ? "Saved" : null;
}

// Warning-toned inline notice; the icon and text share the color.
const validationCSS = css`
  color: var(--global-color-warning);
`;

// The task already sits inside the panel's inset, so the first tab label lines
// up with the task's left edge (the index icon above it) rather than adding the
// tab's own padding on top of that inset.
const taskTabsCSS = css`
  > .react-aria-TabList {
    flex-shrink: 0;
  }

  .react-aria-Tab:first-of-type {
    padding-inline-start: 0;
  }
`;

// The same breathing room below the tab bar as the header has above it.
const taskTabPanelCSS = css`
  padding-top: var(--global-dimension-size-100);
`;

const editorContainerCSS = css`
  width: 100%;
  min-width: 0;
`;

const splitBodyCSS = css`
  display: flex;
  flex-direction: row;
  align-items: flex-start;
  gap: var(--global-dimension-size-200);
  padding-top: var(--global-dimension-size-100);
  min-width: 0;
`;

const splitPrimaryCSS = css`
  flex: 1 1 0;
  min-width: 0;
`;

const splitInspectorCSS = css`
  flex: 0 0 clamp(320px, 34%, 440px);
  min-width: 0;
  border-left: 1px solid var(--global-border-color-default);
  padding-left: var(--global-dimension-size-200);
  position: sticky;
  top: 0;
`;
