import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts";
import {
  HealthStatusLabel,
  type StatusPresentation,
} from "@phoenix/pages/project/evaluators/HealthStatusLabel";

installTestMatchMedia();

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  Object.assign(globalThis, { IS_REACT_ACT_ENVIRONMENT: true });
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

const QUIET_STATUS: StatusPresentation = {
  label: "Queued (1)",
  variant: "info",
  isQuiet: true,
};

const COLORED_STATUS: StatusPresentation = {
  label: "Degraded",
  variant: "warning",
  isQuiet: false,
};

describe("HealthStatusLabel", () => {
  it.each([
    ["a quiet", QUIET_STATUS],
    ["a colored", COLORED_STATUS],
  ])(
    "makes %s status focusable and shows its explanation on focus",
    async (_kind, status) => {
      act(() => {
        root.render(
          <ThemeProvider themeMode="dark">
            <HealthStatusLabel status={status} explanation="Why it is so" />
          </ThemeProvider>
        );
      });
      const label = Array.from(container.querySelectorAll("*")).find(
        (element) => element.textContent === status.label
      );
      expect(label?.getAttribute("tabindex")).toBe("0");

      await userEvent.setup().tab();
      expect(document.activeElement).toBe(label);
      expect(document.querySelector('[role="tooltip"]')?.textContent).toBe(
        "Why it is so"
      );
    }
  );

  it("has no focus stop when the status has no explanation", () => {
    act(() => {
      root.render(
        <ThemeProvider themeMode="dark">
          <HealthStatusLabel status={QUIET_STATUS} />
        </ThemeProvider>
      );
    });
    expect(container.querySelector("[tabindex]")).toBeNull();
    expect(container.textContent).toBe("Queued (1)");
  });
});
