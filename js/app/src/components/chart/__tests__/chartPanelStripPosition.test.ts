import { describe, expect, it } from "vitest";

import {
  getOverflowingPanelWidth,
  getStripLayout,
  getVisiblePanelRange,
} from "../chartPanelStripPosition";

const PANEL_WIDTH = 400;
const GAP = 8;
const THREE_PANEL_WIDTH = 3 * PANEL_WIDTH + 2 * GAP;

describe("getVisiblePanelRange", () => {
  it("counts every panel when the strip fits", () => {
    expect(
      getVisiblePanelRange({
        scrollLeft: 0,
        viewportWidth: THREE_PANEL_WIDTH,
        contentWidth: THREE_PANEL_WIDTH,
        panelCount: 3,
        gap: GAP,
      })
    ).toEqual({ firstIndex: 0, lastIndex: 2 });
  });

  it("leaves out a panel less than 20% in view", () => {
    expect(
      getVisiblePanelRange({
        scrollLeft: 0,
        viewportWidth: 2 * (PANEL_WIDTH + GAP) + 0.15 * PANEL_WIDTH,
        contentWidth: THREE_PANEL_WIDTH,
        panelCount: 3,
        gap: GAP,
      })
    ).toEqual({ firstIndex: 0, lastIndex: 1 });
  });

  it("counts both edge panels while each shows at least 20%", () => {
    expect(
      getVisiblePanelRange({
        scrollLeft: 0.75 * PANEL_WIDTH,
        viewportWidth: 1000,
        contentWidth: THREE_PANEL_WIDTH,
        panelCount: 3,
        gap: GAP,
      })
    ).toEqual({ firstIndex: 0, lastIndex: 2 });
  });

  it("follows the scroll offset to the last panels", () => {
    expect(
      getVisiblePanelRange({
        scrollLeft: THREE_PANEL_WIDTH - 816,
        viewportWidth: 816,
        contentWidth: THREE_PANEL_WIDTH,
        panelCount: 3,
        gap: GAP,
      })
    ).toEqual({ firstIndex: 1, lastIndex: 2 });
  });

  it("offsets the panels by the gutter", () => {
    // Panel 1 shows 90px, past the 80px threshold, until a 16px gutter pushes
    // it to 74px
    const getRange = (gutter: number) =>
      getVisiblePanelRange({
        scrollLeft: 0,
        viewportWidth: PANEL_WIDTH + GAP + 90,
        contentWidth: THREE_PANEL_WIDTH + 2 * gutter,
        panelCount: 3,
        gap: GAP,
        gutter,
      });
    expect(getRange(0)).toEqual({ firstIndex: 0, lastIndex: 1 });
    expect(getRange(16)).toEqual({ firstIndex: 0, lastIndex: 0 });
  });

  it("keeps one panel in view when the viewport is narrower than a panel", () => {
    expect(
      getVisiblePanelRange({
        scrollLeft: 408,
        viewportWidth: 300,
        contentWidth: THREE_PANEL_WIDTH,
        panelCount: 3,
        gap: GAP,
      })
    ).toEqual({ firstIndex: 1, lastIndex: 1 });
  });
});

describe("getOverflowingPanelWidth", () => {
  const PEEK = 16;
  const GUTTER = 16;
  const RESTING_WIDTH = PANEL_WIDTH + GAP + PEEK;

  const getWidth = ({
    stripWidth,
    panelCount = 3,
  }: {
    stripWidth: number;
    panelCount?: number;
  }) =>
    getOverflowingPanelWidth({
      stripWidth,
      panelCount,
      minPanelWidth: PANEL_WIDTH,
      gap: GAP,
      peekWidth: PEEK,
      gutter: GUTTER,
    });

  /** The width each panel takes at a strip width, fitting or not */
  const getLaidOutWidth = (stripWidth: number) =>
    getWidth({ stripWidth }) ?? (stripWidth - 2 * GUTTER - 2 * GAP) / 3;

  /** How much of the first panel not fully in view shows at scroll 0 */
  const getPeekWidth = (stripWidth: number) => {
    const panelWidth = getWidth({ stripWidth }) as number;
    const availableWidth = stripWidth - GUTTER;
    const numFullyVisiblePanels = Math.floor(
      (availableWidth + GAP) / (panelWidth + GAP)
    );
    return availableWidth - numFullyVisiblePanels * (panelWidth + GAP);
  };

  const OVERFLOWING_STRIP_WIDTHS = Array.from(
    { length: 3 * RESTING_WIDTH + 2 * GAP + 2 * GUTTER - 500 },
    (_, offset) => 500 + offset
  );

  it("leaves the panels to share the strip when they all fit at rest", () => {
    expect(
      getWidth({ stripWidth: 3 * RESTING_WIDTH + 2 * GAP + 2 * GUTTER })
    ).toBeNull();
  });

  it("starts scrolling at the width the fitting panels last had", () => {
    expect(
      getWidth({ stripWidth: 3 * RESTING_WIDTH + 2 * GAP + 2 * GUTTER - 1 })
    ).toBe(RESTING_WIDTH);
  });

  it("changes the panel width continuously with the strip width", () => {
    const largestStep = Math.max(
      ...OVERFLOWING_STRIP_WIDTHS.map((stripWidth) =>
        Math.abs(getLaidOutWidth(stripWidth + 1) - getLaidOutWidth(stripWidth))
      )
    );
    expect(largestStep).toBeLessThanOrEqual(1);
  });

  it("never shrinks a panel below its minimum width", () => {
    for (const stripWidth of OVERFLOWING_STRIP_WIDTHS) {
      expect(getWidth({ stripWidth })).toBeGreaterThanOrEqual(PANEL_WIDTH);
    }
  });

  it("peeks the next panel at least 16px outside the brief easing bands", () => {
    const numShortPeekWidths = OVERFLOWING_STRIP_WIDTHS.filter(
      (stripWidth) => getPeekWidth(stripWidth) < PEEK - 1e-6
    ).length;
    // One easing band per change in how many panels fit, of two here
    expect(numShortPeekWidths).toBeLessThanOrEqual(2 * 32);
  });

  it("lets a lone panel fill the strip down to its minimum width", () => {
    expect(
      getWidth({ stripWidth: 2 * GUTTER + PANEL_WIDTH, panelCount: 1 })
    ).toBeNull();
    expect(
      getWidth({ stripWidth: 2 * GUTTER + PANEL_WIDTH - 1, panelCount: 1 })
    ).toBe(PANEL_WIDTH);
  });

  it("shrinks the panels to hold the peek where resting ones would hide it", () => {
    const stripWidth = GUTTER + 2 * (RESTING_WIDTH + GAP);
    const panelWidth = getWidth({ stripWidth }) as number;
    expect(panelWidth).toBeLessThan(RESTING_WIDTH);
    expect(getPeekWidth(stripWidth)).toBeCloseTo(PEEK);
  });
});

describe("getStripLayout", () => {
  const getLayout = ({
    stripWidth,
    scrollLeft = 0,
    panelCount = 3,
    gutter = 0,
  }: {
    stripWidth: number;
    scrollLeft?: number;
    panelCount?: number;
    gutter?: number;
  }) =>
    getStripLayout({
      stripWidth,
      scrollLeft,
      panelCount,
      minPanelWidth: PANEL_WIDTH,
      gap: GAP,
      peekWidth: 16,
      gutter,
    });

  it("shows every panel and no marks while the panels fit", () => {
    expect(
      getLayout({ stripWidth: 3 * (PANEL_WIDTH + GAP + 16) + 2 * GAP })
    ).toEqual({
      overflowingPanelWidth: null,
      firstVisibleIndex: 0,
      lastVisibleIndex: 2,
      hasPositionMarks: false,
    });
  });

  it("marks the panels in view as the strip scrolls", () => {
    expect(getLayout({ stripWidth: 900 })).toEqual({
      overflowingPanelWidth: 424,
      firstVisibleIndex: 0,
      lastVisibleIndex: 1,
      hasPositionMarks: true,
    });
    expect(
      getLayout({ stripWidth: 900, scrollLeft: 3 * 424 + 2 * GAP - 900 })
    ).toMatchObject({ firstVisibleIndex: 1, lastVisibleIndex: 2 });
  });

  it("sizes and counts the panels inside the page gutter", () => {
    const stripWidth = 886;
    const panelWidth = 419;
    const maxScrollLeft = 2 * 16 + 3 * panelWidth + 2 * GAP - stripWidth;
    expect(
      getLayout({ stripWidth, gutter: 16, scrollLeft: maxScrollLeft })
    ).toMatchObject({
      overflowingPanelWidth: panelWidth,
      firstVisibleIndex: 1,
      lastVisibleIndex: 2,
    });
  });

  it("leaves out the marks for two scrolling panels", () => {
    expect(getLayout({ stripWidth: 600, panelCount: 2 })).toMatchObject({
      hasPositionMarks: false,
    });
    expect(
      getLayout({ stripWidth: 600, panelCount: 2 }).overflowingPanelWidth
    ).not.toBeNull();
  });
});
