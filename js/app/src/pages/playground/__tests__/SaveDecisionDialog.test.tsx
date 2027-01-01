import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { IDENTIFIER_ERROR_MESSAGES } from "@phoenix/constants";
import {
  createToastQueue,
  ThemeProvider,
  ToastQueueProvider,
} from "@phoenix/contexts";
import { PlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { createPlaygroundStore } from "@phoenix/store/playground";

import { SaveDecisionDialog } from "../SaveDecisionDialog";

installTestMatchMedia();
installTestStorage();

const EXISTING_DECISION_NAME = "abc";

describe("SaveDecisionDialog", () => {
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

  async function renderSaveDecisionDialog() {
    const environment = createMockEnvironment();
    environment.mock.queueOperationResolver((operation) =>
      MockPayloadGenerator.generate(operation, {
        Decision: () => ({
          id: "decision-abc",
          name: EXISTING_DECISION_NAME,
          versionTags: [],
        }),
      })
    );
    const store = createPlaygroundStore({ modelConfigByProvider: {} });
    const instanceId = store.getState().instances[0].id;
    await act(async () => {
      root.render(
        <RelayEnvironmentProvider environment={environment}>
          <ToastQueueProvider queue={createToastQueue()}>
            <ThemeProvider themeMode="light" disableBodyTheme>
              <PlaygroundContext.Provider value={store}>
                <SaveDecisionDialog instanceId={instanceId} />
              </PlaygroundContext.Provider>
            </ThemeProvider>
          </ToastQueueProvider>
        </RelayEnvironmentProvider>
      );
    });
  }

  function getDecisionInput(): HTMLInputElement {
    const input = container.querySelector<HTMLInputElement>(
      'input[placeholder="Select or enter a new decision name"]'
    );
    expect(input).not.toBeNull();
    return input!;
  }

  function getSubmitButton(): HTMLButtonElement {
    const button = container.querySelector<HTMLButtonElement>(
      'button[type="submit"]'
    );
    expect(button).not.toBeNull();
    return button!;
  }

  it("keeps the typed text when it extends an existing decision name", async () => {
    await renderSaveDecisionDialog();
    const user = userEvent.setup();
    const input = getDecisionInput();

    await act(async () => user.type(input, EXISTING_DECISION_NAME));
    expect(getDecisionInput().value).toBe("abc");
    expect(getSubmitButton().textContent).toBe("Save new version");

    await act(async () => user.type(getDecisionInput(), "_"));
    expect(getDecisionInput().value).toBe("abc_");
    expect(container.textContent).not.toContain("Cannot be empty");

    await act(async () => user.type(getDecisionInput(), "v2"));
    expect(getDecisionInput().value).toBe("abc_v2");
    expect(getSubmitButton().textContent).toBe("Create decision");
    expect(getSubmitButton().disabled).toBe(false);
  });

  it("formats a new decision name as it is typed", async () => {
    await renderSaveDecisionDialog();
    const user = userEvent.setup();

    await act(async () => user.type(getDecisionInput(), "My New Decision!"));
    expect(getDecisionInput().value).toBe("my-new-decision");
    expect(getSubmitButton().textContent).toBe("Create decision");
    expect(getSubmitButton().disabled).toBe(false);
  });

  it("selects the existing decision when trimming on blur leaves its name", async () => {
    await renderSaveDecisionDialog();
    const user = userEvent.setup();

    await act(async () => user.type(getDecisionInput(), "Abc "));
    expect(getDecisionInput().value).toBe("abc-");
    expect(getSubmitButton().textContent).toBe("Create decision");

    await act(async () => user.tab());
    expect(getDecisionInput().value).toBe("abc");
    expect(getSubmitButton().textContent).toBe("Save new version");
  });

  it("waits until the name field loses focus to show an error", async () => {
    await renderSaveDecisionDialog();
    const user = userEvent.setup();

    await act(async () => user.type(getDecisionInput(), "a{Backspace}"));
    expect(container.textContent).not.toContain(
      IDENTIFIER_ERROR_MESSAGES.empty
    );

    await act(async () => user.tab());
    expect(container.textContent).toContain(IDENTIFIER_ERROR_MESSAGES.empty);
  });
});
