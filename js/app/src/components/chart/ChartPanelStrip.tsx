import { css } from "@emotion/react";
import {
  useEvent,
  useLayoutEffect,
  useResizeObserver,
} from "@react-aria/utils";
import type { ReactNode, RefObject } from "react";
import { useRef, useState } from "react";

import { Skeleton, View } from "@phoenix/components";

import { CHART_MIN_WIDTH } from "./ChartPanel";
import {
  getOverflowingPanelWidth,
  getVisiblePanelRange,
} from "./chartPanelStripPosition";

/** The gap between panels, in sync with `--global-dimension-size-100` */
const CHART_GAP = 8;

/** How much of the next panel shows past the gap while the strip scrolls */
const CHART_PEEK_WIDTH = 16;

/** Below this many panels the peek alone shows there is more to scroll to */
const MIN_PANELS_FOR_POSITION_MARKS = 3;

/** The page gutter, in sync with `--global-dimension-size-200` */
const PAGE_GUTTER = 16;

const chartPanelStripCSS = css`
  display: flex;
  flex-direction: column;
  height: 100%;

  .chart-panel-strip__scroller {
    display: flex;
    flex: 1 1 auto;
    min-height: 0;
    /* Let hover UI (e.g. tall chart tooltips) escape the short strip instead
       of being clipped at its bottom edge */
    overflow: visible;

    &:focus-visible {
      outline: var(--focus-ring-thickness) solid var(--focus-ring-color);
      outline-offset: var(--global-border-size-thin);
    }

    /* Scrolling needs a clipping box, which costs tooltips their room to
       escape — a trade only made once the panels no longer fit side by side
       at a readable width. */
    &[data-overflowing="true"] {
      overflow-x: auto;
      /* Clipped either way once scrolling; keeps a tall tooltip from also
         adding a vertical scrollbar */
      overflow-y: hidden;
    }
  }

  .chart-panel-strip__grid {
    /* Fills the strip when the panels fit and holds its full width — the
       width the scroller then scrolls — when they do not */
    flex: 1 0 auto;
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: minmax(${CHART_MIN_WIDTH}px, 1fr);
    gap: ${CHART_GAP}px;
    height: 100%;
  }

  .chart-panel-strip__position {
    display: flex;
    flex: none;
    justify-content: center;
    gap: var(--global-dimension-size-50);
    /* The marks' hit area reaches up into the space above the strip, so the
       bars sit where the panels' top edge would be without them */
    margin-top: -3px;
    padding-bottom: 3px;
  }

  /* With 16px free above, the marks sit entirely in it and the panels keep
     their place: 8px above the bars, 6px between them and the panels */
  &[data-marks-above="true"] .chart-panel-strip__position {
    margin-top: -11px;
  }

  .chart-panel-strip__position-mark {
    all: unset;
    box-sizing: content-box;
    width: var(--global-dimension-size-300);
    height: 2px;
    /* A taller hit area than the mark it draws */
    padding-block: 3px;
    background-clip: content-box;
    border-radius: var(--global-rounding-xsmall);
    background-color: var(--global-color-gray-200);
    cursor: pointer;

    &[data-in-view="true"] {
      background-color: var(--global-color-gray-400);
    }
  }
`;

type StripLayout = {
  /** Each panel's width while the strip scrolls; null while they all fit */
  overflowingPanelWidth: number | null;
  firstVisibleIndex: number;
  lastVisibleIndex: number;
};

/**
 * Sizes the strip's panels for its width and tracks which of them are in
 * view, re-measuring on scroll, on resize, and after every commit (panels
 * added or removed).
 */
function useStripLayout({
  scrollerRef,
  chartCount,
  gutter,
}: {
  scrollerRef: RefObject<HTMLDivElement | null>;
  chartCount: number;
  gutter: number;
}): StripLayout {
  const [layout, setLayout] = useState<StripLayout>({
    overflowingPanelWidth: null,
    firstVisibleIndex: 0,
    lastVisibleIndex: chartCount - 1,
  });

  const update = () => {
    const scroller = scrollerRef.current;
    // A strip not laid out yet (or in a hidden tab) has no width to size for
    if (!scroller || scroller.clientWidth === 0) {
      return;
    }
    const { scrollLeft, clientWidth } = scroller;
    const overflowingPanelWidth = getOverflowingPanelWidth({
      stripWidth: clientWidth,
      panelCount: chartCount,
      minPanelWidth: CHART_MIN_WIDTH,
      gap: CHART_GAP,
      peekWidth: CHART_PEEK_WIDTH,
      gutter,
    });
    const contentWidth =
      overflowingPanelWidth == null
        ? clientWidth
        : 2 * gutter +
          chartCount * overflowingPanelWidth +
          (chartCount - 1) * CHART_GAP;
    const { firstIndex, lastIndex } = getVisiblePanelRange({
      scrollLeft,
      viewportWidth: clientWidth,
      contentWidth,
      panelCount: chartCount,
      gap: CHART_GAP,
      gutter,
    });
    setLayout((previous) =>
      previous.overflowingPanelWidth === overflowingPanelWidth &&
      previous.firstVisibleIndex === firstIndex &&
      previous.lastVisibleIndex === lastIndex
        ? previous
        : {
            overflowingPanelWidth,
            firstVisibleIndex: firstIndex,
            lastVisibleIndex: lastIndex,
          }
    );
  };

  useEvent(scrollerRef, "scroll", update);
  useResizeObserver({ ref: scrollerRef, onResize: update });
  // Before paint, so the first frame already has the peeking layout
  useLayoutEffect(() => {
    update();
  });

  return layout;
}

/** The height a chart panel strip reads well at, shared by every placement. */
export const CHART_PANEL_STRIP_DEFAULT_HEIGHT_PIXELS = 230;

/**
 * The horizontal strip of chart panels shown above a table (project spans,
 * traces and sessions, dataset experiments, or evaluators). Panels share the
 * available width evenly while each gets room for {@link CHART_MIN_WIDTH} and
 * a peek, after which the strip scrolls horizontally so every chart stays
 * readable. While it scrolls, the panels resize continuously with the strip so
 * the next one peeks into view by about {@link CHART_PEEK_WIDTH}, and, for
 * three or more panels, a row of marks above them, one per panel, shows how
 * many there are and which are in view; a mark scrolls its panel into view,
 * and the scroller takes focus so arrow keys scroll it.
 * Fills its container; a strip placed edge to edge takes `hasPageGutters`
 * rather than padding its container, so scrolled panels reach the edge.
 */
export function ChartPanelStrip({
  chartCount,
  hasPageGutters = false,
  hasRoomForMarksAbove = false,
  children,
}: {
  /** How many chart panels `children` renders */
  chartCount: number;
  /**
   * Inset the first and last panels by the page gutter inside the scrolled
   * content, for a strip placed edge to edge, so scrolled panels run into the
   * container's edge instead of being cut off at a gutter.
   */
  hasPageGutters?: boolean;
  /**
   * The strip sits below at least `--global-dimension-size-200` of free space,
   * which then holds the position marks so they do not push the panels down.
   */
  hasRoomForMarksAbove?: boolean;
  children: ReactNode;
}) {
  const scrollerRef = useRef<HTMLDivElement | null>(null);
  const gutter = hasPageGutters ? PAGE_GUTTER : 0;
  const { overflowingPanelWidth, firstVisibleIndex, lastVisibleIndex } =
    useStripLayout({ scrollerRef, chartCount, gutter });
  const isOverflowing = overflowingPanelWidth != null;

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
      <div css={chartPanelStripCSS} data-marks-above={hasRoomForMarksAbove}>
        {isOverflowing && chartCount >= MIN_PANELS_FOR_POSITION_MARKS ? (
          // Pointer-only shortcut: keyboard users scroll the focused strip
          // with arrow keys, and screen readers read every panel in order, so
          // the marks stay out of the tab order and the accessibility tree.
          <div className="chart-panel-strip__position" aria-hidden>
            {Array.from({ length: chartCount }, (_, panelIndex) => (
              <button
                key={panelIndex}
                type="button"
                tabIndex={-1}
                className="chart-panel-strip__position-mark"
                data-in-view={
                  panelIndex >= firstVisibleIndex &&
                  panelIndex <= lastVisibleIndex
                }
                onClick={() => scrollPanelIntoView(panelIndex)}
              />
            ))}
          </div>
        ) : null}
        <div
          ref={scrollerRef}
          className="chart-panel-strip__scroller"
          data-overflowing={isOverflowing}
          {...(isOverflowing
            ? {
                role: "region",
                // Fixed rather than tracking the scroll position, since some
                // screen readers re-announce a focused element whose name
                // changes, which would talk over arrow-key scrolling
                "aria-label": `${chartCount} charts`,
                tabIndex: 0,
              }
            : {})}
        >
          <div
            className="chart-panel-strip__grid"
            style={{
              paddingInline: gutter,
              gridAutoColumns: isOverflowing
                ? `${overflowingPanelWidth}px`
                : undefined,
            }}
          >
            {children}
          </div>
        </div>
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
