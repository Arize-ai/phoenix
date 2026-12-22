import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts";

import { DatasetSelectorPopoverContent } from "../DatasetSelectorPopoverContent";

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

describe("DatasetSelectorPopoverContent", () => {
  it("labels the create-dataset action and names it in a tooltip", async () => {
    const onCreateNewDataset = vi.fn();
    const environment = createMockEnvironment();
    await act(async () => {
      root.render(
        <RelayEnvironmentProvider environment={environment}>
          <ThemeProvider themeMode="dark">
            <Suspense fallback="loading">
              <DatasetSelectorPopoverContent
                onCreateNewDataset={onCreateNewDataset}
                onDatasetSelected={() => {}}
              />
            </Suspense>
          </ThemeProvider>
        </RelayEnvironmentProvider>
      );
    });
    await act(async () => {
      environment.mock.resolveMostRecentOperation((operation) =>
        MockPayloadGenerator.generate(operation)
      );
    });
    const createButton = container.querySelector<HTMLButtonElement>(
      "button[aria-label='Create a new dataset']"
    );
    expect(createButton).not.toBeNull();

    act(() => createButton!.focus());
    expect(document.querySelector("[role='tooltip']")?.textContent).toBe(
      "Create a new dataset"
    );

    await userEvent.setup().click(createButton!);
    expect(onCreateNewDataset).toHaveBeenCalledTimes(1);
  });
});
