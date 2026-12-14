import { css } from "@emotion/react";
import type { ReactNode } from "react";
import { Suspense, useDeferredValue, useState } from "react";
import { useFilter } from "react-aria-components";

import {
  Alert,
  Button,
  Dialog,
  Flex,
  Heading,
  Icon,
  Icons,
  Input,
  Loading,
  Modal,
  ModalOverlay,
  SearchField,
  SegmentedControl,
  SegmentedControlItem,
  Text,
  View,
} from "@phoenix/components";
import {
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@phoenix/components/core/dialog";
import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { NUM_MAX_PLAYGROUND_INSTANCES } from "@phoenix/pages/playground/constants";
import {
  getTaskMenuLabel,
  TASK_MENU_LOCK_NOTE,
} from "@phoenix/pages/playground/TaskMenu/taskMenuItems";
import { useTaskMenuOptions } from "@phoenix/pages/playground/TaskMenu/useTaskMenuOptions";
import type {
  PlaygroundInstanceSource,
  PlaygroundMode,
  PlaygroundNormalizedInstance,
  PlaygroundTaskType,
} from "@phoenix/store/playground";
import {
  getPlaygroundMode,
  isPlaygroundModeLocked,
  PLAYGROUND_MODE_BY_TASK_TYPE,
} from "@phoenix/store/playground";
import { assertUnreachable } from "@phoenix/typeUtils";

type LauncherTemplateOption = {
  id: string;
  title: string;
  description: string;
  taskType: PlaygroundTaskType;
  icon: ReactNode;
  source: PlaygroundInstanceSource;
};

const LAUNCHER_OPTIONS: readonly LauncherTemplateOption[] = [
  {
    id: "new:prompt",
    title: "LLM Prompt",
    description: "Chat completion template with tools and structured output.",
    taskType: "prompt",
    icon: <Icons.MessagesSquare />,
    source: { type: "new", taskType: "prompt" },
  },
  {
    id: "new:decision",
    title: "Decision Model",
    description: "Probabilistic predicates, choices, and scored scales.",
    taskType: "decision",
    icon: <Icons.Split />,
    source: { type: "new", taskType: "decision" },
  },
  {
    id: "new:LLM",
    title: "LLM Evaluator",
    description: "LLM-as-a-judge rubric scored over dataset examples.",
    taskType: "evaluator",
    icon: <Icons.Sparkles />,
    source: { type: "new", taskType: "evaluator", evaluatorKind: "LLM" },
  },
  {
    id: "new:CODE",
    title: "Code Evaluator",
    description: "Deterministic Python or TypeScript evaluator over a dataset.",
    taskType: "evaluator",
    icon: <Icons.Code />,
    source: { type: "new", taskType: "evaluator", evaluatorKind: "CODE" },
  },
];

function getFriendlyInstanceName(
  instance: PlaygroundNormalizedInstance
): string {
  const label = getTaskMenuLabel(instance);
  if (label) {
    return label;
  }
  switch (instance.task.type) {
    case "decision":
      return "Decision A";
    case "evaluator":
      return "Evaluator A";
    case "prompt":
      return "Prompt A";
    default:
      return assertUnreachable(instance.task);
  }
}

function getLauncherSubtitle({
  numInstances,
  currentMode,
}: {
  numInstances: number;
  currentMode: PlaygroundMode;
}): string {
  if (numInstances === 0) {
    return "Choose what to build or open a saved prompt, decision, or evaluator.";
  }
  if (currentMode === "evaluator") {
    return "Add another evaluator to compare, or switch to a prompt/decision workspace.";
  }
  return "Add another prompt or decision to compare, or switch to an evaluator workspace.";
}

function getOtherModeExplanation({
  currentMode,
  isModeLocked,
  loneInstanceLabel,
}: {
  currentMode: PlaygroundMode;
  isModeLocked: boolean;
  loneInstanceLabel: string;
}): string {
  if (isModeLocked) {
    return TASK_MENU_LOCK_NOTE;
  }
  if (currentMode === "task") {
    return `Evaluators run in their own workspace and can't be open alongside prompts or decisions. Opening one will replace ${loneInstanceLabel}.`;
  }
  return `Prompts and decisions run in their own workspace and can't be open alongside evaluators. Opening one will replace ${loneInstanceLabel}.`;
}

type PendingModeSwitch = {
  source: PlaygroundInstanceSource;
  targetLabel: string;
  targetMode: PlaygroundMode;
  replaceInstanceId: number;
};

type PlaygroundNewTaskLauncherProps = {
  onSelectSource: (params: {
    source: PlaygroundInstanceSource;
    replaceExistingInstanceId?: number;
  }) => void;
};

/**
 * IDE-style "new file" empty state rendered inside a newly opened launcher tab.
 * Separates additive task options from mode-switching options and always asks
 * before closing an existing pane to switch workspace modes.
 */
export function PlaygroundNewTaskLauncher({
  onSelectSource,
}: PlaygroundNewTaskLauncherProps) {
  const instances = usePlaygroundContext((state) => state.instances);
  const dirtyInstances = usePlaygroundContext((state) => state.dirtyInstances);
  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );

  const numInstances = instances.length;
  const currentMode: PlaygroundMode = getPlaygroundMode(instances);
  const isModeLocked = isPlaygroundModeLocked(instances);
  const isAtCapacity = numInstances >= NUM_MAX_PLAYGROUND_INSTANCES;
  const loneInstance = numInstances === 1 ? instances[0] : null;
  const isLoneInstanceDirty =
    loneInstance != null && dirtyInstances[loneInstance.id] === true;
  const loneInstanceLabel = loneInstance
    ? getFriendlyInstanceName(loneInstance)
    : "your current task";

  const [pendingSwitch, setPendingSwitch] = useState<PendingModeSwitch | null>(
    null
  );

  const handleChooseSource = ({
    source,
    taskType,
    targetLabel,
  }: {
    source: PlaygroundInstanceSource;
    taskType: PlaygroundTaskType;
    targetLabel: string;
  }) => {
    if (isRunning) {
      return;
    }
    const targetMode = PLAYGROUND_MODE_BY_TASK_TYPE[taskType];
    if (numInstances === 0) {
      onSelectSource({ source });
      return;
    }
    if (targetMode === currentMode) {
      if (isAtCapacity) {
        return;
      }
      onSelectSource({ source });
      return;
    }
    // Never silently close an existing pane when the user opened a "new pane"
    // launcher; explain the mode boundary and confirm first.
    if (loneInstance != null) {
      setPendingSwitch({
        source,
        targetLabel,
        targetMode,
        replaceInstanceId: loneInstance.id,
      });
    }
  };

  const canDuplicate = numInstances > 0 && !isAtCapacity && !isRunning;

  const compatibleOptions =
    numInstances === 0
      ? LAUNCHER_OPTIONS
      : LAUNCHER_OPTIONS.filter(
          (option) =>
            PLAYGROUND_MODE_BY_TASK_TYPE[option.taskType] === currentMode
        );
  const otherModeOptions =
    numInstances === 0
      ? []
      : LAUNCHER_OPTIONS.filter(
          (option) =>
            PLAYGROUND_MODE_BY_TASK_TYPE[option.taskType] !== currentMode
        );

  const subtitle = getLauncherSubtitle({ numInstances, currentMode });
  const otherModeExplanation = getOtherModeExplanation({
    currentMode,
    isModeLocked,
    loneInstanceLabel,
  });

  return (
    <div css={launcherRootCSS}>
      <div css={launcherInnerCSS}>
        <Flex direction="column" gap="size-100">
          <Flex
            direction="row"
            justifyContent="space-between"
            alignItems="center"
            gap="size-100"
            wrap="wrap"
          >
            <div>
              <Heading level={3} weight="heavy">
                New playground pane
              </Heading>
              <Text color="text-700" size="S">
                {subtitle}
              </Text>
            </div>
            {canDuplicate ? (
              <Button
                size="S"
                leadingVisual={<Icon svg={<Icons.CopyPlus />} />}
                onPress={() =>
                  onSelectSource({ source: { type: "duplicate" } })
                }
              >
                Duplicate A
              </Button>
            ) : null}
          </Flex>

          {isAtCapacity ? (
            <Text color="text-500" size="XS">
              Maximum of {NUM_MAX_PLAYGROUND_INSTANCES} concurrent tasks
              reached. Close a task tab to add another.
            </Text>
          ) : null}
        </Flex>

        <div css={optionSectionCSS}>
          {numInstances > 0 ? (
            <Text size="XS" weight="heavy" color="text-700">
              Add to this workspace
            </Text>
          ) : null}
          <div css={templateGridCSS}>
            {compatibleOptions.map((option) => (
              <LauncherCard
                key={option.id}
                option={option}
                isDisabled={isRunning || isAtCapacity}
                onPress={() =>
                  handleChooseSource({
                    source: option.source,
                    taskType: option.taskType,
                    targetLabel: option.title,
                  })
                }
              />
            ))}
          </div>
        </div>

        {otherModeOptions.length > 0 ? (
          <div css={switchModeSectionCSS}>
            <Flex direction="column" gap="size-50">
              <Text size="XS" weight="heavy" color="text-700">
                {currentMode === "task"
                  ? "Switch to Evaluator workspace"
                  : "Switch to Prompt & Decision workspace"}
              </Text>
              <Text size="XS" color="text-500">
                {otherModeExplanation}
              </Text>
            </Flex>
            <div css={templateGridCSS}>
              {otherModeOptions.map((option) => (
                <LauncherCard
                  key={option.id}
                  option={option}
                  isDisabled={isRunning || isModeLocked}
                  badge={
                    !isModeLocked ? `Replaces ${loneInstanceLabel}` : undefined
                  }
                  onPress={() =>
                    handleChooseSource({
                      source: option.source,
                      taskType: option.taskType,
                      targetLabel: option.title,
                    })
                  }
                />
              ))}
            </div>
          </div>
        ) : null}

        <LauncherSavedSection
          numInstances={numInstances}
          currentMode={currentMode}
          isModeLocked={isModeLocked}
          isAtCapacity={isAtCapacity}
          isRunning={isRunning}
          loneInstanceLabel={loneInstanceLabel}
          onSelect={handleChooseSource}
        />
      </div>

      <ConfirmSwitchWorkspaceModeDialog
        pendingSwitch={pendingSwitch}
        currentTaskLabel={loneInstanceLabel}
        isCurrentTaskDirty={isLoneInstanceDirty}
        onCancel={() => setPendingSwitch(null)}
        onConfirm={() => {
          if (pendingSwitch) {
            onSelectSource({
              source: pendingSwitch.source,
              replaceExistingInstanceId: pendingSwitch.replaceInstanceId,
            });
            setPendingSwitch(null);
          }
        }}
      />
    </div>
  );
}

function LauncherSavedSection({
  numInstances,
  currentMode,
  isModeLocked,
  isAtCapacity,
  isRunning,
  loneInstanceLabel,
  onSelect,
}: {
  numInstances: number;
  currentMode: PlaygroundMode;
  isModeLocked: boolean;
  isAtCapacity: boolean;
  isRunning: boolean;
  loneInstanceLabel: string;
  onSelect: (params: {
    source: PlaygroundInstanceSource;
    taskType: PlaygroundTaskType;
    targetLabel: string;
  }) => void;
}) {
  const [savedType, setSavedType] = useState<PlaygroundTaskType>(
    currentMode === "evaluator" ? "evaluator" : "prompt"
  );
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search);

  const availableSavedTypes: PlaygroundTaskType[] = !isModeLocked
    ? ["prompt", "decision", "evaluator"]
    : currentMode === "evaluator"
      ? ["evaluator"]
      : ["prompt", "decision"];

  const effectiveSavedType = availableSavedTypes.includes(savedType)
    ? savedType
    : availableSavedTypes[0];

  const willSwitchMode =
    numInstances === 1 &&
    PLAYGROUND_MODE_BY_TASK_TYPE[effectiveSavedType] !== currentMode;

  return (
    <div css={savedSectionCSS}>
      <Flex
        direction="row"
        justifyContent="space-between"
        alignItems="center"
        gap="size-100"
        wrap="wrap"
      >
        <Text weight="heavy" size="S">
          Open saved
        </Text>
        {availableSavedTypes.length > 1 ? (
          <SegmentedControl
            aria-label="Saved task type"
            size="S"
            selectedKey={effectiveSavedType}
            onSelectionChange={(key) => {
              const next = String(key);
              if (
                next === "prompt" ||
                next === "decision" ||
                next === "evaluator"
              ) {
                setSavedType(next);
              }
            }}
          >
            {availableSavedTypes.includes("prompt") ? (
              <SegmentedControlItem id="prompt">Prompts</SegmentedControlItem>
            ) : null}
            {availableSavedTypes.includes("decision") ? (
              <SegmentedControlItem id="decision">
                Decisions
              </SegmentedControlItem>
            ) : null}
            {availableSavedTypes.includes("evaluator") ? (
              <SegmentedControlItem id="evaluator">
                Evaluators
              </SegmentedControlItem>
            ) : null}
          </SegmentedControl>
        ) : null}
      </Flex>

      {willSwitchMode ? (
        <Text size="XS" color="text-500">
          Opening a saved {effectiveSavedType} will ask to replace{" "}
          {loneInstanceLabel}.
        </Text>
      ) : null}

      <SearchField
        aria-label="Filter saved tasks"
        value={search}
        onChange={setSearch}
        size="S"
      >
        <Input placeholder={`Search saved ${effectiveSavedType}s…`} />
      </SearchField>

      <Suspense
        fallback={
          <div css={savedLoadingCSS}>
            <Loading size="S" />
          </div>
        }
      >
        <SavedTaskList
          taskType={effectiveSavedType}
          search={deferredSearch}
          isDisabled={isRunning || (isAtCapacity && !willSwitchMode)}
          onSelect={({ source, label }) =>
            onSelect({
              source,
              taskType: effectiveSavedType,
              targetLabel: label,
            })
          }
        />
      </Suspense>
    </div>
  );
}

function LauncherCard({
  option,
  isDisabled,
  badge,
  onPress,
}: {
  option: LauncherTemplateOption;
  isDisabled: boolean;
  badge?: string;
  onPress: () => void;
}) {
  return (
    <button
      type="button"
      css={templateCardCSS}
      disabled={isDisabled}
      onClick={onPress}
    >
      <div css={templateCardHeaderCSS}>
        <span css={templateIconWrapCSS}>
          <Icon svg={option.icon} />
        </span>
        <span css={templateTitleCSS}>{option.title}</span>
      </div>
      <span css={templateDescriptionCSS}>{option.description}</span>
      {badge ? <span css={switchesModeTagCSS}>{badge}</span> : null}
    </button>
  );
}

function ConfirmSwitchWorkspaceModeDialog({
  pendingSwitch,
  currentTaskLabel,
  isCurrentTaskDirty,
  onCancel,
  onConfirm,
}: {
  pendingSwitch: PendingModeSwitch | null;
  currentTaskLabel: string;
  isCurrentTaskDirty: boolean;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const isSwitchingToEvaluator = pendingSwitch?.targetMode === "evaluator";
  const targetWorkspaceTitle = isSwitchingToEvaluator
    ? "Switch to Evaluator workspace?"
    : "Switch to Prompt & Decision workspace?";
  const constraintReason = isSwitchingToEvaluator
    ? "Evaluators run in their own playground workspace and cannot be open alongside prompts or decisions."
    : "Prompts and decisions run in their own playground workspace and cannot be open alongside evaluators.";

  return (
    <ModalOverlay
      isOpen={pendingSwitch != null}
      onOpenChange={(open) => {
        if (!open) onCancel();
      }}
    >
      <Modal size="S">
        <Dialog>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>{targetWorkspaceTitle}</DialogTitle>
            </DialogHeader>
            <View padding="size-200">
              <Flex direction="column" gap="size-150">
                <Text>{constraintReason}</Text>
                <Text>
                  Continuing will close <strong>{currentTaskLabel}</strong> and
                  open <strong>{pendingSwitch?.targetLabel}</strong> instead.
                </Text>
                {isCurrentTaskDirty ? (
                  <Alert variant="warning">
                    <strong>{currentTaskLabel}</strong> has unsaved changes that
                    will be lost.
                  </Alert>
                ) : null}
              </Flex>
            </View>
            <DialogFooter>
              <Button variant="default" onPress={onCancel}>
                Keep {currentTaskLabel}
              </Button>
              <Button
                variant={isCurrentTaskDirty ? "danger" : "primary"}
                onPress={onConfirm}
              >
                {isCurrentTaskDirty ? "Discard & switch" : "Switch workspace"}
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </Modal>
    </ModalOverlay>
  );
}

function SavedTaskList({
  taskType,
  search,
  isDisabled,
  onSelect,
}: {
  taskType: PlaygroundTaskType;
  search: string;
  isDisabled: boolean;
  onSelect: (params: {
    source: PlaygroundInstanceSource;
    label: string;
  }) => void;
}) {
  const { contains } = useFilter({ sensitivity: "base" });
  const { promptItems, decisions, evaluators } = useTaskMenuOptions({
    includePrompts: taskType === "prompt",
    includeDecisions: taskType === "decision",
    includeEvaluators: taskType === "evaluator",
    search,
  });

  const items: Array<{
    key: string;
    label: string;
    badge?: string;
    source: PlaygroundInstanceSource;
  }> =
    taskType === "prompt"
      ? promptItems
          .filter((item) => !search || contains(item.name, search))
          .slice(0, 20)
          .map((item) => ({
            key: `prompt:${item.id}`,
            label: item.name,
            source: {
              type: "prompt",
              promptId: item.id,
              promptVersionId: item.latestVersionId,
              tagName: null,
            },
          }))
      : taskType === "decision"
        ? decisions.slice(0, 20).map((item) => ({
            key: `decision:${item.id}`,
            label: item.name,
            source: {
              type: "decision",
              decisionId: item.id,
              decisionVersionId: null,
              tagName: null,
            },
          }))
        : evaluators.slice(0, 20).map((item) => ({
            key: `evaluator:${item.id}`,
            label: item.name,
            badge: item.kind,
            source: {
              type: "evaluator",
              evaluatorId: item.id,
            },
          }));

  if (items.length === 0) {
    return (
      <div css={savedEmptyCSS}>
        <Text color="text-500" size="S">
          {search
            ? `No saved ${taskType}s match "${search}".`
            : `No saved ${taskType}s yet.`}
        </Text>
      </div>
    );
  }

  return (
    <ul css={savedListCSS}>
      {items.map((item) => (
        <li key={item.key}>
          <button
            type="button"
            css={savedRowButtonCSS}
            disabled={isDisabled}
            onClick={() => onSelect({ source: item.source, label: item.label })}
          >
            <span css={savedRowLabelCSS}>{item.label}</span>
            {item.badge ? <span css={modeBadgeCSS}>{item.badge}</span> : null}
          </button>
        </li>
      ))}
    </ul>
  );
}

const launcherRootCSS = css`
  display: flex;
  justify-content: center;
  padding: var(--global-dimension-size-300) var(--global-dimension-size-200);
`;

const launcherInnerCSS = css`
  width: 100%;
  max-width: 640px;
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-200);
`;

const optionSectionCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-100);
`;

const switchModeSectionCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-100);
  padding-top: var(--global-dimension-size-150);
  border-top: var(--global-border-size-thin) solid
    var(--global-border-color-default);
`;

const templateGridCSS = css`
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
  gap: var(--global-dimension-size-150);
`;

const templateCardCSS = css`
  all: unset;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-75);
  padding: var(--global-dimension-size-150) var(--global-dimension-size-200);
  border: var(--global-border-size-thin) solid
    var(--global-border-color-default);
  border-radius: var(--global-rounding-medium);
  background-color: var(--global-background-color-light);
  cursor: pointer;
  transition:
    border-color 150ms ease-out,
    background-color 150ms ease-out;

  &:hover:not(:disabled) {
    border-color: var(--global-color-primary);
    background-color: var(--global-color-primary-50);
  }

  &:focus-visible {
    outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
    outline-offset: var(--focus-ring-offset);
  }

  &:disabled {
    opacity: var(--global-opacity-disabled);
    cursor: not-allowed;
  }
`;

const templateCardHeaderCSS = css`
  display: flex;
  align-items: center;
  gap: var(--global-dimension-size-100);
`;

const templateIconWrapCSS = css`
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 24px;
  height: 24px;
  border-radius: var(--global-rounding-small);
  background-color: var(--global-color-primary-100);
  color: var(--global-color-primary);
  flex: none;
`;

const templateTitleCSS = css`
  font-size: var(--global-font-size-s);
  font-weight: var(--font-weight-heavy);
  color: var(--global-text-color-900);
  white-space: nowrap;
`;

const switchesModeTagCSS = css`
  align-self: flex-start;
  margin-top: var(--global-dimension-size-25);
  padding: 1px var(--global-dimension-size-75);
  border-radius: var(--global-rounding-small);
  background-color: var(--global-background-color-default);
  border: var(--global-border-size-thin) solid
    var(--global-border-color-default);
  font-size: var(--global-font-size-xs);
  color: var(--global-text-color-700);
  white-space: nowrap;
`;

const templateDescriptionCSS = css`
  font-size: var(--global-font-size-xs);
  line-height: var(--global-line-height-s);
  color: var(--global-text-color-700);
`;

const modeBadgeCSS = css`
  margin-left: auto;
  padding: 1px var(--global-dimension-size-75);
  border-radius: var(--global-rounding-small);
  background-color: var(--global-background-color-default);
  border: var(--global-border-size-thin) solid
    var(--global-border-color-default);
  font-size: var(--global-font-size-xs);
  color: var(--global-text-color-700);
  white-space: nowrap;
`;

const savedSectionCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-100);
  padding-top: var(--global-dimension-size-150);
  border-top: var(--global-border-size-thin) solid
    var(--global-border-color-default);
`;

const savedLoadingCSS = css`
  padding: var(--global-dimension-size-200);
  display: flex;
  justify-content: center;
`;

const savedEmptyCSS = css`
  padding: var(--global-dimension-size-150) 0;
`;

const savedListCSS = css`
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
  max-height: 220px;
  overflow-y: auto;
`;

const savedRowButtonCSS = css`
  all: unset;
  box-sizing: border-box;
  width: 100%;
  display: flex;
  align-items: center;
  gap: var(--global-dimension-size-100);
  padding: var(--global-dimension-size-75) var(--global-dimension-size-100);
  border-radius: var(--global-rounding-small);
  font-size: var(--global-font-size-s);
  color: var(--global-text-color-900);
  cursor: pointer;

  &:hover:not(:disabled) {
    background-color: var(--hover-background);
  }

  &:focus-visible {
    outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
    outline-offset: -2px;
  }

  &:disabled {
    opacity: var(--global-opacity-disabled);
    cursor: not-allowed;
  }
`;

const savedRowLabelCSS = css`
  flex: 1 1 auto;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
`;
