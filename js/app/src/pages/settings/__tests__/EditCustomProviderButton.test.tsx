import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { useModelMenuData } from "@phoenix/components/generative/useModelMenuData";
import { CredentialsProvider } from "@phoenix/contexts/CredentialsContext";
import { ThemeProvider } from "@phoenix/contexts/ThemeContext";

import { EditCustomProviderButton } from "../EditCustomProviderButton";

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

function renderEditButton({
  environment,
}: {
  environment: ReturnType<typeof createMockEnvironment>;
}) {
  return act(async () => {
    root.render(
      <RelayEnvironmentProvider environment={environment}>
        <ThemeProvider themeMode="light" disableBodyTheme>
          <EditCustomProviderButton
            providerId="provider-id"
            providerName="proxy"
          />
        </ThemeProvider>
      </RelayEnvironmentProvider>
    );
  });
}

/** Open the edit dialog and answer its provider query with `provider` fields. */
async function openEditDialog({
  environment,
  user,
  provider,
}: {
  environment: ReturnType<typeof createMockEnvironment>;
  user: ReturnType<typeof userEvent.setup>;
  provider: Record<string, unknown>;
}) {
  const edit = container.querySelector<HTMLButtonElement>(
    'button[aria-label="Edit provider"]'
  );
  if (!edit) throw new Error("Missing edit button");
  await act(() => user.click(edit));
  await act(async () => {
    environment.mock.resolveMostRecentOperation((operation) =>
      MockPayloadGenerator.generate(operation, {
        Node: () => ({ __typename: "GenerativeModelCustomProvider" }),
        GenerativeModelCustomProvider: () => ({
          id: "provider-id",
          name: "proxy",
          description: null,
          sdk: "OPENAI",
          provider: "openai",
          user: null,
          ...provider,
        }),
      })
    );
  });
  const dialog = document.querySelector('[role="dialog"]');
  if (!dialog) throw new Error("Missing dialog");
  return dialog;
}

function findButton({ dialog, name }: { dialog: Element; name: string }) {
  const button = [...dialog.querySelectorAll("button")].find(
    (candidate) => candidate.textContent === name
  );
  if (!button) throw new Error(`Missing ${name} button`);
  return button;
}

it("preserves saved models when repairing an unreadable connection", async () => {
  const environment = createMockEnvironment();
  const user = userEvent.setup();
  await renderEditButton({ environment });
  const dialog = await openEditDialog({
    environment,
    user,
    provider: {
      models: {
        chat: { names: ["chat-custom"] },
        decision: { names: ["decision-custom"] },
      },
      config: {
        __typename: "UnparsableConfig",
        parseError: "Cannot decrypt",
      },
    },
  });
  expect(dialog.textContent).toContain("Cannot decrypt");
  expect(
    dialog.querySelector<HTMLInputElement>('input[role="switch"]')?.checked
  ).toBe(true);
  const values = [...dialog.querySelectorAll<HTMLInputElement>("input")].map(
    (input) => input.value
  );
  expect(values).toContain("chat-custom");
  expect(values).toContain("decision-custom");

  const apiKey = dialog.querySelector<HTMLInputElement>(
    'input[placeholder="sk-..."]'
  );
  if (!apiKey) throw new Error("Missing API key input");
  await act(() => user.type(apiKey, "sk-new"));
  await act(() => user.click(findButton({ dialog, name: "Update Provider" })));
  const input =
    environment.mock.getMostRecentOperation().request.variables.input;
  expect(input.clientConfig.openai.openaiAuthenticationMethod).toEqual({
    apiKey: "sk-new",
  });
  expect(input.models).toBeUndefined();
});

it("updates a mounted model menu's custom provider model names in the Relay store on patch", async () => {
  const environment = createMockEnvironment();
  const user = userEvent.setup();
  function MenuReader() {
    const chat = useModelMenuData({
      modelType: "CHAT",
      includeDecisionModels: true,
    });
    const decision = useModelMenuData({
      modelType: "DECISION",
      includeDecisionModels: true,
    });
    return (
      <output>
        {JSON.stringify({
          chat: chat.customProviders[0]?.modelNames ?? [],
          decision: decision.customProviders[0]?.modelNames ?? [],
        })}
      </output>
    );
  }

  const readMenuModels = () =>
    JSON.parse(container.querySelector("output")?.textContent ?? "{}");

  await act(async () => {
    root.render(
      <RelayEnvironmentProvider environment={environment}>
        <ThemeProvider themeMode="light" disableBodyTheme>
          <CredentialsProvider>
            <Suspense fallback={null}>
              <MenuReader />
            </Suspense>
            <EditCustomProviderButton
              providerId="provider-id"
              providerName="proxy"
            />
          </CredentialsProvider>
        </ThemeProvider>
      </RelayEnvironmentProvider>
    );
  });

  // Resolve initial useModelMenuDataQuery
  await act(async () => {
    environment.mock.resolveMostRecentOperation((operation) =>
      MockPayloadGenerator.generate(operation, {
        GenerativeModelCustomProvider: () => ({
          id: "provider-id",
          name: "proxy",
          sdk: "OPENAI",
          modelTypes: ["CHAT"],
          modelNames: ["old-chat"],
          decisionModelNames: [],
        }),
      })
    );
  });
  expect(readMenuModels()).toEqual({ chat: ["old-chat"], decision: [] });

  const dialog = await openEditDialog({
    environment,
    user,
    provider: {
      models: {
        chat: { names: ["old-chat"] },
        decision: null,
      },
      config: {
        __typename: "OpenAICustomProviderConfig",
        openaiApiType: "RESPONSES",
        openaiAuthenticationMethod: { apiKey: "sk-stored" },
        openaiClientKwargs: null,
      },
    },
  });
  const switchInput = dialog.querySelector<HTMLInputElement>(
    'input[role="switch"]'
  );
  if (!switchInput) throw new Error("Missing decision switch");
  await act(() => user.click(switchInput));

  await act(() => user.click(findButton({ dialog, name: "Update Provider" })));

  await act(async () => {
    environment.mock.resolveMostRecentOperation((operation) =>
      MockPayloadGenerator.generate(operation, {
        GenerativeModelCustomProvider: () => ({
          id: "provider-id",
          name: "proxy",
          description: null,
          sdk: "OPENAI",
          provider: "openai",
          modelTypes: ["CHAT", "DECISION"],
          modelNames: ["new-chat"],
          decisionModelNames: ["gpt-6-luna"],
        }),
      })
    );
  });

  expect(readMenuModels()).toEqual({
    chat: ["new-chat"],
    decision: ["gpt-6-luna"],
  });
});

it("keeps served models when the SDK changes to Azure OpenAI", async () => {
  const environment = createMockEnvironment();
  const user = userEvent.setup();
  await renderEditButton({ environment });
  const dialog = await openEditDialog({
    environment,
    user,
    provider: {
      models: {
        chat: { names: ["chat-custom"] },
        decision: { names: ["decision-custom"] },
      },
      config: {
        __typename: "OpenAICustomProviderConfig",
        openaiApiType: "RESPONSES",
        openaiAuthenticationMethod: { apiKey: "sk-stored" },
        openaiClientKwargs: null,
      },
    },
  });
  const sdkSelect = dialog.querySelector<HTMLButtonElement>(
    'button[aria-haspopup="listbox"]'
  );
  if (!sdkSelect) throw new Error("Missing SDK select");
  await act(() => user.click(sdkSelect));
  const azureOption = [
    ...document.querySelectorAll<HTMLElement>('[role="option"]'),
  ].find((option) => option.textContent === "Azure OpenAI");
  if (!azureOption) throw new Error("Missing Azure OpenAI option");
  await act(() => user.click(azureOption));

  const endpoint = dialog.querySelector<HTMLInputElement>(
    'input[name="azure_endpoint"]'
  );
  const apiKey = dialog.querySelector<HTMLInputElement>(
    'input[name="azure_api_key"]'
  );
  if (!endpoint) throw new Error("Missing Azure endpoint");
  if (!apiKey) throw new Error("Missing Azure API key");
  await act(() => user.type(endpoint, "https://res.openai.azure.com"));
  await act(() => user.type(apiKey, "az-key"));

  await act(() => user.click(findButton({ dialog, name: "Update Provider" })));

  const input =
    environment.mock.getMostRecentOperation().request.variables.input;
  expect(
    input.clientConfig.azureOpenai.azureOpenaiClientKwargs.azureEndpoint
  ).toBe("https://res.openai.azure.com");
  expect(
    input.clientConfig.azureOpenai.azureOpenaiAuthenticationMethod
  ).toEqual({ apiKey: "az-key" });
  expect(input.models).toBeUndefined();
});

it("tests an existing provider's connection by its ID and clears the server's re-enter error on resubmit", async () => {
  const environment = createMockEnvironment();
  const user = userEvent.setup();
  await renderEditButton({ environment });
  const dialog = await openEditDialog({
    environment,
    user,
    provider: {
      models: { chat: { names: [] }, decision: null },
      config: {
        __typename: "UnparsableConfig",
        parseError: "Cannot decrypt",
      },
    },
  });
  const apiKey = dialog.querySelector<HTMLInputElement>(
    'input[placeholder="sk-..."]'
  );
  if (!apiKey) throw new Error("Missing API key input");
  await act(() => user.type(apiKey, "sk-new"));

  await act(() => user.click(findButton({ dialog, name: "Test connection" })));
  const testOperation = environment.mock.getMostRecentOperation();
  expect(testOperation.request.variables.providerId).toBe("provider-id");
  await act(async () => {
    environment.mock.resolve(
      testOperation,
      MockPayloadGenerator.generate(testOperation)
    );
  });

  const reenterMessage = "Enter the credential again.";
  await act(() => user.click(findButton({ dialog, name: "Update Provider" })));
  const patchOperation = environment.mock.getMostRecentOperation();
  expect(patchOperation.request.node.operation.name).toBe(
    "EditCustomProviderButtonPatchMutation"
  );
  await act(async () => {
    environment.mock.reject(
      patchOperation,
      new Error(
        `Error fetching GraphQL query 'PatchMutation' with variables '{}': ${JSON.stringify([{ message: reenterMessage }])}`
      )
    );
  });
  expect(dialog.textContent).toContain(reenterMessage);

  await act(() => user.click(findButton({ dialog, name: "Update Provider" })));
  expect(dialog.textContent).not.toContain(reenterMessage);
});
