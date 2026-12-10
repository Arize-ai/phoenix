import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { PreferencesProvider, ThemeProvider } from "@phoenix/contexts";
import { PlaygroundContext } from "@phoenix/contexts/PlaygroundContext";
import type { PlaygroundStore } from "@phoenix/store";
import type { PlaygroundNormalizedInstance } from "@phoenix/store/playground";
import { createPlaygroundStore } from "@phoenix/store/playground";

import { TaskMenu } from "../TaskMenu";

installTestMatchMedia();
installTestStorage();

const PROMPT_ID = "UHJvbXB0OjE=";
const PROMPT_VERSION_ID = "UHJvbXB0VmVyc2lvbjox";

function createTestEnvironment() {
  const environment = createMockEnvironment();
  environment.mock.queueOperationResolver((operation) =>
    MockPayloadGenerator.generate(operation, {
      Prompt: () => ({
        __typename: "Prompt",
        id: PROMPT_ID,
        name: "my-prompt",
        versionTags: [],
      }),
      PromptVersion: () => ({
        id: PROMPT_VERSION_ID,
        createdAt: "2026-01-01T00:00:00.000Z",
        description: null,
        tags: [],
      }),
      // Product queries carry no scalar type info, so booleans reach the
      // String resolver; key them by schema field name
      String: ({ name }) => (name === "isLatest" ? true : undefined),
    })
  );
  return environment;
}

function createStoreWithSavedPrompt(
  prompt: NonNullable<PlaygroundNormalizedInstance["prompt"]>
) {
  const store = createPlaygroundStore({
    modelConfigByProvider: {},
    datasetId: null,
  });
  const instanceId = store.getState().instances[0].id;
  store.getState().updateInstance({
    instanceId,
    patch: { prompt },
    dirty: false,
  });
  return { store, instanceId };
}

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

async function renderTaskMenu({
  store,
  instanceId,
}: {
  store: PlaygroundStore;
  instanceId: number;
}) {
  await act(async () => {
    root.render(
      <RelayEnvironmentProvider environment={createTestEnvironment()}>
        <ThemeProvider themeMode="light" disableBodyTheme>
          <PreferencesProvider>
            <PlaygroundContext.Provider value={store}>
              <Suspense fallback={<div>loading</div>}>
                <TaskMenu instanceId={instanceId} />
              </Suspense>
            </PlaygroundContext.Provider>
          </PreferencesProvider>
        </ThemeProvider>
      </RelayEnvironmentProvider>
    );
  });
}

function findDetachButton() {
  return container.querySelector<HTMLButtonElement>(
    'button[aria-label="Detach prompt"]'
  );
}

function getDetachButton() {
  const detachButton = findDetachButton();
  if (!detachButton) {
    throw new Error("Expected the detach prompt button to render");
  }
  return detachButton;
}

describe("TaskMenu", () => {
  it("detaches the loaded prompt and keeps its template", async () => {
    const { store, instanceId } = createStoreWithSavedPrompt({
      id: PROMPT_ID,
      name: "my-prompt",
      version: PROMPT_VERSION_ID,
      tag: null,
    });
    const templateBefore = store.getState().instances[0].template;
    await renderTaskMenu({ store, instanceId });

    expect(container.textContent).toContain("my-prompt");

    await act(async () => {
      getDetachButton().click();
    });

    expect(store.getState().instances[0].prompt).toBeNull();
    expect(store.getState().instances[0].template).toBe(templateBefore);
    expect(container.textContent).toContain("Select a task");
    expect(findDetachButton()).toBeNull();
  });

  it("offers to detach a loaded prompt missing from the prompt list", async () => {
    const { store, instanceId } = createStoreWithSavedPrompt({
      id: "UHJvbXB0OjI1MA==",
      name: "prompt-250",
      version: "UHJvbXB0VmVyc2lvbjoyNTA=",
      tag: null,
    });
    await renderTaskMenu({ store, instanceId });

    expect(container.textContent).toContain("prompt-250");

    await act(async () => {
      getDetachButton().click();
    });

    expect(store.getState().instances[0].prompt).toBeNull();
  });
});
