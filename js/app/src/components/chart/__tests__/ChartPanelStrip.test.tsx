import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ChartPanelStrip } from "../ChartPanelStrip";
import {
  getOverflowingPanelWidth,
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
    expect(
      getVisiblePanelRange({
        scrollLeft: 0,
        viewportWidth: 16 + PANEL_WIDTH + 60,
        contentWidth: THREE_PANEL_WIDTH + 32,
        panelCount: 3,
        gap: GAP,
        gutter: 16,
      })
    ).toEqual({ firstIndex: 0, lastIndex: 0 });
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

  it("shrinks the panels to hold the peek where resting ones would hide it", () => {
    const stripWidth = GUTTER + 2 * (RESTING_WIDTH + GAP);
    const panelWidth = getWidth({ stripWidth }) as number;
    expect(panelWidth).toBeLessThan(RESTING_WIDTH);
    expect(getPeekWidth(stripWidth)).toBeCloseTo(PEEK);
  });
});

describe("ChartPanelStrip", () => {
  let viewportWidth = 1000;
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    vi.spyOn(HTMLElement.prototype, "clientWidth", "get").mockImplementation(
      function (this: HTMLElement) {
        return this.classList.contains("chart-panel-strip__scroller")
          ? viewportWidth
          : 0;
      }
    );
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
    vi.restoreAllMocks();
  });

  function renderStrip() {
    act(() => {
      root.render(
        <ChartPanelStrip chartCount={3}>
          <div>Throughput</div>
          <div>Queue size</div>
          <div>Lag</div>
        </ChartPanelStrip>
      );
    });
  }

  const getScroller = () =>
    container.querySelector(".chart-panel-strip__scroller") as HTMLElement;

  const getGrid = () =>
    container.querySelector(".chart-panel-strip__grid") as HTMLElement;

  const getMarksInView = () =>
    Array.from(
      container.querySelectorAll(".chart-panel-strip__position-mark")
    ).map((mark) => mark.getAttribute("data-in-view"));

  it("shows no position cue while every panel fits", () => {
    viewportWidth = 3 * (PANEL_WIDTH + GAP + 16) + 2 * GAP;
    renderStrip();
    expect(getScroller().getAttribute("data-overflowing")).toBe("false");
    expect(getScroller().getAttribute("role")).toBeNull();
    expect(getScroller().getAttribute("tabindex")).toBeNull();
    expect(getGrid().style.gridAutoColumns).toBe("");
    expect(getMarksInView()).toEqual([]);
  });

  it("rests the scrolling panels past their minimum and marks the panels in view", () => {
    viewportWidth = 900;
    renderStrip();
    const scroller = getScroller();
    expect(scroller.getAttribute("data-overflowing")).toBe("true");
    expect(getGrid().style.gridAutoColumns).toBe("424px");
    expect(scroller.getAttribute("role")).toBe("region");
    expect(scroller.getAttribute("tabindex")).toBe("0");
    expect(scroller.getAttribute("aria-label")).toBe("3 charts");
    expect(getMarksInView()).toEqual(["true", "true", "false"]);

    act(() => {
      scroller.scrollLeft = 3 * 424 + 2 * GAP - viewportWidth;
      scroller.dispatchEvent(new Event("scroll"));
    });

    expect(getMarksInView()).toEqual(["false", "true", "true"]);
    expect(scroller.getAttribute("aria-label")).toBe("3 charts");
  });

  it("leaves out the position marks for two panels", () => {
    viewportWidth = 600;
    act(() => {
      root.render(
        <ChartPanelStrip chartCount={2}>
          <div>Throughput</div>
          <div>Queue size</div>
        </ChartPanelStrip>
      );
    });
    expect(getScroller().getAttribute("data-overflowing")).toBe("true");
    expect(getScroller().getAttribute("role")).toBe("region");
    expect(getMarksInView()).toEqual([]);
  });

  it("insets the panels by the page gutter inside the scrolled content", () => {
    viewportWidth = 886;
    act(() => {
      root.render(
        <ChartPanelStrip chartCount={3} hasPageGutters>
          <div>Throughput</div>
          <div>Queue size</div>
          <div>Lag</div>
        </ChartPanelStrip>
      );
    });
    expect(getGrid().style.paddingInline).toBe("16px");
    expect(getGrid().style.gridAutoColumns).toBe("419px");
  });
});
