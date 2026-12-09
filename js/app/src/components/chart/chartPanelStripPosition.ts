/**
 * How much of a panel must show for it to count as in view. Low enough that a
 * panel a reader still sees as in frame while scrolling counts, high enough
 * that a peeking sliver does not.
 */
const IN_VIEW_SHARE = 0.2;

/** The panels a horizontally scrolled strip of equal-width panels shows. */
export type VisiblePanelRange = {
  firstIndex: number;
  lastIndex: number;
};

/**
 * Which panels of a strip of equal-width columns, inset by `gutter` on both
 * sides of the scrolled content, are in view at a scroll offset. A panel counts once {@link IN_VIEW_SHARE} of it shows, or of the
 * viewport when the viewport is narrower than a panel.
 */
export function getVisiblePanelRange({
  scrollLeft,
  viewportWidth,
  contentWidth,
  panelCount,
  gap,
  gutter = 0,
}: {
  scrollLeft: number;
  viewportWidth: number;
  contentWidth: number;
  panelCount: number;
  gap: number;
  gutter?: number;
}): VisiblePanelRange {
  if (panelCount <= 0) {
    return { firstIndex: 0, lastIndex: -1 };
  }
  const panelWidth =
    (contentWidth - 2 * gutter - gap * (panelCount - 1)) / panelCount;
  const viewportEnd = scrollLeft + viewportWidth;
  const minVisibleWidth = Math.min(panelWidth, viewportWidth) * IN_VIEW_SHARE;
  let firstIndex = -1;
  let lastIndex = -1;
  for (let panelIndex = 0; panelIndex < panelCount; panelIndex++) {
    const panelStart = gutter + panelIndex * (panelWidth + gap);
    const panelEnd = panelStart + panelWidth;
    const visibleWidth =
      Math.min(panelEnd, viewportEnd) - Math.max(panelStart, scrollLeft);
    if (visibleWidth >= minVisibleWidth) {
      if (firstIndex === -1) {
        firstIndex = panelIndex;
      }
      lastIndex = panelIndex;
    }
  }
  if (firstIndex === -1) {
    const nearestIndex = Math.min(
      panelCount - 1,
      Math.max(0, Math.round((scrollLeft - gutter) / (panelWidth + gap)))
    );
    return { firstIndex: nearestIndex, lastIndex: nearestIndex };
  }
  return { firstIndex, lastIndex };
}

/**
 * How many strip widths, in pixels, the panels take to ease into the band
 * where they shrink to keep the next one peeking, so their width never jumps.
 */
const PEEK_EASE_WIDTH = 32;

/**
 * The width of each panel in a strip too narrow to show them all at their
 * resting width, or null when they all fit. Overflowing panels rest at
 * `minPanelWidth + gap + peekWidth`, so the strip starts to scroll at the
 * same panel width they had while fitting. Wherever resting panels would
 * leave less than `peekWidth` of the next one in view past the leading
 * `gutter`, they shrink, never below `minPanelWidth`, just enough to keep
 * that much showing against the strip's edge, easing in over
 * {@link PEEK_EASE_WIDTH} so the width changes continuously with the strip.
 * A lone panel has nothing to peek, so it scrolls only below `minPanelWidth`.
 */
export function getOverflowingPanelWidth({
  stripWidth,
  panelCount,
  minPanelWidth,
  gap,
  peekWidth,
  gutter = 0,
}: {
  stripWidth: number;
  panelCount: number;
  minPanelWidth: number;
  gap: number;
  peekWidth: number;
  gutter?: number;
}): number | null {
  if (panelCount <= 1) {
    return stripWidth >= 2 * gutter + minPanelWidth ? null : minPanelWidth;
  }
  const restingWidth = minPanelWidth + gap + peekWidth;
  const requiredWidth =
    2 * gutter + panelCount * restingWidth + (panelCount - 1) * gap;
  if (stripWidth >= requiredWidth) {
    return null;
  }
  const period = restingWidth + gap;
  const availableWidth = stripWidth - gutter;
  // The panels that stay fully in view while the next one peeks, at the
  // widths around where that count changes
  const numFullyVisiblePanels = Math.ceil(
    (availableWidth - peekWidth) / period
  );
  if (numFullyVisiblePanels < 1 || numFullyVisiblePanels > panelCount - 1) {
    return restingWidth;
  }
  // Resting panels fill the strip exactly here, with nothing past them
  const flushWidth = numFullyVisiblePanels * period - gap;
  const shrinkDepth = (gap + peekWidth) / numFullyVisiblePanels;
  if (availableWidth >= flushWidth) {
    return Math.max(
      minPanelWidth,
      (availableWidth - peekWidth) / numFullyVisiblePanels - gap
    );
  }
  const easeStart = flushWidth - PEEK_EASE_WIDTH;
  if (availableWidth <= easeStart) {
    return restingWidth;
  }
  const easeProgress = (availableWidth - easeStart) / PEEK_EASE_WIDTH;
  return Math.max(minPanelWidth, restingWidth - easeProgress * shrinkDepth);
}

/** Below this many panels the peek alone shows there is more to scroll to */
const MIN_PANELS_FOR_POSITION_MARKS = 3;

/** How a strip lays out its panels at one width and scroll offset. */
export type StripLayout = {
  /** Each panel's width while the strip scrolls; null while they all fit */
  overflowingPanelWidth: number | null;
  firstVisibleIndex: number;
  lastVisibleIndex: number;
  hasPositionMarks: boolean;
};

/**
 * Sizes a strip's panels for its width with {@link getOverflowingPanelWidth}
 * and finds the panels in view at its scroll offset with
 * {@link getVisiblePanelRange}. A scrolling strip of three or more panels
 * shows position marks.
 */
export function getStripLayout({
  stripWidth,
  scrollLeft,
  panelCount,
  minPanelWidth,
  gap,
  peekWidth,
  gutter,
}: {
  stripWidth: number;
  scrollLeft: number;
  panelCount: number;
  minPanelWidth: number;
  gap: number;
  peekWidth: number;
  gutter: number;
}): StripLayout {
  const overflowingPanelWidth = getOverflowingPanelWidth({
    stripWidth,
    panelCount,
    minPanelWidth,
    gap,
    peekWidth,
    gutter,
  });
  const contentWidth =
    overflowingPanelWidth == null
      ? stripWidth
      : 2 * gutter +
        panelCount * overflowingPanelWidth +
        (panelCount - 1) * gap;
  const { firstIndex, lastIndex } = getVisiblePanelRange({
    scrollLeft,
    viewportWidth: stripWidth,
    contentWidth,
    panelCount,
    gap,
    gutter,
  });
  return {
    overflowingPanelWidth,
    firstVisibleIndex: firstIndex,
    lastVisibleIndex: lastIndex,
    hasPositionMarks:
      overflowingPanelWidth != null &&
      panelCount >= MIN_PANELS_FOR_POSITION_MARKS,
  };
}
