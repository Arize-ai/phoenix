import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment } from "relay-test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { ThemeProvider } from "@phoenix/contexts";

import { DeleteDatasetDialog } from "../DeleteDatasetDialog";

installTestMatchMedia();
installTestStorage();

let container: HTMLDivElement;
let root: Root;

beforeEach(() => {
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
});

describe("DeleteDatasetDialog", () => {
  it("clears the previous error while a retry delete is in flight", async () => {
    const environment = createMockEnvironment();
    act(() => {
      root.render(
        <RelayEnvironmentProvider environment={environment}>
          <ThemeProvider themeMode="dark">
            <DeleteDatasetDialog
              datasetId="ds-1"
              datasetName="demo"
              onDatasetDelete={vi.fn()}
              isOpen={true}
              onOpenChange={vi.fn()}
            />
          </ThemeProvider>
        </RelayEnvironmentProvider>
      );
    });

    const deleteButton = Array.from(document.querySelectorAll("button")).find(
      (btn) => btn.textContent?.includes("Delete Dataset")
    );
    expect(deleteButton).toBeDefined();

    await act(async () => {
      deleteButton!.click();
    });

    act(() => {
      environment.mock.rejectMostRecentOperation(new Error("Delete failed"));
    });
    expect(document.body.textContent).toContain("Delete failed");

    await act(async () => {
      deleteButton!.click();
    });
    expect(document.body.textContent).not.toContain("Delete failed");
  });
});
