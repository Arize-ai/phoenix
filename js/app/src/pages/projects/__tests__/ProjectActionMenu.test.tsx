import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment } from "relay-test-utils";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import type { NotificationQueue } from "@phoenix/contexts";
import {
  createToastQueue,
  ThemeProvider,
  ToastQueueProvider,
} from "@phoenix/contexts";

import { ProjectActionMenu } from "../ProjectActionMenu";

installTestMatchMedia();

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

function renderProjectActionMenu() {
  const environment = createMockEnvironment();
  const queue = createToastQueue();
  const onProjectDelete = vi.fn();
  const onProjectClear = vi.fn();
  const onProjectRemoveData = vi.fn();
  act(() => {
    root.render(
      <RelayEnvironmentProvider environment={environment}>
        <ToastQueueProvider queue={queue}>
          <ThemeProvider themeMode="light">
            <ProjectActionMenu
              projectId="UHJvamVjdDox"
              projectName="my-project"
              onProjectDelete={onProjectDelete}
              onProjectClear={onProjectClear}
              onProjectRemoveData={onProjectRemoveData}
            />
          </ThemeProvider>
        </ToastQueueProvider>
      </RelayEnvironmentProvider>
    );
  });
  return {
    environment,
    queue,
    onProjectDelete,
    onProjectClear,
    onProjectRemoveData,
  };
}

function getButton({ text }: { text: string }): HTMLButtonElement {
  const button = Array.from(
    document.querySelectorAll<HTMLButtonElement>("button")
  ).find((candidate) => candidate.textContent?.trim() === text);
  if (!button) {
    throw new Error(`Expected a button with the text "${text}"`);
  }
  return button;
}

function getMenuItem({ text }: { text: string }): HTMLElement {
  const menuItem = Array.from(
    document.querySelectorAll<HTMLElement>('[role="menuitem"]')
  ).find((candidate) => candidate.textContent?.trim() === text);
  if (!menuItem) {
    throw new Error(`Expected a menu item with the text "${text}"`);
  }
  return menuItem;
}

async function openProjectAction({ action }: { action: string }) {
  const user = userEvent.setup();
  const trigger = container.querySelector<HTMLButtonElement>("button");
  if (!trigger) {
    throw new Error("Expected the project action menu trigger");
  }
  await act(async () => user.click(trigger));
  await act(async () => user.click(getMenuItem({ text: action })));
}

async function resolveMutationWithErrors({
  environment,
  field,
  message,
}: {
  environment: ReturnType<typeof createMockEnvironment>;
  field: string;
  message: string;
}) {
  await act(async () => {
    environment.mock.resolveMostRecentOperation({
      data: { [field]: { __typename: "Query" } },
      errors: [{ message }],
    });
  });
}

function getToastContents(queue: NotificationQueue) {
  return queue.visibleToasts.map((toast) => toast.content);
}

describe("ProjectActionMenu mutation errors", () => {
  it("surfaces an error and skips the callback when delete returns GraphQL errors", async () => {
    const { environment, queue, onProjectDelete } = renderProjectActionMenu();
    await openProjectAction({ action: "Delete" });
    await act(async () =>
      userEvent.setup().click(getButton({ text: "Delete Project" }))
    );
    await resolveMutationWithErrors({
      environment,
      field: "deleteProject",
      message: "Project is locked",
    });

    expect(onProjectDelete).not.toHaveBeenCalled();
    expect(getToastContents(queue)).toEqual([
      {
        title: "Failed to delete project",
        message: "Project is locked",
        variant: "error",
      },
    ]);
  });

  it("surfaces an error and skips the callback when clear returns GraphQL errors", async () => {
    const { environment, queue, onProjectClear } = renderProjectActionMenu();
    await openProjectAction({ action: "Clear All Data" });
    await act(async () =>
      userEvent.setup().click(getButton({ text: "Clear" }))
    );
    await resolveMutationWithErrors({
      environment,
      field: "clearProject",
      message: "Project is locked",
    });

    expect(onProjectClear).not.toHaveBeenCalled();
    expect(getToastContents(queue)).toEqual([
      {
        title: "Failed to clear project",
        message: "Project is locked",
        variant: "error",
      },
    ]);
  });

  it("surfaces an error and skips the callback when remove data returns GraphQL errors", async () => {
    const { environment, queue, onProjectRemoveData } =
      renderProjectActionMenu();
    await openProjectAction({ action: "Remove Data" });
    const form = document.querySelector<HTMLFormElement>("form");
    if (!form) {
      throw new Error("Expected the remove data form");
    }
    await act(async () => form.requestSubmit());
    await resolveMutationWithErrors({
      environment,
      field: "clearProject",
      message: "Project is locked",
    });

    expect(onProjectRemoveData).not.toHaveBeenCalled();
    expect(getToastContents(queue)).toEqual([
      {
        title: "Failed to remove project data",
        message: "Project is locked",
        variant: "error",
      },
    ]);
  });

  it("surfaces an error when delete fails at the network level", async () => {
    const { environment, queue, onProjectDelete } = renderProjectActionMenu();
    await openProjectAction({ action: "Delete" });
    await act(async () =>
      userEvent.setup().click(getButton({ text: "Delete Project" }))
    );
    await act(async () => {
      environment.mock.rejectMostRecentOperation(new Error("Network error"));
    });

    expect(onProjectDelete).not.toHaveBeenCalled();
    expect(getToastContents(queue)).toEqual([
      {
        title: "Failed to delete project",
        message: "Network error",
        variant: "error",
      },
    ]);
  });

  it("deletes the project when the mutation succeeds", async () => {
    const { environment, queue, onProjectDelete } = renderProjectActionMenu();
    await openProjectAction({ action: "Delete" });
    await act(async () =>
      userEvent.setup().click(getButton({ text: "Delete Project" }))
    );
    await act(async () => {
      environment.mock.resolveMostRecentOperation({
        data: { deleteProject: { __typename: "Query" } },
      });
    });

    expect(onProjectDelete).toHaveBeenCalledTimes(1);
    expect(getToastContents(queue)).toEqual([]);
  });
});
