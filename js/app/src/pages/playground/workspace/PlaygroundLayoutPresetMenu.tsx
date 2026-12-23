import { css } from "@emotion/react";
import { useState } from "react";

import {
  Button,
  Dialog,
  DialogTrigger,
  Flex,
  Icon,
  Icons,
  Popover,
  PopoverArrow,
  Text,
} from "@phoenix/components";

import type {
  PlaygroundWorkspaceMode,
  PlaygroundWorkspacePresetId,
} from "./playgroundWorkspaceModel";
import { PLAYGROUND_WORKSPACE_PRESETS } from "./playgroundWorkspaceModel";

type PlaygroundLayoutPresetMenuProps = {
  activePreset: PlaygroundWorkspacePresetId | "custom";
  workspaceMode: PlaygroundWorkspaceMode;
  showInputs: boolean;
  hiddenToolKinds?: readonly ("inputs" | "output" | "experiment")[];
  onSelectPreset: (presetId: PlaygroundWorkspacePresetId) => void;
  onResetLayout: () => void;
  onRevealToolTab: (kind: "inputs" | "output" | "experiment") => void;
  onOpenNewLauncher: () => void;
  canAddTask: boolean;
};

/**
 * Discoverable IDE layout switcher in the Playground header. Offers visual
 * preset cards, one-click panel reveal, new-pane creation, and layout reset.
 */
export function PlaygroundLayoutPresetMenu({
  activePreset,
  workspaceMode,
  showInputs,
  hiddenToolKinds = [],
  onSelectPreset,
  onResetLayout,
  onRevealToolTab,
  onOpenNewLauncher,
  canAddTask,
}: PlaygroundLayoutPresetMenuProps) {
  const [isOpen, setIsOpen] = useState(false);

  const activeLabel =
    activePreset === "custom"
      ? "Custom layout"
      : (PLAYGROUND_WORKSPACE_PRESETS.find(
          (preset) => preset.id === activePreset
        )?.label ?? "Layout");

  const toolButtons: Array<{
    kind: "inputs" | "output" | "experiment";
    label: string;
  }> =
    workspaceMode === "dataset"
      ? [{ kind: "experiment", label: "Experiment" }]
      : showInputs
        ? [
            { kind: "inputs", label: "Inputs" },
            { kind: "output", label: "Output" },
          ]
        : [{ kind: "output", label: "Output" }];

  const hiddenToolSet = new Set(hiddenToolKinds);
  const hiddenToolButtons = toolButtons.filter((tool) =>
    hiddenToolSet.has(tool.kind)
  );

  return (
    <Flex direction="row" gap="size-75" alignItems="center">
      {hiddenToolButtons.map((tool) => (
        <Button
          key={tool.kind}
          size="S"
          variant="quiet"
          leadingVisual={<Icon svg={<Icons.Plus />} />}
          onPress={() => onRevealToolTab(tool.kind)}
        >
          {tool.label}
        </Button>
      ))}
      <DialogTrigger isOpen={isOpen} onOpenChange={setIsOpen}>
        <Button
          size="S"
          aria-label={`Workspace layout presets: ${activeLabel}`}
          leadingVisual={
            <PresetMiniIcon
              presetId={
                activePreset === "custom" ? "side-by-side" : activePreset
              }
              workspaceMode={workspaceMode}
              size="sm"
            />
          }
          trailingVisual={<Icon svg={<Icons.ChevronDown />} />}
        >
          {activeLabel}
        </Button>
        <Popover placement="bottom end">
          <PopoverArrow />
          <Dialog aria-label="Workspace layout presets">
            <div css={popoverContentCSS}>
              <Flex
                direction="row"
                justifyContent="space-between"
                alignItems="center"
                gap="size-100"
              >
                <Text weight="heavy" size="S">
                  Workspace layout
                </Text>
                <Button
                  size="S"
                  variant="quiet"
                  leadingVisual={<Icon svg={<Icons.Refresh />} />}
                  onPress={() => {
                    onResetLayout();
                    setIsOpen(false);
                  }}
                >
                  Reset
                </Button>
              </Flex>

              <div
                css={presetGridCSS}
                role="radiogroup"
                aria-label="Workspace layout presets"
              >
                {PLAYGROUND_WORKSPACE_PRESETS.map((preset, index) => {
                  const isSelected = activePreset === preset.id;
                  return (
                    <button
                      key={preset.id}
                      type="button"
                      role="radio"
                      aria-checked={isSelected}
                      tabIndex={
                        isSelected || (activePreset === "custom" && index === 0)
                          ? 0
                          : -1
                      }
                      css={presetCardCSS}
                      data-selected={isSelected || undefined}
                      onClick={() => {
                        onSelectPreset(preset.id);
                        setIsOpen(false);
                      }}
                      onKeyDown={(event) => {
                        const count = PLAYGROUND_WORKSPACE_PRESETS.length;
                        let nextIndex: number | null = null;
                        if (
                          event.key === "ArrowRight" ||
                          event.key === "ArrowDown"
                        ) {
                          nextIndex = (index + 1) % count;
                        } else if (
                          event.key === "ArrowLeft" ||
                          event.key === "ArrowUp"
                        ) {
                          nextIndex = (index - 1 + count) % count;
                        }
                        if (nextIndex == null) {
                          return;
                        }
                        event.preventDefault();
                        const nextPreset =
                          PLAYGROUND_WORKSPACE_PRESETS[nextIndex];
                        onSelectPreset(nextPreset.id);
                        const radios =
                          event.currentTarget.parentElement?.querySelectorAll<HTMLButtonElement>(
                            '[role="radio"]'
                          );
                        radios?.[nextIndex]?.focus();
                      }}
                    >
                      <PresetMiniIcon
                        presetId={preset.id}
                        workspaceMode={workspaceMode}
                        size="lg"
                      />
                      <span css={presetCardTitleCSS}>{preset.label}</span>
                      <span css={presetCardDescriptionCSS}>
                        {preset.description}
                      </span>
                    </button>
                  );
                })}
              </div>

              <div css={panelsBarCSS}>
                <Text size="XS" color="text-700" weight="heavy">
                  Jump to panel
                </Text>
                <Flex direction="row" gap="size-75" wrap="wrap">
                  {toolButtons.map((tool) => {
                    const isHidden = hiddenToolSet.has(tool.kind);
                    return (
                      <Button
                        key={tool.kind}
                        size="S"
                        variant={isHidden ? "default" : "quiet"}
                        leadingVisual={
                          isHidden ? <Icon svg={<Icons.Plus />} /> : undefined
                        }
                        onPress={() => {
                          onRevealToolTab(tool.kind);
                          setIsOpen(false);
                        }}
                      >
                        {isHidden ? `Show ${tool.label}` : tool.label}
                      </Button>
                    );
                  })}
                  {canAddTask ? (
                    <Button
                      size="S"
                      variant="quiet"
                      leadingVisual={<Icon svg={<Icons.Plus />} />}
                      onPress={() => {
                        onOpenNewLauncher();
                        setIsOpen(false);
                      }}
                    >
                      New pane
                    </Button>
                  ) : null}
                </Flex>
              </div>

              <Text size="XS" color="text-500">
                Drag tabs to split or dock · Hold{" "}
                {getDuplicateDragModifierKey()} while dragging a task to
                duplicate · Press Ctrl+M on a tab to move with keyboard
              </Text>
            </div>
          </Dialog>
        </Popover>
      </DialogTrigger>
    </Flex>
  );
}

function getDuplicateDragModifierKey(): "Option" | "Ctrl" {
  if (typeof navigator === "undefined") {
    return "Ctrl";
  }
  return /Mac|iPhone|iPad|iPod/i.test(navigator.platform || navigator.userAgent)
    ? "Option"
    : "Ctrl";
}

/** Crisp miniature wireframe preview for each workspace layout preset. */
function PresetMiniIcon({
  presetId,
  workspaceMode,
  size,
}: {
  presetId: PlaygroundWorkspacePresetId;
  workspaceMode: PlaygroundWorkspaceMode;
  size: "sm" | "lg";
}) {
  const width = size === "sm" ? 16 : 56;
  const height = size === "sm" ? 14 : 36;
  const rx = size === "sm" ? 1.5 : 3;

  return (
    <svg
      width={width}
      height={height}
      viewBox="0 0 56 36"
      fill="none"
      aria-hidden="true"
      css={miniIconCSS}
    >
      <rect
        x="1"
        y="1"
        width="54"
        height="34"
        rx={rx + 1}
        stroke="currentColor"
        strokeWidth={size === "sm" ? 3 : 1.5}
        opacity="0.35"
      />
      {presetId === "side-by-side" ? (
        workspaceMode === "dataset" ? (
          <>
            <rect
              x="4"
              y="4"
              width="21"
              height="28"
              rx={rx}
              fill="currentColor"
              opacity="0.85"
            />
            <rect
              x="28"
              y="4"
              width="24"
              height="28"
              rx={rx}
              fill="currentColor"
              opacity="0.35"
            />
          </>
        ) : (
          <>
            <rect
              x="4"
              y="4"
              width="27"
              height="28"
              rx={rx}
              fill="currentColor"
              opacity="0.85"
            />
            <rect
              x="34"
              y="4"
              width="18"
              height="10"
              rx={rx}
              fill="currentColor"
              opacity="0.35"
            />
            <rect
              x="34"
              y="17"
              width="18"
              height="15"
              rx={rx}
              fill="currentColor"
              opacity="0.5"
            />
          </>
        )
      ) : null}
      {presetId === "compare" ? (
        <>
          <rect
            x="4"
            y="4"
            width="23"
            height="17"
            rx={rx}
            fill="currentColor"
            opacity="0.85"
          />
          <rect
            x="29"
            y="4"
            width="23"
            height="17"
            rx={rx}
            fill="currentColor"
            opacity="0.65"
          />
          <rect
            x="4"
            y="24"
            width="48"
            height="8"
            rx={rx}
            fill="currentColor"
            opacity="0.35"
          />
        </>
      ) : null}
      {presetId === "stacked" ? (
        workspaceMode === "dataset" ? (
          <>
            <rect
              x="4"
              y="4"
              width="48"
              height="13"
              rx={rx}
              fill="currentColor"
              opacity="0.85"
            />
            <rect
              x="4"
              y="20"
              width="48"
              height="12"
              rx={rx}
              fill="currentColor"
              opacity="0.38"
            />
          </>
        ) : (
          <>
            <rect
              x="4"
              y="4"
              width="48"
              height="12"
              rx={rx}
              fill="currentColor"
              opacity="0.85"
            />
            <rect
              x="4"
              y="18"
              width="48"
              height="5"
              rx={rx}
              fill="currentColor"
              opacity="0.3"
            />
            <rect
              x="4"
              y="25"
              width="48"
              height="7"
              rx={rx}
              fill="currentColor"
              opacity="0.48"
            />
          </>
        )
      ) : null}
      {presetId === "focus" ? (
        <>
          <rect
            x="4"
            y="4"
            width="48"
            height="23"
            rx={rx}
            fill="currentColor"
            opacity="0.85"
          />
          <rect
            x="4"
            y="29"
            width="48"
            height="3"
            rx={1.5}
            fill="currentColor"
            opacity="0.35"
          />
        </>
      ) : null}
    </svg>
  );
}

const miniIconCSS = css`
  flex: none;
  color: var(--global-color-primary);
`;

const popoverContentCSS = css`
  width: 360px;
  padding: var(--global-dimension-size-200);
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-150);
`;

const presetGridCSS = css`
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: var(--global-dimension-size-100);
`;

const presetCardCSS = css`
  all: unset;
  box-sizing: border-box;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: var(--global-dimension-size-50);
  padding: var(--global-dimension-size-125);
  border: var(--global-border-size-thin) solid
    var(--global-border-color-default);
  border-radius: var(--global-rounding-medium);
  background-color: var(--global-background-color-default);
  cursor: pointer;
  transition:
    border-color 150ms ease-out,
    background-color 150ms ease-out;

  &:hover {
    border-color: var(--global-color-primary);
    background-color: var(--global-color-primary-50);
  }

  &[data-selected] {
    border-color: var(--global-color-primary);
    background-color: var(--global-color-primary-50);
    box-shadow: inset 0 0 0 1px var(--global-color-primary);
  }

  &:focus-visible {
    outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
    outline-offset: var(--focus-ring-offset);
  }
`;

const presetCardTitleCSS = css`
  font-size: var(--global-font-size-s);
  font-weight: var(--font-weight-heavy);
  color: var(--global-text-color-900);
`;

const presetCardDescriptionCSS = css`
  font-size: var(--global-font-size-xs);
  line-height: 1.35;
  color: var(--global-text-color-700);
`;

const panelsBarCSS = css`
  display: flex;
  flex-direction: column;
  gap: var(--global-dimension-size-75);
  padding-top: var(--global-dimension-size-100);
  border-top: var(--global-border-size-thin) solid
    var(--global-border-color-default);
`;
