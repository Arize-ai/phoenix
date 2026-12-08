import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { ChartPanelStrip } from "../ChartPanelStrip";
import { getVisiblePanelRange } from "../chartPanelStripPosition";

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

  it("leaves out a panel less than half in view", () => {
    expect(
      getVisiblePanelRange({
        scrollLeft: 0,
        viewportWidth: 1000,
        contentWidth: THREE_PANEL_WIDTH,
        panelCount: 3,
        gap: GAP,
      })
    ).toEqual({ firstIndex: 0, lastIndex: 1 });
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

describe("ChartPanelStrip", () => {
  let viewportWidth = 816;
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    vi.spyOn(HTMLElement.prototype, "scrollWidth", "get").mockImplementation(
      function (this: HTMLElement) {
        return this.classList.contains("chart-panel-strip__scroller")
          ? THREE_PANEL_WIDTH
          : 0;
      }
    );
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

  const getDotsInView = () =>
    Array.from(
      container.querySelectorAll(".chart-panel-strip__position-dot")
    ).map((dot) => dot.getAttribute("data-in-view"));

  it("shows no position cue while every panel fits", () => {
    viewportWidth = THREE_PANEL_WIDTH;
    renderStrip();
    expect(getScroller().getAttribute("role")).toBeNull();
    expect(getScroller().getAttribute("tabindex")).toBeNull();
    expect(getDotsInView()).toEqual([]);
  });

  it("marks the panels in view and moves the mark on scroll", () => {
    viewportWidth = 816;
    renderStrip();
    const scroller = getScroller();
    expect(scroller.getAttribute("role")).toBe("region");
    expect(scroller.getAttribute("tabindex")).toBe("0");
    expect(scroller.getAttribute("aria-label")).toBe(
      "Charts, 1–2 of 3 in view"
    );
    expect(scroller.getAttribute("data-overflow-start")).toBe("false");
    expect(scroller.getAttribute("data-overflow-end")).toBe("true");
    expect(getDotsInView()).toEqual(["true", "true", "false"]);

    act(() => {
      scroller.scrollLeft = THREE_PANEL_WIDTH - viewportWidth;
      scroller.dispatchEvent(new Event("scroll"));
    });

    expect(getDotsInView()).toEqual(["false", "true", "true"]);
    expect(scroller.getAttribute("aria-label")).toBe(
      "Charts, 2–3 of 3 in view"
    );
    expect(scroller.getAttribute("data-overflow-start")).toBe("true");
    expect(scroller.getAttribute("data-overflow-end")).toBe("false");
  });
});
