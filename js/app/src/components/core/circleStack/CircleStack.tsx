import { css } from "@emotion/react";
import type { ReactNode } from "react";

/**
 * The most circles a stack draws, counting the one that says how many items
 * are left out.
 */
const MAX_STACKED_CIRCLES = 4;

const circleStackCSS = css`
  display: flex;
  flex: none;
  align-items: center;

  .circle-stack__circle {
    display: flex;
    flex: none;
    align-items: center;
    justify-content: center;
    box-sizing: border-box;
    min-width: var(--global-dimension-size-350);
    height: var(--global-dimension-size-350);
    border-radius: var(--global-rounding-full);
    background-color: var(--global-color-gray-200);
    color: var(--global-text-color-900);
    /* The ring separates a circle from the one it overlaps, so it is the
       color of the page behind the stack. */
    box-shadow: 0 0 0 var(--global-border-size-thick)
      var(--global-background-color-default);
  }

  .circle-stack__circle + .circle-stack__circle {
    margin-left: calc(-1 * var(--global-dimension-size-50));
  }

  /* A logo this small keeps its corners clear of the next circle's ring. */
  .circle-stack__circle svg {
    display: block;
    width: var(--global-dimension-size-175);
    height: var(--global-dimension-size-175);
  }

  .circle-stack__circle--overflow {
    padding: 0 var(--global-dimension-size-50);
    font-size: var(--global-font-size-xxs);
    font-weight: 600;
    color: var(--global-text-color-700);
  }
`;

export type CircleStackItem = {
  id: string;
  /** Names the item to assistive technology. */
  label: string;
  /** A logo, an icon or a 28px picture. */
  visual: ReactNode;
};

/**
 * Overlapping circles that show who or what is in a small set: people,
 * providers or tools. It draws up to {@link MAX_STACKED_CIRCLES} circles; when
 * there are more items, the last circle counts the rest.
 */
export function CircleStack({
  items,
  numItems = items.length,
}: {
  items: readonly CircleStackItem[];
  /**
   * The size of the whole set, when `items` holds only the first of them.
   * @default items.length
   */
  numItems?: number;
}) {
  const visibleItems = items.slice(
    0,
    numItems > MAX_STACKED_CIRCLES
      ? MAX_STACKED_CIRCLES - 1
      : MAX_STACKED_CIRCLES
  );
  const numHiddenItems = numItems - visibleItems.length;
  const visibleLabels = visibleItems.map((item) => item.label).join(", ");
  return (
    <span
      className="circle-stack"
      css={circleStackCSS}
      role="img"
      aria-label={
        numHiddenItems > 0
          ? `${visibleLabels} and ${numHiddenItems} more`
          : visibleLabels
      }
    >
      {visibleItems.map((item) => (
        <span key={item.id} className="circle-stack__circle">
          {item.visual}
        </span>
      ))}
      {numHiddenItems > 0 ? (
        <span className="circle-stack__circle circle-stack__circle--overflow">
          +{numHiddenItems}
        </span>
      ) : null}
    </span>
  );
}
