import { act } from "react";
import type { Root } from "react-dom/client";
import { createRoot } from "react-dom/client";

import { Menu, MenuItem } from "../Menu";

describe("MenuItem", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  it("offers line breaks after identifier separators without changing the item's name", () => {
    const datasetName = "support_ticket.classifier/v12:final";
    act(() => {
      root.render(
        <Menu aria-label="Datasets">
          <MenuItem id="long">{datasetName}</MenuItem>
        </Menu>
      );
    });

    const item = container.querySelector<HTMLElement>('[role="menuitem"]');
    expect(item).not.toBeNull();
    expect(item?.textContent).toBe(datasetName);
    const textBeforeEachBreak = [...(item?.querySelectorAll("wbr") ?? [])].map(
      (wordBreak) => wordBreak.previousSibling?.textContent
    );
    expect(textBeforeEachBreak).toEqual([
      "support_",
      "ticket.",
      "classifier/",
      "v12:",
    ]);
  });
});
