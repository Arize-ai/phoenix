import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { Group, Panel } from "react-resizable-panels";
import { createMockEnvironment } from "relay-test-utils";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts";

import { DatasetVersionsAsidePanel } from "../DatasetVersionsAside";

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

describe("DatasetVersionsAsidePanel", () => {
  it("closes from its own close button", async () => {
    const onIsOpenChange = vi.fn();
    await act(async () => {
      root.render(
        <RelayEnvironmentProvider environment={createMockEnvironment()}>
          <ThemeProvider themeMode="dark">
            <Group orientation="horizontal">
              <Panel>table</Panel>
              <DatasetVersionsAsidePanel
                datasetId="dataset-1"
                isOpen
                onIsOpenChange={onIsOpenChange}
              />
            </Group>
          </ThemeProvider>
        </RelayEnvironmentProvider>
      );
    });
    const closeButton = container.querySelector<HTMLButtonElement>(
      'button[aria-label="Close versions"]'
    );
    expect(closeButton).not.toBeNull();
    await userEvent.setup().click(closeButton!);
    expect(onIsOpenChange).toHaveBeenLastCalledWith(false);
  });
});
