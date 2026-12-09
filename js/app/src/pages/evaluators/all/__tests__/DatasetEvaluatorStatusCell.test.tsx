import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts";
import { DatasetEvaluatorStatusCell } from "@phoenix/pages/evaluators/all/DatasetEvaluatorStatusCell";

installTestMatchMedia();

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

describe("DatasetEvaluatorStatusCell", () => {
  it("draws N/A as a quiet token, not a dimmed one, on a focusable trigger", () => {
    act(() => {
      root.render(
        <ThemeProvider themeMode="dark">
          <DatasetEvaluatorStatusCell />
        </ThemeProvider>
      );
    });
    const token = container.querySelector("[data-quiet]");
    expect(token?.textContent).toBe("N/A");
    expect(token?.hasAttribute("data-disabled")).toBe(false);
    expect(token?.getAttribute("role")).toBe("button");
    expect(token?.getAttribute("tabindex")).toBe("0");
  });

  it("explains on focus why a dataset evaluator has no status", async () => {
    act(() => {
      root.render(
        <ThemeProvider themeMode="dark">
          <DatasetEvaluatorStatusCell />
        </ThemeProvider>
      );
    });
    await userEvent.setup().tab();
    expect(document.querySelector('[role="tooltip"]')?.textContent).toBe(
      "Dataset evaluators run only in experiments, so they have no run status"
    );
  });
});
