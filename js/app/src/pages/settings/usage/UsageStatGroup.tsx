import { css } from "@emotion/react";
import type { ReactNode } from "react";

const usageStatGroupCSS = css`
  // Clips the left, right and bottom edges only, so a chart tooltip in a stat
  // can rise above the group.
  clip-path: inset(-100vh 0 0 0);

  .usage-stat-group__stats {
    display: flex;
    flex-wrap: wrap;
    // The stats draw their left and bottom lines. The negative margin hides
    // the lines on the group's own left and bottom edges at any wrap.
    margin: 0 0 -1px -1px;
  }

  .usage-stat-group__stats > * {
    flex: 1 1 var(--global-dimension-size-2000);
    box-sizing: border-box;
    padding: var(--global-dimension-size-200);
    border-left: 1px solid var(--global-border-color-default);
    border-bottom: 1px solid var(--global-border-color-default);
  }
`;

/**
 * Usage figures side by side with a line between them. The figures wrap to
 * more rows on a narrow screen.
 */
export function UsageStatGroup({ children }: { children: ReactNode }) {
  return (
    <div className="usage-stat-group" css={usageStatGroupCSS}>
      <div className="usage-stat-group__stats">{children}</div>
    </div>
  );
}
