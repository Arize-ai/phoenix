/** The panels a horizontally scrolled strip of equal-width panels shows. */
export type VisiblePanelRange = {
  firstIndex: number;
  lastIndex: number;
};

/**
 * Which panels of a strip of equal-width columns are in view at a scroll
 * offset. A panel counts once half of it shows, or half the viewport when the
 * viewport is narrower than a panel, so at least one panel is always in view.
 */
export function getVisiblePanelRange({
  scrollLeft,
  viewportWidth,
  contentWidth,
  panelCount,
  gap,
}: {
  scrollLeft: number;
  viewportWidth: number;
  contentWidth: number;
  panelCount: number;
  gap: number;
}): VisiblePanelRange {
  if (panelCount <= 0) {
    return { firstIndex: 0, lastIndex: -1 };
  }
  const panelWidth = (contentWidth - gap * (panelCount - 1)) / panelCount;
  const viewportEnd = scrollLeft + viewportWidth;
  const minVisibleWidth = Math.min(panelWidth, viewportWidth) / 2;
  let firstIndex = -1;
  let lastIndex = -1;
  for (let panelIndex = 0; panelIndex < panelCount; panelIndex++) {
    const panelStart = panelIndex * (panelWidth + gap);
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
      Math.max(0, Math.round(scrollLeft / (panelWidth + gap)))
    );
    return { firstIndex: nearestIndex, lastIndex: nearestIndex };
  }
  return { firstIndex, lastIndex };
}
