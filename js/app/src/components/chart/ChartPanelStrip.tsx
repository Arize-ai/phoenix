import { css } from "@emotion/react";
import { useEvent, useResizeObserver } from "@react-aria/utils";
import type { ReactNode, RefObject } from "react";
import { useEffect, useState } from "react";

import { Skeleton, View } from "@phoenix/components";
import { useHorizontalOverflow } from "@phoenix/components/core/tabs/useHorizontalOverflow";

import { CHART_MIN_WIDTH } from "./ChartPanel";
import type { VisiblePanelRange } from "./chartPanelStripPosition";
import { getVisiblePanelRange } from "./chartPanelStripPosition";

/** The gap between panels, in sync with `--global-dimension-size-100` */
const CHART_GAP = 8;

/** The width of the edge fades, in sync with `--global-dimension-size-300` */
const FADE_WIDTH = "var(--global-dimension-size-300)";

/** The width the strip needs to show every panel at its minimum width */
function getRequiredWidth(chartCount: number): number {
  return chartCount * CHART_MIN_WIDTH + (chartCount - 1) * CHART_GAP;
}

const chartPanelStripCSS = (chartCount: number) => css`
  display: flex;
  flex-direction: column;
  height: 100%;
  /* Sized so the scroller below can ask whether the panels still fit */
  container-type: inline-size;

  .chart-panel-strip__scroller {
    display: flex;
    flex: 1 1 auto;
    min-height: 0;
    /* Let hover UI (e.g. tall chart tooltips) escape the short strip instead
       of being clipped at its bottom edge */
    overflow: visible;
    border-radius: var(--global-rounding-medium);

    &:focus-visible {
      outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
      outline-offset: var(--global-border-size-thin);
    }
  }

  .chart-panel-strip__grid {
    /* Fills the strip when the panels fit and holds its minimum width — the
       width the scroller then scrolls — when they do not */
    flex: 1 0 auto;
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: minmax(${CHART_MIN_WIDTH}px, 1fr);
    gap: ${CHART_GAP}px;
    height: 100%;
  }

  /* Fades pinned to the scroller's edges, marking the panels scrolled out of
     view on that side. They take no layout width of their own (negative
     margins) and never intercept a scroll or a hover. */
  .chart-panel-strip__fade {
    position: sticky;
    flex: none;
    width: ${FADE_WIDTH};
    opacity: 0;
    pointer-events: none;
    z-index: 1;
    transition: opacity 150ms ease-out;

    @media (prefers-reduced-motion: reduce) {
      transition: none;
    }
  }

  .chart-panel-strip__fade--start {
    left: 0;
    margin-right: calc(-1 * ${FADE_WIDTH});
    background: linear-gradient(
      to right,
      var(--global-background-color-default),
      transparent
    );
  }

  .chart-panel-strip__fade--end {
    right: 0;
    margin-left: calc(-1 * ${FADE_WIDTH});
    background: linear-gradient(
      to left,
      var(--global-background-color-default),
      transparent
    );
  }

  .chart-panel-strip__scroller[data-overflow-start="true"]
    .chart-panel-strip__fade--start,
  .chart-panel-strip__scroller[data-overflow-end="true"]
    .chart-panel-strip__fade--end {
    opacity: 1;
  }

  /* Past the point where the panels no longer fit side by side, the strip
     scrolls rather than squeezing them below a readable width. Scrolling
     needs a clipping box, which costs tooltips their room to escape — a
     trade only made at widths where the charts would be unreadable anyway. */
  @container (width < ${getRequiredWidth(chartCount)}px) {
    .chart-panel-strip__scroller {
      overflow-x: auto;
      /* Clipped either way once scrolling; keeps a tall tooltip from also
         adding a vertical scrollbar */
      overflow-y: hidden;
    }
  }

  .chart-panel-strip__position {
    display: flex;
    flex: none;
    justify-content: center;
    gap: var(--global-dimension-size-50);
    padding-top: var(--global-dimension-size-50);
  }

  .chart-panel-strip__position-dot {
    all: unset;
    box-sizing: border-box;
    width: var(--global-dimension-size-75);
    height: var(--global-dimension-size-75);
    border-radius: 50%;
    background-color: var(--global-color-gray-300);
    cursor: pointer;

    &[data-in-view="true"] {
      background-color: var(--global-color-gray-700);
    }
  }
`;

/**
 * Tracks which panels of the strip's scroller are in view, re-measuring on
 * scroll, on resize, and after every commit (panels added or removed).
 */
function useVisiblePanelRange({
  scrollerRef,
  chartCount,
}: {
  scrollerRef: RefObject<HTMLDivElement | null>;
  chartCount: number;
}): VisiblePanelRange & { isOverflowing: boolean } {
  const [position, setPosition] = useState<
    VisiblePanelRange & { isOverflowing: boolean }
  >({ firstIndex: 0, lastIndex: chartCount - 1, isOverflowing: false });

  const update = () => {
    const scroller = scrollerRef.current;
    if (!scroller) {
      return;
    }
    const { scrollLeft, scrollWidth, clientWidth } = scroller;
    const range = getVisiblePanelRange({
      scrollLeft,
      viewportWidth: clientWidth,
      contentWidth: scrollWidth,
      panelCount: chartCount,
      gap: CHART_GAP,
    });
    const isOverflowing = scrollWidth - clientWidth > 1;
    setPosition((previous) =>
      previous.firstIndex === range.firstIndex &&
      previous.lastIndex === range.lastIndex &&
      previous.isOverflowing === isOverflowing
        ? previous
        : { ...range, isOverflowing }
    );
  };

  useEvent(scrollerRef, "scroll", update);
  useResizeObserver({ ref: scrollerRef, onResize: update });
  useEffect(() => {
    update();
  });

  return position;
}

/** The height a chart panel strip reads well at, shared by every placement. */
export const CHART_PANEL_STRIP_DEFAULT_HEIGHT_PIXELS = 230;

/**
 * The horizontal strip of chart panels shown above a table (project spans,
 * traces and sessions, dataset experiments, or evaluators). Panels share the
 * available width evenly down to {@link CHART_MIN_WIDTH}, after which the
 * strip scrolls horizontally so every chart stays readable. While it scrolls,
 * it fades the edges that have panels past them and shows a row of dots, one
 * per panel, marking how many there are and which are in view; a dot scrolls
 * its panel into view, and the scroller takes focus so arrow keys scroll it.
 * Fills its container; page gutters belong to the caller's layout.
 */
export function ChartPanelStrip({
  chartCount,
  children,
}: {
  /** How many chart panels `children` renders */
  chartCount: number;
  children: ReactNode;
}) {
  const {
    ref: scrollerRef,
    hasOverflowAtStart,
    hasOverflowAtEnd,
  } = useHorizontalOverflow();
  const { firstIndex, lastIndex, isOverflowing } = useVisiblePanelRange({
    scrollerRef,
    chartCount,
  });

  const scrollPanelIntoView = (panelIndex: number) => {
    const panel = scrollerRef.current?.querySelector(".chart-panel-strip__grid")
      ?.children[panelIndex];
    const prefersReducedMotion = window.matchMedia(
      "(prefers-reduced-motion: reduce)"
    ).matches;
    panel?.scrollIntoView({
      behavior: prefersReducedMotion ? "auto" : "smooth",
      block: "nearest",
      inline: "nearest",
    });
  };

  return (
    <View height="100%" overflow="visible" position="relative" zIndex={2}>
      <div css={chartPanelStripCSS(chartCount)}>
        <div
          ref={scrollerRef}
          className="chart-panel-strip__scroller"
          // useHorizontalOverflow only measures horizontal lists
          data-orientation="horizontal"
          data-overflow-start={hasOverflowAtStart}
          data-overflow-end={hasOverflowAtEnd}
          {...(isOverflowing
            ? {
                role: "region",
                "aria-label": `Charts, ${firstIndex + 1}${
                  lastIndex > firstIndex ? `–${lastIndex + 1}` : ""
                } of ${chartCount} in view`,
                tabIndex: 0,
              }
            : {})}
        >
          <div
            className="chart-panel-strip__fade chart-panel-strip__fade--start"
            aria-hidden
          />
          <div className="chart-panel-strip__grid">{children}</div>
          <div
            className="chart-panel-strip__fade chart-panel-strip__fade--end"
            aria-hidden
          />
        </div>
        {isOverflowing ? (
          // Pointer-only shortcut: keyboard users scroll the focused strip
          // with arrow keys, so the dots stay out of the tab order and the
          // accessibility tree, and the strip's label carries the position.
          <div className="chart-panel-strip__position" aria-hidden>
            {Array.from({ length: chartCount }, (_, panelIndex) => (
              <button
                key={panelIndex}
                type="button"
                tabIndex={-1}
                className="chart-panel-strip__position-dot"
                data-in-view={
                  panelIndex >= firstIndex && panelIndex <= lastIndex
                }
                onClick={() => scrollPanelIntoView(panelIndex)}
              />
            ))}
          </div>
        ) : null}
      </div>
    </View>
  );
}

/**
 * A loading placeholder for a {@link ChartPanelStrip}: one skeleton block
 * inset by the strip's gutters. It also stops short of the strip's bottom
 * edge, so the block reads apart from the skeleton of the content below,
 * which stays where the loaded content will stand.
 */
export function ChartPanelStripSkeleton() {
  return (
    <View
      paddingStart="size-200"
      paddingEnd="size-200"
      paddingTop="size-100"
      paddingBottom="size-100"
      height="100%"
    >
      <Skeleton height="100%" borderRadius="medium" />
    </View>
  );
}
