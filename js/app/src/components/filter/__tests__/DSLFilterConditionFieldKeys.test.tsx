import { completionStatus, startCompletion } from "@codemirror/autocomplete";
import { EditorView } from "@codemirror/view";
import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { DSLFilterConditionField } from "../DSLFilterConditionField";

vi.mock("@phoenix/contexts", () => ({
  useTheme: () => ({ theme: "light" }),
}));

describe("DSLFilterConditionField keys", () => {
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

  it("Escape closes the suggestions without reaching the dialog around the field", async () => {
    const keysReachingDialog: string[] = [];
    container.addEventListener("keydown", (event) =>
      keysReachingDialog.push(event.key)
    );
    await act(async () => {
      root.render(
        <DSLFilterConditionField
          value=""
          onChange={() => undefined}
          completions={[{ label: "span_kind" }]}
          validateCondition={async () => ({ isValid: true })}
          onValidCondition={() => undefined}
        />
      );
    });
    const content = container.querySelector<HTMLElement>(".cm-content");
    expect(content).not.toBeNull();
    const view = EditorView.findFromDOM(content as HTMLElement);
    expect(view).not.toBeNull();
    const editorView = view as EditorView;
    const pressEscape = () =>
      act(() => {
        editorView.contentDOM.dispatchEvent(
          new KeyboardEvent("keydown", {
            key: "Escape",
            bubbles: true,
            cancelable: true,
          })
        );
      });

    await act(async () => {
      startCompletion(editorView);
    });
    expect(completionStatus(editorView.state)).not.toBeNull();

    await pressEscape();
    expect(completionStatus(editorView.state)).toBeNull();
    expect(keysReachingDialog).toEqual([]);

    await pressEscape();
    expect(keysReachingDialog).toEqual(["Escape"]);
  });
});
