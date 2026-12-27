import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter } from "react-router";
import { createMockEnvironment } from "relay-test-utils";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import {
  createToastQueue,
  ThemeProvider,
  ToastQueueProvider,
} from "@phoenix/contexts";

import { CloneDecisionDialog } from "../CloneDecisionDialog";

installTestMatchMedia();
installTestStorage();

describe("CloneDecisionDialog", () => {
  let container: HTMLDivElement;
  let root: Root;
  let environment: ReturnType<typeof createMockEnvironment>;

  beforeEach(async () => {
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
    environment = createMockEnvironment();
    await act(async () => {
      root.render(
        <MemoryRouter>
          <RelayEnvironmentProvider environment={environment}>
            <ToastQueueProvider queue={createToastQueue()}>
              <ThemeProvider themeMode="light" disableBodyTheme>
                <CloneDecisionDialog
                  decisionId="decision-1"
                  decisionName="refund"
                />
              </ThemeProvider>
            </ToastQueueProvider>
          </RelayEnvironmentProvider>
        </MemoryRouter>
      );
    });
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  function getNameInput(): HTMLInputElement {
    const input =
      container.querySelector<HTMLInputElement>('input[name="name"]');
    expect(input).not.toBeNull();
    return input!;
  }

  async function submit() {
    await act(async () =>
      container
        .querySelector<HTMLButtonElement>('button[type="submit"]')!
        .click()
    );
  }

  it("formats the name as it is typed and clones under it", async () => {
    const user = userEvent.setup();
    await act(async () => {
      await user.clear(getNameInput());
      await user.type(getNameInput(), "My Refund Policy! ");
    });
    expect(getNameInput().value).toBe("my-refund-policy-");

    await act(async () => user.tab());
    expect(getNameInput().value).toBe("my-refund-policy");

    await submit();
    expect(
      environment.mock.getMostRecentOperation().request.variables.input
    ).toMatchObject({ decisionId: "decision-1", name: "my-refund-policy" });
  });

  it("waits for a submit to say the name matches the original", async () => {
    const message = "Name must be different from the original decision name";
    const user = userEvent.setup();
    await act(async () => {
      await user.clear(getNameInput());
      await user.type(getNameInput(), "Refund");
    });
    expect(container.textContent).not.toContain(message);

    await submit();
    expect(container.textContent).toContain(message);
    expect(environment.mock.getAllOperations()).toHaveLength(0);
  });
});
