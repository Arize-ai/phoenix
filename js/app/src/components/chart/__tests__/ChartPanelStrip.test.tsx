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
  const getWidth = (stripWidth: number) =>
    getOverflowingPanelWidth({
      stripWidth,
      panelCount: 3,
      minPanelWidth: PANEL_WIDTH,
      gap: GAP,
      peekWidth: 16,
    });

  it("leaves the panels to share the strip when they all fit", () => {
    expect(getWidth(THREE_PANEL_WIDTH)).toBeNull();
  });

  it.each([1000, 1200, 900, 600])(
    "widens the panels so the next one peeks 16px into a %ipx strip",
    (stripWidth) => {
      const panelWidth = getWidth(stripWidth) as number;
      const numFullyVisiblePanels = Math.floor(
        (stripWidth - 16) / (PANEL_WIDTH + GAP)
      );
      expect(panelWidth).toBeGreaterThanOrEqual(PANEL_WIDTH);
      expect(numFullyVisiblePanels * (panelWidth + GAP) + 16).toBeCloseTo(
        stripWidth
      );
    }
  );

  it("runs the peek into the strip's edge past a leading gutter", () => {
    const panelWidth = getOverflowingPanelWidth({
      stripWidth: 1000,
      panelCount: 3,
      minPanelWidth: PANEL_WIDTH,
      gap: GAP,
      peekWidth: 16,
      gutter: 16,
    }) as number;
    expect(16 + 2 * (panelWidth + GAP) + 16).toBeCloseTo(1000);
  });

  it("counts both gutters in the width the panels need to fit", () => {
    expect(
      getOverflowingPanelWidth({
        stripWidth: THREE_PANEL_WIDTH,
        panelCount: 3,
        minPanelWidth: PANEL_WIDTH,
        gap: GAP,
        peekWidth: 16,
        gutter: 16,
      })
    ).not.toBeNull();
  });

  it("keeps the minimum width when the strip is narrower than one panel", () => {
    expect(getWidth(300)).toBe(PANEL_WIDTH);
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
    viewportWidth = THREE_PANEL_WIDTH;
    renderStrip();
    expect(getScroller().getAttribute("data-overflowing")).toBe("false");
    expect(getScroller().getAttribute("role")).toBeNull();
    expect(getScroller().getAttribute("tabindex")).toBeNull();
    expect(getGrid().style.gridAutoColumns).toBe("");
    expect(getMarksInView()).toEqual([]);
  });

  it("sizes the panels to peek the next one and marks the panels in view", () => {
    viewportWidth = 1000;
    renderStrip();
    const scroller = getScroller();
    expect(scroller.getAttribute("data-overflowing")).toBe("true");
    expect(getGrid().style.gridAutoColumns).toBe("484px");
    expect(scroller.getAttribute("role")).toBe("region");
    expect(scroller.getAttribute("tabindex")).toBe("0");
    expect(scroller.getAttribute("aria-label")).toBe(
      "Charts, 1–2 of 3 in view"
    );
    expect(getMarksInView()).toEqual(["true", "true", "false"]);

    act(() => {
      scroller.scrollLeft = 3 * 484 + 2 * GAP - viewportWidth;
      scroller.dispatchEvent(new Event("scroll"));
    });

    expect(getMarksInView()).toEqual(["false", "true", "true"]);
    expect(scroller.getAttribute("aria-label")).toBe(
      "Charts, 2–3 of 3 in view"
    );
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
    viewportWidth = 1000;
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
    expect(getGrid().style.gridAutoColumns).toBe("476px");
  });
});
