import { css } from "@emotion/react";
import type { MouseEvent as ReactMouseEvent, ReactNode } from "react";
import {
  Suspense,
  useCallback,
  useLayoutEffect,
  useRef,
  useState,
} from "react";
import { createPortal } from "react-dom";
import type {
  DragPreviewState,
  TabNode,
  TabRenderProps,
  TabsetNode,
} from "react-resizable-panels";
import {
  TabCloseButton,
  useParentTabset,
  useParentTabsetState,
  useTabListOverflow,
  Workspace,
} from "react-resizable-panels";
import { useShallow } from "zustand/react/shallow";

import {
  Button,
  Counter,
  Dialog,
  Flex,
  Icon,
  IconButton,
  Icons,
  Loading,
  Menu,
  MenuContainer,
  MenuItem,
  MenuTrigger,
  Modal,
  ModalOverlay,
  ProgressCircle,
  SegmentedControl,
  SegmentedControlItem,
  Text,
  Tooltip,
  TooltipArrow,
  TooltipTrigger,
  View,
} from "@phoenix/components";
import { AlphabeticIndexIcon } from "@phoenix/components/AlphabeticIndexIcon";
import {
  DialogContent,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@phoenix/components/core/dialog";
import { useDerivedPlaygroundVariables } from "@phoenix/components/playground/useDerivedPlaygroundVariables";
import { GripResizeHandle } from "@phoenix/components/resize";
import { TableSkeleton } from "@phoenix/components/table";
import { TemplateFormats } from "@phoenix/components/templateEditor/constants";
import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { NUM_MAX_PLAYGROUND_INSTANCES } from "@phoenix/pages/playground/constants";
import { EvaluatorPlaygroundEmptySource } from "@phoenix/pages/playground/evaluators";
import { PlaygroundDatasetSection } from "@phoenix/pages/playground/PlaygroundDatasetSection";
import { PlaygroundDatasetSelect } from "@phoenix/pages/playground/PlaygroundDatasetSelect";
import { PlaygroundDecisionOutput } from "@phoenix/pages/playground/PlaygroundDecisionOutput";
import { PlaygroundInput } from "@phoenix/pages/playground/PlaygroundInput";
import { PlaygroundOutput } from "@phoenix/pages/playground/PlaygroundOutput";
import { PlaygroundTaskInstance } from "@phoenix/pages/playground/PlaygroundTaskInstance";
import {
  getPlaygroundMode,
  isDecisionInstance,
} from "@phoenix/store/playground";
import { assertUnreachable } from "@phoenix/typeUtils";

import { PlaygroundLayoutPresetMenu } from "./PlaygroundLayoutPresetMenu";
import { PlaygroundNewTaskLauncher } from "./PlaygroundNewTaskLauncher";
import type {
  PlaygroundWorkspaceMode,
  PlaygroundWorkspaceTabData,
  PlaygroundWorkspaceTabsetData,
} from "./playgroundWorkspaceModel";
import {
  TASK_TABSET_MIN_HEIGHT,
  TASK_TABSET_MIN_WIDTH,
} from "./playgroundWorkspaceModel";
import {
  getInstanceTabTitle,
  usePlaygroundWorkspaceController,
} from "./usePlaygroundWorkspaceController";

type TabData = PlaygroundWorkspaceTabData;
type TabsetData = PlaygroundWorkspaceTabsetData;

type ToolSlots = Record<"inputs" | "output" | "experiment", HTMLElement>;

function createToolSlots(): ToolSlots {
  const makeSlot = (name: string) => {
    const element = document.createElement("div");
    element.className = "playground-workspace__slot";
    element.dataset.slot = name;
    return element;
  };
  return {
    inputs: makeSlot("inputs"),
    output: makeSlot("output"),
    experiment: makeSlot("experiment"),
  };
}

export type PlaygroundWorkspaceProps = {
  datasetId: string | null;
  splitIds?: string[];
  appendedMessagesPath?: string | null;
  availablePaths: string[] | undefined;
  isCodeEvaluatorFormOpen: boolean;
  onCodeEvaluatorFormOpenChange: (isOpen: boolean) => void;
  isLlmEvaluatorFormOpen: boolean;
  onLlmEvaluatorFormOpenChange: (isOpen: boolean) => void;
  /** Renders the header controls slot so the Layout Preset menu can sit in PageHeader. */
  renderHeader: (layoutPresetMenu: ReactNode) => ReactNode;
};

/**
 * IDE-style docking workspace for the Playground (Space B):
 * - First-class dynamic task tabs (Prompt / Decision / Evaluator) & New Task launcher tabs
 * - Collapsible, floatable, maximizable tool tabs (Inputs, unified Output, Experiment)
 * - Option-drag (macOS) / Ctrl-drag (Windows & Linux) to duplicate a task tab into any split
 * - Visual layout presets + per-mode persistence
 */
export function PlaygroundWorkspace({
  datasetId,
  splitIds,
  appendedMessagesPath,
  availablePaths,
  isCodeEvaluatorFormOpen,
  onCodeEvaluatorFormOpenChange,
  isLlmEvaluatorFormOpen,
  onLlmEvaluatorFormOpenChange,
  renderHeader,
}: PlaygroundWorkspaceProps) {
  const templateFormat = usePlaygroundContext((state) => state.templateFormat);
  const mode = usePlaygroundContext((state) =>
    getPlaygroundMode(state.instances)
  );
  const instanceIds = usePlaygroundContext(
    useShallow((state) => state.instances.map((instance) => instance.id))
  );
  const decisionInstanceIds = usePlaygroundContext(
    useShallow((state) =>
      state.instances.filter(isDecisionInstance).map((instance) => instance.id)
    )
  );
  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );

  const isDatasetMode = datasetId != null;
  const workspaceMode: PlaygroundWorkspaceMode =
    isDatasetMode || mode === "evaluator" ? "dataset" : "manual";
  const showInputs =
    workspaceMode === "manual" && templateFormat !== TemplateFormats.NONE;

  const [toolSlots] = useState<ToolSlots>(createToolSlots);

  const {
    workspaceRef,
    initialModel,
    activePreset,
    activeTaskInstanceId,
    hiddenToolKinds,
    pendingCloseTabs,
    applyPreset,
    handleResetLayout,
    handleRevealToolTab,
    handleOpenNewLauncher,
    handleLauncherSelect,
    handleBeforeModelChange,
    handleMiddleClickCloseTab,
    handleConfirmDiscardClose,
    handleCancelDiscardClose,
    handleCopyTab,
    handleModelChanged,
    handleDockFloatingTabset,
  } = usePlaygroundWorkspaceController({
    workspaceMode,
    showInputs,
    instanceIds,
  });

  const renderTabContent = useCallback(
    (tab: TabNode<TabData>) => {
      switch (tab.data.kind) {
        case "task":
          return (
            <div css={taskPaneScrollCSS}>
              <Suspense fallback={<Loading size="S" />}>
                <PlaygroundTaskInstance
                  instanceId={tab.data.instanceId}
                  datasetId={datasetId}
                  splitIds={splitIds}
                  appendedMessagesPath={appendedMessagesPath}
                  availablePaths={availablePaths}
                />
              </Suspense>
            </div>
          );
        case "launcher":
          return (
            <div css={taskPaneScrollCSS}>
              <Suspense fallback={<Loading size="S" />}>
                <PlaygroundNewTaskLauncher
                  onSelectSource={({ source, replaceExistingInstanceId }) =>
                    handleLauncherSelect({
                      launcherTabId: tab.id,
                      source,
                      replaceExistingInstanceId,
                    })
                  }
                />
              </Suspense>
            </div>
          );
        case "inputs":
          return <ToolSlotHost slot={toolSlots.inputs} scroll="tab" />;
        case "output":
          return <ToolSlotHost slot={toolSlots.output} scroll="self" />;
        case "experiment":
          return <ToolSlotHost slot={toolSlots.experiment} scroll="self" />;
        default:
          return assertUnreachable(tab.data);
      }
    },
    [
      datasetId,
      splitIds,
      appendedMessagesPath,
      availablePaths,
      handleLauncherSelect,
      toolSlots,
    ]
  );

  const renderTab = useCallback(
    (tab: TabNode<TabData>, props: TabRenderProps) => (
      <PlaygroundWorkspaceTab
        tab={tab}
        props={props}
        onMiddleClickClose={handleMiddleClickCloseTab}
      />
    ),
    [handleMiddleClickCloseTab]
  );

  const renderTabsetToolbar = useCallback(
    (tabset: TabsetNode<TabData, TabsetData>) => (
      <PlaygroundTabsetToolbar
        tabset={tabset}
        onAddLauncher={() => handleOpenNewLauncher(tabset.id)}
        onDockFloating={() => handleDockFloatingTabset(tabset.id)}
      />
    ),
    [handleOpenNewLauncher, handleDockFloatingTabset]
  );

  const renderDragPreview = useCallback(
    (tab: TabNode<TabData>, state: DragPreviewState) => (
      <PlaygroundDragPreview tab={tab} isCopy={state.isCopy} />
    ),
    []
  );

  const renderEmptyTabset = useCallback(
    (tabset: TabsetNode<TabData, TabsetData>) => (
      <div className="playground-workspace__empty">
        <Flex direction="column" gap="size-100" alignItems="center">
          <Text color="text-500" size="S">
            Drop a tab here or create a new pane
          </Text>
          <Button
            size="S"
            leadingVisual={<Icon svg={<Icons.Plus />} />}
            onPress={() => handleOpenNewLauncher(tabset.id)}
          >
            New pane
          </Button>
        </Flex>
      </div>
    ),
    [handleOpenNewLauncher]
  );

  const renderSeparator = useCallback(() => <GripResizeHandle />, []);

  const canAddTask =
    !isRunning && instanceIds.length < NUM_MAX_PLAYGROUND_INSTANCES;

  const layoutPresetMenu = (
    <PlaygroundLayoutPresetMenu
      activePreset={activePreset}
      workspaceMode={workspaceMode}
      showInputs={showInputs}
      hiddenToolKinds={hiddenToolKinds}
      onSelectPreset={applyPreset}
      onResetLayout={handleResetLayout}
      onRevealToolTab={handleRevealToolTab}
      onOpenNewLauncher={() => handleOpenNewLauncher()}
      canAddTask={canAddTask}
    />
  );

  return (
    <>
      {renderHeader(layoutPresetMenu)}
      <div css={workspaceContainerCSS}>
        <Workspace<TabData, TabsetData>
          workspaceRef={workspaceRef}
          defaultModel={initialModel}
          css={workspaceCSS}
          tabsetMinWidth={TASK_TABSET_MIN_WIDTH}
          tabsetMinHeight={TASK_TABSET_MIN_HEIGHT}
          hiddenTabBehavior="keep-mounted"
          tabRemovalSelectionBehavior="recent"
          renderTabContent={renderTabContent}
          renderTab={renderTab}
          renderTabsetToolbar={renderTabsetToolbar}
          renderSeparator={renderSeparator}
          renderDragPreview={renderDragPreview}
          renderEmptyTabset={renderEmptyTabset}
          copyTab={handleCopyTab}
          onBeforeModelChange={handleBeforeModelChange}
          onModelChanged={handleModelChanged}
        />
      </div>

      {/* Tool panes render through stable DOM slots so live streaming
          subscriptions and virtualized table state survive drags, collapses,
          maximizes, and preset switches without remounting. */}
      {showInputs
        ? createPortal(<PlaygroundInputsPane />, toolSlots.inputs, "inputs")
        : null}
      {workspaceMode === "manual"
        ? createPortal(
            <PlaygroundUnifiedOutputPane
              instanceIds={instanceIds}
              decisionInstanceIds={decisionInstanceIds}
              activeTaskInstanceId={activeTaskInstanceId}
            />,
            toolSlots.output,
            "output"
          )
        : null}
      {workspaceMode === "dataset"
        ? createPortal(
            isDatasetMode && datasetId != null ? (
              <Suspense fallback={<TableSkeleton rowCount="fill" />}>
                <PlaygroundDatasetSection
                  key={datasetId}
                  datasetId={datasetId}
                  splitIds={splitIds}
                  isCodeEvaluatorFormOpen={isCodeEvaluatorFormOpen}
                  onCodeEvaluatorFormOpenChange={onCodeEvaluatorFormOpenChange}
                  isLlmEvaluatorFormOpen={isLlmEvaluatorFormOpen}
                  onLlmEvaluatorFormOpenChange={onLlmEvaluatorFormOpenChange}
                />
              </Suspense>
            ) : (
              <div css={emptyDatasetSourceWrapCSS}>
                <div css={emptyDatasetToolbarCSS}>
                  <Suspense fallback={null}>
                    <PlaygroundDatasetSelect />
                  </Suspense>
                </div>
                <EvaluatorPlaygroundEmptySource />
              </div>
            ),
            toolSlots.experiment,
            "experiment"
          )
        : null}

      <ConfirmCloseTaskDialog
        isOpen={pendingCloseTabs.length > 0}
        onKeepEditing={handleCancelDiscardClose}
        onDiscard={handleConfirmDiscardClose}
      />
    </>
  );
}

function ToolSlotHost({
  slot,
  scroll,
}: {
  slot: HTMLElement;
  scroll: "tab" | "self";
}) {
  const hostRef = useRef<HTMLDivElement>(null);
  useLayoutEffect(() => {
    const host = hostRef.current;
    if (host == null) {
      return undefined;
    }
    host.appendChild(slot);
    return () => {
      if (slot.parentElement === host) {
        host.removeChild(slot);
      }
    };
  }, [slot]);
  return (
    <div
      ref={hostRef}
      className="playground-workspace__content"
      data-scroll={scroll}
    />
  );
}

function PlaygroundInputsPane() {
  return (
    <div css={inputsPaneWrapCSS}>
      <div css={paneSubToolbarCSS}>
        <Text size="XS" color="text-700">
          Template variables
        </Text>
        <Suspense fallback={null}>
          <PlaygroundDatasetSelect />
        </Suspense>
      </div>
      <div css={inputsPaneBodyCSS}>
        <PlaygroundInput />
      </div>
    </div>
  );
}

function PlaygroundUnifiedOutputPane({
  instanceIds,
  decisionInstanceIds,
  activeTaskInstanceId,
}: {
  instanceIds: readonly number[];
  decisionInstanceIds: readonly number[];
  activeTaskInstanceId: number | null;
}) {
  const [filterMode, setFilterMode] = useState<"all" | "active">("all");
  const effectiveActiveId =
    activeTaskInstanceId != null && instanceIds.includes(activeTaskInstanceId)
      ? activeTaskInstanceId
      : (instanceIds[0] ?? null);
  const activeIndex =
    effectiveActiveId != null ? instanceIds.indexOf(effectiveActiveId) : 0;
  const activeLetter = String.fromCharCode(
    "A".charCodeAt(0) + Math.max(0, activeIndex)
  );

  return (
    <div css={outputPaneWrapCSS}>
      {instanceIds.length > 1 ? (
        <div css={paneSubToolbarCSS}>
          <Text size="XS" color="text-700">
            Showing{" "}
            {filterMode === "all" ? "all tasks" : `Task ${activeLetter}`}
          </Text>
          <SegmentedControl
            aria-label="Output filter"
            size="S"
            selectedKey={filterMode}
            onSelectionChange={(key) =>
              setFilterMode(key === "active" ? "active" : "all")
            }
          >
            <SegmentedControlItem id="all">All</SegmentedControlItem>
            <SegmentedControlItem id="active">
              Active ({activeLetter})
            </SegmentedControlItem>
          </SegmentedControl>
        </div>
      ) : null}
      <div css={outputPaneBodyCSS}>
        {instanceIds.length === 0 ? (
          <View padding="size-200">
            <Text color="text-500" size="S">
              Create or open a task to see output here.
            </Text>
          </View>
        ) : (
          <div css={outputGridCSS}>
            {instanceIds.map((instanceId) => {
              const isHidden =
                filterMode === "active" &&
                effectiveActiveId != null &&
                instanceId !== effectiveActiveId;
              // Keep non-visible instances mounted so active streaming
              // subscriptions and decision runners stay alive.
              return (
                <div
                  key={`${instanceId}-output`}
                  css={outputColumnCSS}
                  style={isHidden ? { display: "none" } : undefined}
                >
                  {decisionInstanceIds.includes(instanceId) ? (
                    <PlaygroundDecisionOutput
                      playgroundInstanceId={instanceId}
                    />
                  ) : (
                    <PlaygroundOutput playgroundInstanceId={instanceId} />
                  )}
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}

function PlaygroundWorkspaceTab({
  tab,
  props,
  onMiddleClickClose,
}: {
  tab: TabNode<TabData>;
  props: TabRenderProps;
  onMiddleClickClose: (tab: TabNode<TabData>) => void;
}) {
  const middleClickProps = tab.disableClose
    ? {}
    : {
        onMouseDown: (event: ReactMouseEvent<HTMLDivElement>) => {
          if (event.button === 1) {
            event.preventDefault();
          }
        },
        onAuxClick: (event: ReactMouseEvent<HTMLDivElement>) => {
          if (event.button === 1) {
            event.preventDefault();
            event.stopPropagation();
            onMiddleClickClose(tab);
          }
        },
      };

  const tabProps = { ...props, ...middleClickProps };

  switch (tab.data.kind) {
    case "task":
      return (
        <TaskWorkspaceTab instanceId={tab.data.instanceId} props={tabProps} />
      );
    case "launcher":
      return (
        <div {...tabProps} title="New task">
          <Icon svg={<Icons.PlusCircle />} />
          <span css={tabTitleTextCSS}>New task</span>
          <TabCloseButton className="playground-workspace__tab-close" />
        </div>
      );
    case "inputs":
      return <InputsWorkspaceTab props={tabProps} />;
    case "output":
      return <OutputWorkspaceTab props={tabProps} />;
    case "experiment":
      return <ExperimentWorkspaceTab props={tabProps} />;
    default:
      return assertUnreachable(tab.data);
  }
}

function TaskTabStatusIndicator({
  isRunning,
  isDirty,
}: {
  isRunning: boolean;
  isDirty: boolean;
}) {
  if (isRunning) {
    return <ProgressCircle isIndeterminate size="S" aria-label="Running" />;
  }
  if (isDirty) {
    return (
      <span
        css={dirtyDotCSS}
        title="Unsaved changes"
        aria-label="Unsaved changes"
      />
    );
  }
  return null;
}

function TaskWorkspaceTab({
  instanceId,
  props,
}: {
  instanceId: number;
  props: TabRenderProps;
}) {
  const index = usePlaygroundContext((state) =>
    state.instances.findIndex((instance) => instance.id === instanceId)
  );
  const instance = usePlaygroundContext((state) =>
    state.instances.find((item) => item.id === instanceId)
  );
  const isDirty = usePlaygroundContext(
    (state) => state.dirtyInstances[instanceId] === true
  );
  const isAnyRunActive = usePlaygroundContext((state) =>
    state.instances.some((item) => item.activeRunId != null)
  );
  const isInstanceRunning = instance?.activeRunId != null;
  const title = getInstanceTabTitle({ instance, index });

  return (
    <div {...props} title={title}>
      {index >= 0 ? (
        <span css={tabBadgeIndexCSS}>
          <AlphabeticIndexIcon index={index} />
        </span>
      ) : null}
      <span css={tabTitleTextCSS}>{title}</span>
      <TaskTabStatusIndicator isRunning={isInstanceRunning} isDirty={isDirty} />
      <TabCloseButton
        className="playground-workspace__tab-close"
        disabled={isAnyRunActive}
        title={
          isAnyRunActive ? "Stop active runs before closing" : `Close ${title}`
        }
        aria-label={
          isAnyRunActive ? "Stop active runs before closing" : `Close ${title}`
        }
      />
    </div>
  );
}

function InputsWorkspaceTab({ props }: { props: TabRenderProps }) {
  const { variableKeys } = useDerivedPlaygroundVariables();
  return (
    <div {...props} title="Inputs">
      <Icon svg={<Icons.FileText />} />
      <span css={tabTitleTextCSS}>Inputs</span>
      {variableKeys.length > 0 ? (
        <Counter variant="quiet" count={variableKeys.length} />
      ) : null}
      <TabCloseButton
        className="playground-workspace__tab-close"
        title="Close Inputs"
        aria-label="Close Inputs"
      />
    </div>
  );
}

function OutputWorkspaceTab({ props }: { props: TabRenderProps }) {
  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );
  return (
    <div {...props} title="Output">
      <Icon svg={<Icons.Console />} />
      <span css={tabTitleTextCSS}>Output</span>
      {isRunning ? (
        <ProgressCircle isIndeterminate size="S" aria-label="Running" />
      ) : null}
      <TabCloseButton
        className="playground-workspace__tab-close"
        title="Close Output"
        aria-label="Close Output"
      />
    </div>
  );
}

function ExperimentWorkspaceTab({ props }: { props: TabRenderProps }) {
  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );
  return (
    <div {...props} title="Experiment">
      <Icon svg={<Icons.Database />} />
      <span css={tabTitleTextCSS}>Experiment</span>
      {isRunning ? (
        <ProgressCircle isIndeterminate size="S" aria-label="Running" />
      ) : null}
      <TabCloseButton
        className="playground-workspace__tab-close"
        title="Close Experiment"
        aria-label="Close Experiment"
      />
    </div>
  );
}

function PlaygroundDragPreview({
  tab,
  isCopy,
}: {
  tab: TabNode<TabData>;
  isCopy: boolean;
}) {
  const taskInstanceId = tab.data.kind === "task" ? tab.data.instanceId : null;
  const taskTitle = usePlaygroundContext((state) => {
    if (taskInstanceId == null) {
      return null;
    }
    const idx = state.instances.findIndex((item) => item.id === taskInstanceId);
    return getInstanceTabTitle({ instance: state.instances[idx], index: idx });
  });
  const title = taskTitle ?? tab.title ?? tab.id;

  return (
    <span css={dragPreviewCSS}>
      <span>{title}</span>
      {isCopy ? <span css={copyPreviewBadgeCSS}>+ Copy</span> : null}
    </span>
  );
}

function ToolbarIconButton({
  tooltip,
  icon,
  className,
  isDisabled,
  onPress,
}: {
  tooltip: string;
  icon: ReactNode;
  className?: string;
  isDisabled?: boolean;
  onPress: () => void;
}) {
  return (
    <TooltipTrigger delay={350}>
      <IconButton
        size="S"
        className={className}
        aria-label={tooltip}
        isDisabled={isDisabled}
        onPress={onPress}
      >
        <Icon svg={icon} />
      </IconButton>
      <Tooltip>
        <TooltipArrow />
        {tooltip}
      </Tooltip>
    </TooltipTrigger>
  );
}

function TabsetOverflowMenu({
  overflowTabs,
  onSelectTab,
}: {
  overflowTabs: TabNode<TabData>[];
  onSelectTab: (tabId: string) => void;
}) {
  const instanceTitles = usePlaygroundContext(
    useShallow((state) =>
      state.instances.map((instance, index) => ({
        id: instance.id,
        title: getInstanceTabTitle({ instance, index }),
      }))
    )
  );
  if (overflowTabs.length === 0) {
    return null;
  }
  const titleByInstanceId = new Map(
    instanceTitles.map((entry) => [entry.id, entry.title])
  );
  const labelForTab = (tab: TabNode<TabData>) => {
    const tabData = tab.data;
    if (tabData.kind === "task") {
      return (
        titleByInstanceId.get(tabData.instanceId) ??
        getInstanceTabTitle({ instance: undefined, index: 0 })
      );
    }
    return tab.title ?? tab.id;
  };
  return (
    <MenuTrigger>
      <Button
        size="S"
        variant="quiet"
        leadingVisual={<Icon svg={<Icons.ChevronRightDouble />} />}
        aria-label={`${overflowTabs.length} more tabs`}
      >
        {String(overflowTabs.length)}
      </Button>
      <MenuContainer minHeight="auto">
        <Menu
          aria-label="More tabs"
          onAction={(key) => onSelectTab(String(key))}
        >
          {overflowTabs.map((tab) => (
            <MenuItem key={tab.id} id={tab.id} textValue={labelForTab(tab)}>
              {labelForTab(tab)}
            </MenuItem>
          ))}
        </Menu>
      </MenuContainer>
    </MenuTrigger>
  );
}

function TabsetWindowControls({
  onDockFloating,
}: {
  onDockFloating: () => void;
}) {
  const parent = useParentTabset();
  const state = useParentTabsetState();
  if (!state) {
    return null;
  }

  const canPopOut =
    !state.isFloating &&
    !state.isRoot &&
    !state.isMaximized &&
    !state.isCollapsed;
  const canCollapse = state.isCollapsible && !state.isMaximized;
  const canMaximize = !state.isFloating && !state.isRoot && !state.isCollapsed;

  return (
    <>
      {state.isFloating ? (
        <ToolbarIconButton
          tooltip="Dock back into workspace"
          icon={<Icons.SlideIn />}
          onPress={onDockFloating}
        />
      ) : null}
      {canPopOut ? (
        <ToolbarIconButton
          tooltip="Pop out into floating window"
          icon={<Icons.ExternalLink />}
          onPress={() => parent?.float({ width: 680, height: 540 })}
        />
      ) : null}
      {canCollapse ? (
        <ToolbarIconButton
          className="playground-workspace__collapse-btn"
          tooltip={state.isCollapsed ? "Expand panel" : "Collapse panel"}
          icon={state.isCollapsed ? <Icons.ChevronUp /> : <Icons.ChevronDown />}
          isDisabled={state.isCollapsedToFit}
          onPress={() =>
            state.isCollapsed ? parent?.expand() : parent?.collapse()
          }
        />
      ) : null}
      {canMaximize ? (
        <ToolbarIconButton
          tooltip={state.isMaximized ? "Restore panel" : "Maximize panel"}
          icon={state.isMaximized ? <Icons.Collapse /> : <Icons.Expand />}
          onPress={() =>
            state.isMaximized ? parent?.restore() : parent?.maximize()
          }
        />
      ) : null}
    </>
  );
}

function PlaygroundTabsetToolbar({
  tabset,
  onAddLauncher,
  onDockFloating,
}: {
  tabset: TabsetNode<TabData, TabsetData>;
  onAddLauncher: () => void;
  onDockFloating: () => void;
}) {
  const parent = useParentTabset();
  const state = useParentTabsetState();
  const overflowTabIds = useTabListOverflow({ includePartiallyVisible: true });
  const overflowTabs = tabset.tabs.filter((tab) =>
    overflowTabIds.includes(tab.id)
  );
  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );
  const isEditorTabset =
    tabset.data?.role === "editors" ||
    tabset.tabs.some(
      (tab) => tab.data.kind === "task" || tab.data.kind === "launcher"
    );

  return (
    <div className="playground-workspace__toolbar">
      {isEditorTabset && !state?.isCollapsed ? (
        <ToolbarIconButton
          tooltip="New pane"
          icon={<Icons.Plus />}
          isDisabled={isRunning}
          onPress={onAddLauncher}
        />
      ) : null}
      {!state?.isCollapsed ? (
        <TabsetOverflowMenu
          overflowTabs={overflowTabs}
          onSelectTab={(tabId) => parent?.selectTab(tabId)}
        />
      ) : null}
      <TabsetWindowControls onDockFloating={onDockFloating} />
    </div>
  );
}

function ConfirmCloseTaskDialog({
  isOpen,
  onKeepEditing,
  onDiscard,
}: {
  isOpen: boolean;
  onKeepEditing: () => void;
  onDiscard: () => void;
}) {
  return (
    <ModalOverlay
      isOpen={isOpen}
      onOpenChange={(open) => {
        if (!open) onKeepEditing();
      }}
    >
      <Modal size="S">
        <Dialog>
          <DialogContent>
            <DialogHeader>
              <DialogTitle>Discard changes and close task</DialogTitle>
            </DialogHeader>
            <View padding="size-200">
              <Text>
                Closing this tab will discard the unsaved changes in this task.
                This cannot be undone.
              </Text>
            </View>
            <DialogFooter>
              <Button variant="default" onPress={onKeepEditing}>
                Keep editing
              </Button>
              <Button variant="danger" onPress={onDiscard}>
                Discard &amp; close
              </Button>
            </DialogFooter>
          </DialogContent>
        </Dialog>
      </Modal>
    </ModalOverlay>
  );
}

const workspaceContainerCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
`;

const taskPaneScrollCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
  overscroll-behavior: none;
  scrollbar-gutter: stable;
  padding: var(--global-dimension-size-200);
  box-sizing: border-box;
`;

const inputsPaneWrapCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
`;

const inputsPaneBodyCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
  padding: var(--global-dimension-size-200);
`;

const outputPaneWrapCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
`;

const outputPaneBodyCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  overflow: auto;
  padding: var(--global-dimension-size-200);
`;

const outputGridCSS = css`
  display: flex;
  flex-direction: row;
  flex-wrap: wrap;
  gap: var(--global-dimension-size-200);
  align-items: flex-start;
`;

const outputColumnCSS = css`
  flex: 1 1 320px;
  min-width: 0;
`;

const paneSubToolbarCSS = css`
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--global-dimension-size-100);
  flex: none;
  padding: var(--global-dimension-size-75) var(--global-dimension-size-200);
  border-bottom: var(--global-border-size-thin) solid
    var(--global-border-color-default);
  background-color: var(--global-background-color-default);
`;

const emptyDatasetSourceWrapCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
`;

const emptyDatasetToolbarCSS = css`
  display: flex;
  justify-content: flex-end;
  padding: var(--global-dimension-size-100) var(--global-dimension-size-200);
  border-bottom: var(--global-border-size-thin) solid
    var(--global-border-color-default);
`;

const tabBadgeIndexCSS = css`
  display: inline-flex;
  align-items: center;
  transform: scale(0.85);
  transform-origin: left center;
`;

const tabTitleTextCSS = css`
  max-width: 180px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
`;

const dirtyDotCSS = css`
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background-color: var(--global-color-primary);
  flex: none;
`;

const dragPreviewCSS = css`
  display: inline-flex;
  align-items: center;
  gap: var(--global-dimension-size-75);
  padding: var(--global-dimension-size-50) var(--global-dimension-size-150);
  border: var(--global-border-size-thin) solid
    var(--global-popover-border-color);
  border-radius: var(--global-rounding-small);
  background-color: var(--global-popover-background-color);
  color: var(--global-text-color-900);
  font-size: var(--global-font-size-s);
  line-height: var(--global-line-height-s);
  white-space: nowrap;
  box-shadow: 0px 8px 16px var(--global-overlay-shadow-color);
`;

const copyPreviewBadgeCSS = css`
  padding: 0 var(--global-dimension-size-50);
  border-radius: var(--global-rounding-small);
  background-color: var(--global-color-primary-100);
  color: var(--global-color-primary);
  font-size: var(--global-font-size-xs);
  font-weight: var(--font-weight-heavy);
`;

const workspaceCSS = css`
  flex: 1 1 auto;
  min-height: 0;
  background-color: var(--global-background-color-default);

  // Smooth layout transitions for preset switches & snap-on-release without
  // fighting live pointer dragging.
  [data-group]:not([data-resizing]) > [data-panel] {
    transition: flex-grow 160ms ease-out;
    @media (prefers-reduced-motion: reduce) {
      transition: none;
    }
  }

  [data-tabset] {
    box-sizing: border-box;
    height: 100%;
    display: flex;
    flex-direction: column;
    min-width: 0;
    min-height: 0;
    overflow: hidden;
    background-color: var(--global-background-color-default);
    isolation: isolate;
  }

  [data-tabset-maximized] {
    z-index: var(--global-z-index-local-raised);
  }

  [data-floating-tabset] {
    z-index: var(--global-z-index-local-overlay);
    border: var(--global-border-size-thin) solid
      var(--global-popover-border-color);
    border-radius: var(--global-rounding-medium);
    overflow: hidden;
    box-shadow: 0px 10px 24px var(--global-overlay-shadow-color);

    [data-tabset-header] {
      cursor: grab;
      &:active {
        cursor: grabbing;
      }
    }
  }

  [data-tabset-header] {
    display: flex;
    align-items: stretch;
    flex: none;
    min-height: var(--global-table-header-height);
    box-shadow: inset 0 -1px 0 0 var(--global-border-color-default);
    user-select: none;
    background-color: var(--global-background-color-default);
  }

  [data-tabset-collapsed] [data-tabset-header] {
    box-shadow: none;
  }

  // Vertical side-rail orientation when a collapsible tabset is collapsed in a
  // horizontal split.
  [data-tabset-collapsed][data-tab-placement="left"] [data-tabset-header],
  [data-tabset-collapsed][data-tab-placement="right"] [data-tabset-header] {
    flex-direction: column;
    align-items: center;
    min-height: 0;
    height: 100%;
    width: var(--global-table-header-height);
  }
  [data-tabset-collapsed][data-tab-placement="left"] [data-tab-list],
  [data-tabset-collapsed][data-tab-placement="right"] [data-tab-list] {
    flex-direction: column;
    align-items: center;
    overflow-x: hidden;
    overflow-y: auto;
  }
  [data-tabset-collapsed][data-tab-placement="left"] [data-tab],
  [data-tabset-collapsed][data-tab-placement="right"] [data-tab] {
    writing-mode: vertical-rl;
    padding: var(--global-dimension-size-150) var(--global-dimension-size-75);
    cursor: pointer;

    .playground-workspace__tab-close {
      display: none;
    }
  }
  [data-tabset-collapsed][data-tab-placement="left"] [data-tabset-toolbar],
  [data-tabset-collapsed][data-tab-placement="right"] [data-tabset-toolbar] {
    flex-direction: column;
    padding: var(--global-dimension-size-50) 0;
  }
  [data-tabset-collapsed][data-tab-placement="left"]
    .playground-workspace__toolbar,
  [data-tabset-collapsed][data-tab-placement="right"]
    .playground-workspace__toolbar {
    flex-direction: column;
  }
  [data-tabset-collapsed][data-tab-placement="left"]
    .playground-workspace__collapse-btn
    .icon-wrap {
    transform: rotate(90deg);
  }
  [data-tabset-collapsed][data-tab-placement="right"]
    .playground-workspace__collapse-btn
    .icon-wrap {
    transform: rotate(-90deg);
  }

  [data-tab-list] {
    display: flex;
    flex: 1 1 auto;
    min-width: 0;
    overflow-x: auto;
    scrollbar-width: none;
    &::-webkit-scrollbar {
      display: none;
    }
  }

  [data-tab] {
    position: relative;
    isolation: isolate;
    flex: 0 0 auto;
    display: inline-flex;
    align-items: center;
    gap: var(--global-dimension-size-75);
    padding: var(--global-dimension-size-75) var(--global-dimension-size-150);
    font-size: var(--global-font-size-s);
    line-height: var(--global-line-height-s);
    font-weight: 400;
    color: var(--global-text-color-700);
    white-space: nowrap;
    cursor: grab;
    outline: none;
    transition: color 150ms ease-out;
    -webkit-tap-highlight-color: transparent;

    &:active {
      cursor: grabbing;
    }

    &::before {
      content: "";
      position: absolute;
      inset: var(--global-dimension-size-50);
      border-radius: var(--global-rounding-small);
      transition: background 150ms ease-out;
      z-index: -1;
    }

    &::after {
      content: "";
      position: absolute;
      left: 0;
      right: 0;
      bottom: 0;
      height: 3px;
      border-radius: var(--global-rounding-small);
      background: transparent;
    }

    &:hover,
    &[data-tab-selected] {
      color: var(--global-text-color-900);
    }

    &:hover:not([data-tab-selected])::before {
      background: var(--global-color-primary-50);
    }

    &:focus-visible::before {
      border: var(--focus-ring-thickness) solid var(--focus-ring-color);
    }

    @media (prefers-reduced-motion: reduce) {
      &,
      &::before {
        transition: none;
      }
    }
  }

  [data-tab][data-tab-selected]::after {
    background: var(--global-color-primary);
  }

  [data-tabset-collapsed] [data-tab][data-tab-selected] {
    color: var(--global-text-color-700);
    &::after {
      background: transparent;
    }
  }

  [data-tab][data-tab-dragging] {
    opacity: var(--global-opacity-disabled);
    cursor: grabbing;
  }

  .playground-workspace__tab-close {
    all: unset;
    box-sizing: border-box;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    width: 18px;
    height: 18px;
    margin-left: var(--global-dimension-size-25);
    margin-right: calc(-1 * var(--global-dimension-size-50));
    border-radius: var(--global-rounding-small);
    color: var(--global-text-color-500);
    font-size: var(--global-font-size-s);
    line-height: 1;
    cursor: pointer;
    opacity: 0.55;
    transition:
      opacity 120ms ease-out,
      background-color 120ms ease-out,
      color 120ms ease-out;

    &:hover {
      opacity: 1;
      background-color: var(--hover-background);
      color: var(--global-text-color-900);
    }

    &:focus-visible {
      opacity: 1;
      outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
    }

    &:disabled {
      opacity: var(--global-opacity-disabled);
      cursor: not-allowed;
      &:hover {
        background-color: transparent;
        color: var(--global-text-color-500);
      }
    }
  }

  [data-tab]:hover .playground-workspace__tab-close,
  [data-tab][data-tab-selected] .playground-workspace__tab-close {
    opacity: 0.85;
  }

  [data-tabset-toolbar] {
    display: flex;
    align-items: center;
    flex: none;
    padding-inline: var(--global-dimension-size-50)
      var(--global-dimension-size-100);
  }

  .playground-workspace__toolbar {
    display: flex;
    align-items: center;
    gap: var(--global-dimension-size-25);
  }

  [data-tab-panels] {
    position: relative;
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  [data-tab-content] {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  .playground-workspace__content {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }

  .playground-workspace__slot {
    flex: 1 1 auto;
    min-height: 0;
    display: flex;
    flex-direction: column;
    overflow: auto;
    overscroll-behavior: none;
  }

  [data-scroll="self"] > .playground-workspace__slot {
    overflow: hidden;
  }

  [data-drop-indicator] {
    z-index: var(--global-z-index-local-overlay);
    border: var(--global-border-size-thin) solid var(--global-color-primary);
    background-color: var(--global-color-primary-100);
    transition:
      inset 90ms ease-out,
      width 90ms ease-out,
      height 90ms ease-out;
    pointer-events: none;
    @media (prefers-reduced-motion: reduce) {
      transition: none;
    }
  }

  .playground-workspace__empty {
    flex: 1;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: var(--global-dimension-size-200);
  }
`;
