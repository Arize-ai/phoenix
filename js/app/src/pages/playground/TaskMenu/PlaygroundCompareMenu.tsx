import { css } from "@emotion/react";
import { useDeferredValue, useState, useTransition } from "react";
import { useFilter } from "react-aria-components";

import { Button, Icon, Icons, Popover, Select } from "@phoenix/components";
import { usePlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import type { PlaygroundTaskType } from "@phoenix/store/playground";
import { getPlaygroundMode } from "@phoenix/store/playground";

import { NUM_MAX_PLAYGROUND_INSTANCES } from "../constants";
import {
  DUPLICATE_SECTION,
  getTaskMenuTabs,
  parseTaskMenuKey,
} from "./taskMenuItems";
import { TaskMenuList } from "./TaskMenuList";
import { useTaskMenuOptions } from "./useTaskMenuOptions";

/**
 * Adds a task to compare against: a duplicate of the first task, a saved
 * prompt, decision or evaluator of the page's mode, or a new draft of one.
 * The mode is fixed here because the new task always joins an existing one;
 * a task page offers prompts and decisions, so either can be compared with
 * the other.
 */
export function PlaygroundCompareMenu() {
  const addInstance = usePlaygroundContext((state) => state.addInstance);

  const mode = usePlaygroundContext((state) =>
    getPlaygroundMode(state.instances)
  );

  const isFull = usePlaygroundContext(
    (state) => state.instances.length >= NUM_MAX_PLAYGROUND_INSTANCES
  );

  const isRunning = usePlaygroundContext((state) =>
    state.instances.some((instance) => instance.activeRunId != null)
  );

  // The tab shown; the first instance's type, as Compare most likely
  // adds another of it.
  const firstTaskType = usePlaygroundContext(
    (state) => state.instances[0]?.task.type ?? "prompt"
  );
  const [selectedTaskType, setSelectedTaskType] =
    useState<PlaygroundTaskType>(firstTaskType);

  // Bumped on every opening, so evaluators saved since then show.
  const [openCount, setOpenCount] = useState(0);
  const hasOpened = openCount > 0;
  const [isLoadingOptions, startLoadingOptions] = useTransition();
  const [search, setSearch] = useState("");
  const deferredSearch = useDeferredValue(search);
  const { contains } = useFilter({ sensitivity: "base" });

  const { promptItems, decisions, evaluators } = useTaskMenuOptions({
    includePrompts: hasOpened && mode === "task",
    includeDecisions: hasOpened && mode === "task",
    includeEvaluators: hasOpened && mode === "evaluator",
    search: deferredSearch,
    evaluatorsFetchKey: openCount,
  });

  // Locked to the page's mode: a task page has a tab each for prompts and
  // decisions, a evaluator page one list without a tab strip, the duplicate
  // action ahead of either.
  const tabs = getTaskMenuTabs({
    mode,
    isLocked: true,
    prompts: promptItems,
    decisions,
    evaluators,
    search: deferredSearch,
    matches: contains,
  });

  const buttonLabel = mode === "evaluator" ? "Add evaluator" : "Add task";

  return (
    <Select
      aria-label={buttonLabel}
      size="S"
      value={null}
      isDisabled={isFull || isRunning}
      onOpenChange={(isOpen) => {
        if (isOpen) {
          startLoadingOptions(() => setOpenCount((count) => count + 1));
        }
      }}
      onChange={(key) => {
        const source =
          key == null ? null : parseTaskMenuKey(String(key), promptItems);

        if (source) addInstance(source);
      }}
      css={compareSelectCSS}
    >
      <Button size="S" leadingVisual={<Icon svg={<Icons.PlusCircle />} />}>
        {buttonLabel}
      </Button>
      <Popover placement="bottom end">
        <TaskMenuList
          tabs={tabs}
          selectedTaskType={selectedTaskType}
          onSelectedTaskTypeChange={setSelectedTaskType}
          leadingSections={[DUPLICATE_SECTION]}
          search={search}
          onSearchChange={setSearch}
          isLoading={isLoadingOptions}
        />
      </Popover>
    </Select>
  );
}

// A Select styles its trigger as a field (tighter right padding for a chevron
// and an active field border on hover); Add task is a plain small button.
const compareSelectCSS = css`
  button[data-size="S"][data-childless="false"] {
    width: auto;
    justify-content: center;
    gap: var(--global-dimension-size-100);
    padding-right: var(--global-dimension-size-100);

    &:not([data-disabled="true"]) {
      &[data-pressed],
      &:hover {
        --button-border-color: var(--global-input-field-border-color);
      }
    }
  }
`;
