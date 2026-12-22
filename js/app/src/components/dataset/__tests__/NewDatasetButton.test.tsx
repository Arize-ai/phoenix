import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment } from "relay-test-utils";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import {
  createToastQueue,
  ThemeProvider,
  ToastQueueProvider,
} from "@phoenix/contexts";

import { NewDatasetButton } from "../NewDatasetButton";

installTestMatchMedia();

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
  act(() => {
    root.render(
      <RelayEnvironmentProvider environment={createMockEnvironment()}>
        <ToastQueueProvider queue={createToastQueue()}>
          <ThemeProvider themeMode="dark">
            <NewDatasetButton />
          </ThemeProvider>
        </ToastQueueProvider>
      </RelayEnvironmentProvider>
    );
  });
});

afterEach(() => {
  act(() => root.unmount());
  container.remove();
});

describe("NewDatasetButton", () => {
  it("names its action in a tooltip on keyboard focus", async () => {
    await userEvent.setup().tab();

    expect(document.activeElement?.getAttribute("aria-label")).toBe(
      "Create a new dataset"
    );
    expect(document.querySelector("[role='tooltip']")?.textContent).toBe(
      "Create a new dataset"
    );
  });

  it("still opens the create form when pressed", async () => {
    await userEvent
      .setup()
      .click(
        container.querySelector<HTMLButtonElement>(
          "button[aria-label='Create a new dataset']"
        )!
      );

    expect(document.body.textContent).toContain("Create New Dataset");
  });
});
