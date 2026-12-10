import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment } from "relay-test-utils";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import {
  createToastQueue,
  ToastQueueProvider,
} from "@phoenix/contexts/NotificationContext";
import { PlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import { PreferencesProvider } from "@phoenix/contexts/PreferencesContext";
import { ThemeProvider } from "@phoenix/contexts/ThemeContext";
import { createPlaygroundStore } from "@phoenix/store/playground";

import { ModelParametersConfigButton } from "../ModelParametersConfigButton";

installTestMatchMedia();
installTestStorage();

const SPAN_BASE_URL = "https://llm-gateway.example.com/anthropic";

describe("ModelParametersConfigButton", () => {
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

  async function openModelParameters({
    provider,
    baseUrl,
  }: {
    provider: ModelProvider;
    baseUrl: string | null;
  }) {
    const store = createPlaygroundStore({ modelConfigByProvider: {} });
    const instance = store.getState().instances[0];
    store.getState().updateInstance({
      dirty: false,
      instanceId: instance.id,
      patch: {
        model: { ...instance.model, provider, baseUrl },
      },
    });
    await act(async () => {
      root.render(
        <ThemeProvider themeMode="light" disableBodyTheme>
          <RelayEnvironmentProvider environment={createMockEnvironment()}>
            <ToastQueueProvider queue={createToastQueue()}>
              <PreferencesProvider>
                <PlaygroundContext.Provider value={store}>
                  <ModelParametersConfigButton
                    playgroundInstanceId={instance.id}
                  />
                </PlaygroundContext.Provider>
              </PreferencesProvider>
            </ToastQueueProvider>
          </RelayEnvironmentProvider>
        </ThemeProvider>
      );
    });
    await act(async () => {
      container
        .querySelector<HTMLButtonElement>(
          '[aria-label="Configure model parameters"]'
        )!
        .click();
    });
  }

  function findInputByLabel(labelText: string) {
    const label = Array.from(document.querySelectorAll("label")).find(
      (element) => element.textContent === labelText
    );
    return label?.htmlFor
      ? document.querySelector<HTMLInputElement>(
          `#${CSS.escape(label.htmlFor)}`
        )
      : null;
  }

  it("shows the base URL an Anthropic span replay carries", async () => {
    await openModelParameters({
      provider: "ANTHROPIC",
      baseUrl: SPAN_BASE_URL,
    });
    expect(findInputByLabel("Base URL")?.value).toBe(SPAN_BASE_URL);
  });

  it("asks Azure OpenAI for an endpoint instead of a base URL", async () => {
    await openModelParameters({ provider: "AZURE_OPENAI", baseUrl: null });
    expect(findInputByLabel("Endpoint")).not.toBeNull();
    expect(findInputByLabel("Base URL")).toBeNull();
  });
});
