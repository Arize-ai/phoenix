import { css } from "@emotion/react";
import type { PropsWithChildren } from "react";

import { useHorizontalScrollportWidth } from "./useHorizontalScrollportWidth";

const cellCSS = css`
  padding: 0 !important;
`;

const contentCSS = css`
  position: sticky;
  left: 0;
  width: min(100%, var(--table-empty-scrollport-width, 100%));
  box-sizing: border-box;
  text-align: center;
  padding: var(--global-dimension-size-500);
`;

/**
 * The cell spans the full table so the header keeps scrolling horizontally,
 * while the content sticks to the visible area so a wide table never pushes
 * it off-screen.
 */
export function TableEmptyWrap({
  children,
  colSpan = 100,
}: PropsWithChildren<{ colSpan?: number }>) {
  const { ref, scrollportWidth } =
    useHorizontalScrollportWidth<HTMLDivElement>();
  return (
    <tbody className="is-empty">
      <tr>
        <td colSpan={colSpan} css={cellCSS}>
          <div
            ref={ref}
            css={contentCSS}
            style={
              scrollportWidth === null
                ? undefined
                : {
                    ["--table-empty-scrollport-width" as string]: `${scrollportWidth}px`,
                  }
            }
          >
            {children}
          </div>
        </td>
      </tr>
    </tbody>
  );
}
