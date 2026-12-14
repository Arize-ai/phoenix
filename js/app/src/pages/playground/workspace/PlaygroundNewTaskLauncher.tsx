import { css } from "@emotion/react";
import type { ReactNode } from "react";
import { Suspense, useDeferredValue, useState } from "react";
import { useFilter } from "react-aria-components";

import {
  Button,
  Flex,
  Heading,
  Icon,
  Icons,
  Input,
  Loading,
  SearchField,
  SegmentedControl,
  SegmentedControlItem,
  Text,
} from "@phoenix/components";
import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { NUM_MAX_PLAYGROUND_INSTANCES } from "@phoenix/pages/playground/constants";
import { ConfirmReplaceTaskDialog } from "@phoenix/pages/playground/TaskMenu/ConfirmReplaceTaskDialog";
import { TASK_MENU_LOCK_NOTE } from "@phoenix/pages/playground/TaskMenu/taskMenuItems";
import { useTaskMenuOptions } from "@phoenix/pages/playground/TaskMenu/useTaskMenuOptions";
import type {
  PlaygroundInstanceSource,
  PlaygroundMode,
  PlaygroundTaskType,
} from "@phoenix/store/playground";
import {
  getPlaygroundMode,
  isPlaygroundModeLocked,
  PLAYGROUND_MODE_BY_TASK_TYPE,
} from "@phoenix/store/playground";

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

type PlaygroundNewTaskLauncherProps = {
  onSelectSource: (params: {
    source: PlaygroundInstanceSource;
    replaceExistingInstanceId?: number;
  }) => void;
};

/**
 * IDE-style "new file" empty state rendered inside a newly opened launcher tab.
 * Lets the user choose an LLM prompt, decision model, evaluator, duplicate an
 * existing task, or open a saved artifact directly into this pane.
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

  const [pendingSwitch, setPendingSwitch] = useState<{
    source: PlaygroundInstanceSource;
    replaceInstanceId: number;
  } | null>(null);

  const [savedType, setSavedType] = useState<PlaygroundTaskType>(
    currentMode === "evaluator" ? "evaluator" : "prompt"
  );
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search);

  const handleChooseSource = (
    source: PlaygroundInstanceSource,
    taskType: PlaygroundTaskType
  ) => {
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
    // Switching modes is allowed when there is only one existing instance.
    if (loneInstance != null) {
      if (isLoneInstanceDirty) {
        setPendingSwitch({ source, replaceInstanceId: loneInstance.id });
      } else {
        onSelectSource({
          source,
          replaceExistingInstanceId: loneInstance.id,
        });
      }
    }
  };

  const canDuplicate = numInstances > 0 && !isAtCapacity && !isRunning;

  const availableSavedTypes: PlaygroundTaskType[] = !isModeLocked
    ? ["prompt", "decision", "evaluator"]
    : currentMode === "evaluator"
      ? ["evaluator"]
      : ["prompt", "decision"];

  const effectiveSavedType = availableSavedTypes.includes(savedType)
    ? savedType
    : availableSavedTypes[0];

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
                Start from a blank template or open a saved prompt, decision, or
                evaluator.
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

        <div css={templateGridCSS}>
          {LAUNCHER_OPTIONS.map((option) => {
            const optionMode = PLAYGROUND_MODE_BY_TASK_TYPE[option.taskType];
            const switchesMode =
              numInstances === 1 && optionMode !== currentMode;
            const isBlockedByMode = isModeLocked && optionMode !== currentMode;
            const isDisabled =
              isRunning || isBlockedByMode || (isAtCapacity && !switchesMode);

            return (
              <button
                key={option.id}
                type="button"
                css={templateCardCSS}
                disabled={isDisabled}
                onClick={() =>
                  handleChooseSource(option.source, option.taskType)
                }
              >
                <div css={templateCardHeaderCSS}>
                  <span css={templateIconWrapCSS}>
                    <Icon svg={option.icon} />
                  </span>
                  <span css={templateTitleCSS}>{option.title}</span>
                </div>
                <span css={templateDescriptionCSS}>{option.description}</span>
                {switchesMode ? (
                  <span css={switchesModeTagCSS}>Switches workspace mode</span>
                ) : null}
              </button>
            );
          })}
        </div>

        {isModeLocked ? (
          <Text color="text-500" size="XS">
            {TASK_MENU_LOCK_NOTE}
          </Text>
        ) : null}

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
                  <SegmentedControlItem id="prompt">
                    Prompts
                  </SegmentedControlItem>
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
              isDisabled={
                isRunning ||
                (isAtCapacity &&
                  !(
                    numInstances === 1 &&
                    PLAYGROUND_MODE_BY_TASK_TYPE[effectiveSavedType] !==
                      currentMode
                  ))
              }
              onSelect={(source) =>
                handleChooseSource(source, effectiveSavedType)
              }
            />
          </Suspense>
        </div>
      </div>

      <ConfirmReplaceTaskDialog
        isOpen={pendingSwitch != null}
        onKeepEditing={() => setPendingSwitch(null)}
        onDiscard={() => {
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

function SavedTaskList({
  taskType,
  search,
  isDisabled,
  onSelect,
}: {
  taskType: PlaygroundTaskType;
  search: string;
  isDisabled: boolean;
  onSelect: (source: PlaygroundInstanceSource) => void;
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
            onClick={() => onSelect(item.source)}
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
  gap: var(--global-dimension-size-250);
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
