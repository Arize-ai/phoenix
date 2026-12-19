import { css } from "@emotion/react";

import { EdgeFade, Skeleton } from "@phoenix/components";

import type { PlaygroundWorkspaceMode } from "./workspace/playgroundWorkspaceModel";
import { readSavedPresetId } from "./workspace/playgroundWorkspacePersistence";

const playgroundPageSkeletonCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
  .playground-page-skeleton__header {
    flex: none;
    display: flex;
    justify-content: space-between;
    align-items: center;
    padding: var(--global-dimension-size-200);
  }
  .playground-page-skeleton__panels {
    flex: 1 1 auto;
    display: flex;
    gap: var(--global-dimension-size-100);
    min-height: 0;
    padding: 0 var(--global-dimension-size-100) var(--global-dimension-size-100);
  }
  .playground-page-skeleton__panels[data-orientation="horizontal"] {
    flex-direction: row;
  }
  .playground-page-skeleton__panels[data-orientation="vertical"] {
    flex-direction: column;
  }
  .playground-page-skeleton__panel {
    flex: 1 1 0;
    min-width: 0;
    min-height: 0;
  }
`;

type PlaygroundPageSkeletonProps = {
  workspaceMode: PlaygroundWorkspaceMode;
};

/**
 * A loading placeholder for the playground workspace: the page header, then
 * panes matching the active workspace mode's saved or default preset
 * (side-by-side columns in manual mode, stacked rows in dataset mode).
 */
export function PlaygroundPageSkeleton({
  workspaceMode,
}: PlaygroundPageSkeletonProps) {
  const presetId = readSavedPresetId(workspaceMode);
  const orientation =
    presetId === "stacked" ||
    presetId === "compare" ||
    (presetId === "custom" && workspaceMode === "dataset")
      ? "vertical"
      : "horizontal";

  return (
    <div
      role="status"
      aria-label="loading"
      css={playgroundPageSkeletonCSS}
      className="playground-page-skeleton"
    >
      <div className="playground-page-skeleton__header" aria-hidden>
        <Skeleton
          width="var(--global-dimension-size-1600)"
          height="var(--global-dimension-size-300)"
        />
        <Skeleton
          width="var(--global-dimension-size-3600)"
          height="var(--global-button-height-s)"
        />
      </div>
      <EdgeFade
        edge="bottom"
        className="playground-page-skeleton__panels"
        data-orientation={orientation}
        aria-hidden
      >
        <Skeleton
          className="playground-page-skeleton__panel"
          style={{ flexGrow: orientation === "horizontal" ? 58 : 54 }}
          borderRadius="medium"
        />
        <Skeleton
          className="playground-page-skeleton__panel"
          style={{ flexGrow: orientation === "horizontal" ? 42 : 46 }}
          borderRadius="medium"
        />
      </EdgeFade>
    </div>
  );
}
