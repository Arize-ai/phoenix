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
 * The width of each panel in a strip too narrow to show them all at
 * `minPanelWidth`, or null when they all fit. The panels widen so a whole
 * number of them fills the strip after its leading `gutter` and the next one
 * shows `peekWidth` of itself past the gap, running into the strip's edge
 * rather than its trailing gutter, marking that the strip scrolls at every
 * width.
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
  const requiredWidth =
    2 * gutter + panelCount * minPanelWidth + (panelCount - 1) * gap;
  if (stripWidth >= requiredWidth) {
    return null;
  }
  const numFullyVisiblePanels = Math.max(
    1,
    Math.floor((stripWidth - gutter - peekWidth) / (minPanelWidth + gap))
  );
  return Math.max(
    minPanelWidth,
    (stripWidth - gutter - peekWidth) / numFullyVisiblePanels - gap
  );
}
