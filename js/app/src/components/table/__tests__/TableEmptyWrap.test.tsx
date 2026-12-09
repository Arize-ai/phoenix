import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { TableEmptyWrap } from "../TableEmptyWrap";

const SCROLLPORT_WIDTH_PROPERTY = "--table-empty-scrollport-width";

function setClientWidth({
  element,
  width,
}: {
  element: HTMLElement;
  width: number;
}) {
  Object.defineProperty(element, "clientWidth", {
    configurable: true,
    value: width,
  });
}

describe("TableEmptyWrap", () => {
  let container: HTMLDivElement;
  let root: Root;
  let resizeCallbacks: ResizeObserverCallback[];
  const OriginalResizeObserver = globalThis.ResizeObserver;

  beforeEach(() => {
    resizeCallbacks = [];
    globalThis.ResizeObserver = class {
      constructor(callback: ResizeObserverCallback) {
        resizeCallbacks.push(callback);
      }
      observe() {}
      unobserve() {}
      disconnect() {}
    };
    container = document.createElement("div");
    document.body.append(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
    globalThis.ResizeObserver = OriginalResizeObserver;
  });

  function renderInScrollContainer() {
    const scrollContainer = document.createElement("div");
    scrollContainer.style.overflowX = "auto";
    setClientWidth({ element: scrollContainer, width: 640 });
    const wideWrapper = document.createElement("div");
    setClientWidth({ element: wideWrapper, width: 4000 });
    scrollContainer.append(wideWrapper);
    container.append(scrollContainer);
    const tableRoot = createRoot(wideWrapper);
    act(() =>
      tableRoot.render(
        <table>
          <TableEmptyWrap>No Data</TableEmptyWrap>
        </table>
      )
    );
    const content = wideWrapper.querySelector("td > div") as HTMLElement;
    return { scrollContainer, content, tableRoot };
  }

  it("sizes the content to the scroll container's visible width", () => {
    const { content, tableRoot } = renderInScrollContainer();
    expect(content.style.getPropertyValue(SCROLLPORT_WIDTH_PROPERTY)).toBe(
      "640px"
    );
    act(() => tableRoot.unmount());
  });

  it("follows the scroll container when it resizes", () => {
    const { scrollContainer, content, tableRoot } = renderInScrollContainer();
    setClientWidth({ element: scrollContainer, width: 900 });
    act(() =>
      resizeCallbacks.forEach((callback) => callback([], {} as ResizeObserver))
    );
    expect(content.style.getPropertyValue(SCROLLPORT_WIDTH_PROPERTY)).toBe(
      "900px"
    );
    act(() => tableRoot.unmount());
  });
});
