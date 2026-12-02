import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMemoryRouter, RouterProvider } from "react-router";
import { createMockEnvironment } from "relay-test-utils";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import {
  createToastQueue,
  ThemeProvider,
  ToastQueueProvider,
} from "@phoenix/contexts";

import { ExperimentActionMenu } from "../ExperimentActionMenu";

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

describe("ExperimentActionMenu", () => {
  it("disables Delete Experiment while deleting and clears error on retry", async () => {
    const environment = createMockEnvironment();
    const queue = createToastQueue();
    const router = createMemoryRouter(
      [
        {
          path: "/datasets/:datasetId/experiments",
          element: (
            <ExperimentActionMenu
              experimentId="exp-1"
              metadata={null}
              canDeleteExperiment={true}
              onExperimentDeleted={vi.fn()}
              canEditExperiment={false}
            />
          ),
        },
      ],
      { initialEntries: ["/datasets/ds-1/experiments"] }
    );

    act(() => {
      root.render(
        <RelayEnvironmentProvider environment={environment}>
          <ToastQueueProvider queue={queue}>
            <ThemeProvider themeMode="dark">
              <RouterProvider router={router} />
            </ThemeProvider>
          </ToastQueueProvider>
        </RelayEnvironmentProvider>
      );
    });

    const menuTrigger = document.querySelector(
      'button[aria-label="Experiment action menu"]'
    ) as HTMLButtonElement | null;
    expect(menuTrigger).not.toBeNull();

    await act(async () => {
      menuTrigger!.click();
    });

    const deleteItem = Array.from(
      document.querySelectorAll('[role="menuitem"]')
    ).find((el) => el.textContent?.includes("Delete"));
    expect(deleteItem).toBeDefined();

    await act(async () => {
      (deleteItem as HTMLElement).click();
    });

    const getDeleteBtn = () =>
      Array.from(document.querySelectorAll("button")).find((btn) =>
        btn.textContent?.includes("Delete Experiment")
      );

    expect(getDeleteBtn()?.disabled).toBe(false);

    await act(async () => {
      getDeleteBtn()!.click();
    });

    expect(getDeleteBtn()?.disabled).toBe(true);

    act(() => {
      environment.mock.rejectMostRecentOperation(new Error("Boom"));
    });

    expect(document.body.textContent).toContain("Failed to delete experiment");
    expect(getDeleteBtn()?.disabled).toBe(false);

    await act(async () => {
      getDeleteBtn()!.click();
    });

    expect(document.body.textContent).not.toContain(
      "Failed to delete experiment"
    );
    expect(getDeleteBtn()?.disabled).toBe(true);
  });
});
