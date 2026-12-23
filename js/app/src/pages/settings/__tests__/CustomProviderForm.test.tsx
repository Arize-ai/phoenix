import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment } from "relay-test-utils";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts/ThemeContext";

import { CREDENTIAL_REENTRY_MESSAGE } from "../credentialReentry";
import { ProviderForm, type ProviderFormData } from "../CustomProviderForm";
import { createDefaultFormData } from "../customProviderFormUtils";

installTestMatchMedia();

describe("CustomProviderForm decision models", () => {
  let container: HTMLDivElement;
  let root: Root;
  let environment: ReturnType<typeof createMockEnvironment>;

  beforeEach(() => {
    environment = createMockEnvironment();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  function render({
    initialValues,
    onSubmit = vi.fn(),
    onDirtyChange,
    providerId,
  }: {
    initialValues?: ProviderFormData;
    onSubmit?: (data: ProviderFormData) => void;
    onDirtyChange?: (isDirty: boolean) => void;
    providerId?: string;
  } = {}) {
    act(() => {
      root.render(
        <RelayEnvironmentProvider environment={environment}>
          <ThemeProvider themeMode="light" disableBodyTheme>
            <ProviderForm
              onSubmit={onSubmit}
              onCancel={vi.fn()}
              initialValues={initialValues}
              providerId={providerId}
              onDirtyChange={onDirtyChange}
            />
          </ThemeProvider>
        </RelayEnvironmentProvider>
      );
    });
  }

  const decisionSwitch = () => {
    const input = container.querySelector<HTMLInputElement>(
      'input[role="switch"]'
    );
    if (!input) throw new Error("no decision models switch");
    return input;
  };
  const findButton = (label: string) => {
    const button = [...container.querySelectorAll("button")].find(
      (candidate) => candidate.textContent === label
    );
    if (!button) throw new Error(`no button labeled ${label}`);
    return button;
  };
  const input = (placeholder: string) => {
    const element = container.querySelector<HTMLInputElement>(
      `input[placeholder="${placeholder}"]`
    );
    if (!element) throw new Error(`no input with placeholder ${placeholder}`);
    return element;
  };
  const chooseOption = async ({
    selectLabel,
    optionLabel,
  }: {
    selectLabel: string;
    optionLabel: string;
  }) => {
    const user = userEvent.setup();
    const trigger = [
      ...container.querySelectorAll<HTMLButtonElement>(
        'button[aria-haspopup="listbox"]'
      ),
    ].find((candidate) =>
      candidate
        .getAttribute("aria-labelledby")
        ?.split(" ")
        .some((id) =>
          document.getElementById(id)?.textContent?.startsWith(selectLabel)
        )
    );
    if (!trigger) throw new Error(`no select labeled ${selectLabel}`);
    await act(() => user.click(trigger));
    const option = [
      ...document.querySelectorAll<HTMLElement>('[role="option"]'),
    ].find((candidate) => candidate.textContent === optionLabel);
    if (!option) throw new Error(`no option ${optionLabel}`);
    await act(() => user.click(option));
  };
  const inputByName = (name: string) => {
    const element = container.querySelector<HTMLInputElement>(
      `input[name="${name}"]`
    );
    if (!element) throw new Error(`no input named ${name}`);
    return element;
  };

  it("turns decision models on without a URL of their own", async () => {
    const user = userEvent.setup();
    render();
    expect(decisionSwitch().checked).toBe(false);
    await act(() => user.click(decisionSwitch()));
    expect(decisionSwitch().checked).toBe(true);
    expect(container.textContent).not.toContain("Decision base URL");
    expect(container.textContent).not.toContain("POST ");
  });

  it("runs an OpenAI provider's decisions over its own protocol, with no other choice", async () => {
    const user = userEvent.setup();
    render();
    await act(() => user.click(decisionSwitch()));
    expect(container.textContent).toContain("OpenAI Decisions API");
    expect(container.textContent).not.toContain("Decision client");
  });

  it("names each section by its own heading", () => {
    render();
    const sectionNames = [...container.querySelectorAll("section")].map(
      (section) => {
        const headingId = section.getAttribute("aria-labelledby");
        return headingId
          ? document.getElementById(headingId)?.textContent
          : undefined;
      }
    );
    expect(sectionNames).toEqual([
      "Connection",
      "Chat models",
      "Decision models",
    ]);
    const headings = [...container.querySelectorAll("h3")].map(
      (heading) => heading.textContent
    );
    expect(headings).not.toContain("Provider");
  });

  it("shows only the decision heading while decision models are off", () => {
    render();
    const section = [...container.querySelectorAll("section")].find(
      (candidate) => candidate.textContent?.startsWith("Decision models")
    );
    expect(section?.querySelector(".provider-form-section__body")).toBeNull();
  });

  it("checks a TypeSafe provider's System One endpoint in the connection test", async () => {
    const user = userEvent.setup();
    render({
      initialValues: {
        ...(createDefaultFormData("TYPESAFE") as ProviderFormData),
        name: "ollama-system-one",
        typesafe_api_key: "ts-key",
        typesafe_base_url: "https://ollama.example",
      } as ProviderFormData,
    });
    await act(() => user.click(findButton("Test connection")));
    const operation = environment.mock.getMostRecentOperation();
    expect(operation.request.variables.input).toMatchObject({
      typesafe: {
        typesafeClientKwargs: { baseUrl: "https://ollama.example" },
      },
    });
    expect(operation.request.variables.input.typesafe).not.toHaveProperty(
      "decisionModels"
    );
    expect(operation.request.variables.models).toEqual({
      decision: { names: [] },
    });
    await act(async () =>
      environment.mock.resolve(operation, {
        data: {
          testGenerativeModelCustomProviderCredentials: {
            error: null,
            chat: null,
            decision: { error: null },
          },
        },
      })
    );
    expect(container.textContent).toContain("Connection works");
    expect(container.textContent).toContain("Decision models: connected");
  });

  it("names the provider in the connection test only when editing one", async () => {
    const user = userEvent.setup();
    const values = {
      ...(createDefaultFormData("OPENAI") as ProviderFormData),
      name: "proxy",
      openai_api_key: "sk-test",
    } as ProviderFormData;
    for (const providerId of [undefined, "provider-id"]) {
      render({ initialValues: values, providerId });
      await act(() => user.click(findButton("Test connection")));
      const operation = environment.mock.getMostRecentOperation();
      expect(operation.request.variables.providerId).toBe(providerId ?? null);
      await act(async () =>
        environment.mock.resolve(operation, {
          data: {
            testGenerativeModelCustomProviderCredentials: {
              error: null,
              chat: { error: null },
              decision: null,
            },
          },
        })
      );
    }
  });

  it("shows only the server's message when the connection test request fails", async () => {
    const user = userEvent.setup();
    render({
      initialValues: {
        ...(createDefaultFormData("OPENAI") as ProviderFormData),
        name: "proxy",
        openai_api_key: "sk-test",
      } as ProviderFormData,
    });
    await act(() => user.click(findButton("Test connection")));
    await act(async () =>
      environment.mock.rejectMostRecentOperation(
        new Error(
          `Error fetching GraphQL query 'CustomProviderFormTestCredentialsMutation' with variables '{}': ${JSON.stringify(
            [{ message: "Enter the credential again." }]
          )}`
        )
      )
    );
    expect(container.textContent).toContain("Enter the credential again.");
    expect(container.textContent).not.toContain("Error fetching GraphQL query");
  });

  it("shows which model type failed the connection test", async () => {
    const user = userEvent.setup();
    render({
      initialValues: {
        ...(createDefaultFormData("OPENAI") as ProviderFormData),
        name: "proxy",
        openai_api_key: "sk-test",
        decision_enabled: true,
      } as ProviderFormData,
    });
    await act(() => user.click(findButton("Test connection")));
    const operation = environment.mock.getMostRecentOperation();
    expect(operation.request.variables.models).toEqual({
      chat: { names: [] },
      decision: { names: [] },
    });
    await act(async () =>
      environment.mock.resolve(operation, {
        data: {
          testGenerativeModelCustomProviderCredentials: {
            error: "HTTP 401 from the endpoint. Check the API key.",
            chat: { error: null },
            decision: {
              error: "HTTP 401 from the endpoint. Check the API key.",
            },
          },
        },
      })
    );
    expect(container.textContent).toContain("Connection check failed");
    expect(container.textContent).toContain("Chat models: connected");
    expect(container.textContent).toContain(
      "HTTP 401 from the endpoint. Check the API key."
    );
  });

  it("keeps a TypeSafe provider's decision models on", () => {
    render({
      initialValues: {
        ...(createDefaultFormData("TYPESAFE") as ProviderFormData),
        name: "ts",
        typesafe_base_url: "https://system-one.example",
      } as ProviderFormData,
    });
    expect(decisionSwitch().checked).toBe(true);
    expect(decisionSwitch().disabled).toBe(true);
    expect(container.textContent).toContain("Test connection");
  });

  it("names Azure decision models as deployment names at the Azure endpoint", () => {
    render({
      initialValues: {
        ...(createDefaultFormData("AZURE_OPENAI") as ProviderFormData),
        name: "azure",
        azure_endpoint: "https://res.openai.azure.com",
        azure_api_key: "az-key",
        decision_enabled: true,
      } as ProviderFormData,
    });
    expect(decisionSwitch().checked).toBe(true);
    expect(container.textContent).toContain(
      "Azure OpenAI Decisions API at this provider's Azure endpoint, with its credentials"
    );
    expect(container.textContent).toContain("Enter Azure deployment names");
    expect(input("gpt-6-luna")).toBeTruthy();
  });

  it("offers no decision section on SDKs that cannot serve decisions", () => {
    render({
      initialValues: {
        ...(createDefaultFormData("ANTHROPIC") as ProviderFormData),
        name: "anthropic",
      },
    });
    expect(container.querySelector('input[role="switch"]')).toBeNull();
    expect(container.textContent).toContain("Test connection");
  });

  it("offers chat model names on chat SDKs", () => {
    render({
      initialValues: {
        ...(createDefaultFormData("ANTHROPIC") as ProviderFormData),
        name: "anthropic",
        model_names: "claude-gateway-sonnet",
      } as ProviderFormData,
    });
    expect(input("qwen3-coder, llama-5-70b").value).toBe(
      "claude-gateway-sonnet"
    );
    expect(container.textContent).toContain("built-in Anthropic list");
  });

  it("folds optional fields away unless they have a value", () => {
    render();
    const organization = container.querySelector(
      'input[name="openai_organization"]'
    );
    expect(organization?.closest("[hidden]")).not.toBeNull();
    expect(container.textContent).toContain(
      "Organization, project and default headers"
    );
  });

  it("opens the optional fields when one has a value", () => {
    render({
      initialValues: {
        ...(createDefaultFormData("OPENAI") as ProviderFormData),
        name: "proxy",
        openai_api_key: "sk-test",
        openai_organization: "org-123",
      } as ProviderFormData,
    });
    expect(
      container.querySelector<HTMLInputElement>(
        'input[name="openai_organization"]'
      )?.value
    ).toBe("org-123");
    expect(
      container
        .querySelector('input[name="openai_organization"]')
        ?.closest("[hidden]")
    ).toBeNull();
  });

  it("shows one Connection section after switching SDKs", async () => {
    const user = userEvent.setup();
    render();
    const chooseSdk = async (label: string) => {
      const trigger = container.querySelector<HTMLButtonElement>(
        'button[aria-haspopup="listbox"]'
      );
      if (!trigger) throw new Error("no SDK select");
      await act(() => user.click(trigger));
      const option = [
        ...document.querySelectorAll<HTMLElement>('[role="option"]'),
      ].find((candidate) => candidate.textContent === label);
      if (!option) throw new Error(`no SDK option ${label}`);
      await act(() => user.click(option));
    };
    await chooseSdk("TypeSafe");
    await chooseSdk("OpenAI");
    const headings = [...container.querySelectorAll("h1, h2, h3, h4")].map(
      (heading) => heading.textContent
    );
    expect(headings.filter((text) => text === "Connection")).toHaveLength(1);
    expect(headings.filter((text) => text === "Decision models")).toHaveLength(
      1
    );
  });

  it("saves an edit without retyping the stored API key", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render({
      initialValues: {
        ...(createDefaultFormData("OPENAI") as ProviderFormData),
        name: "proxy",
        openai_api_key: "\ue000REDACTED\ue000d6b6\ue000token",
      } as ProviderFormData,
      onSubmit: onSubmit,
    });
    await act(() => user.click(findButton("Update Provider")));
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });

  it("saves an Azure edit that switches from an API key to the Azure AD token provider", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render({
      initialValues: {
        ...(createDefaultFormData("AZURE_OPENAI") as ProviderFormData),
        name: "azure",
        azure_endpoint: "https://example.openai.azure.com/",
        azure_auth_method: "api_key",
        azure_api_key: "\ue000REDACTED\ue000d6b6\ue000token",
      } as ProviderFormData,
      onSubmit,
      providerId: "provider-1",
    });
    await chooseOption({
      selectLabel: "Authentication Method",
      optionLabel: "Azure AD Token Provider",
    });
    await act(() => user.type(inputByName("azure_tenant_id"), "tenant"));
    await act(() => user.type(inputByName("azure_client_id"), "client"));
    await act(() => user.type(inputByName("azure_client_secret"), "secret"));
    await act(() => user.click(findButton("Update Provider")));
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });

  it("saves an AWS edit that switches from access keys to default credentials", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    render({
      initialValues: {
        ...(createDefaultFormData("AWS_BEDROCK") as ProviderFormData),
        name: "bedrock",
        aws_region: "us-east-1",
        aws_auth_method: "access_keys",
        aws_access_key_id: "AKIAIOSFODNN7EXAMPLE",
        aws_secret_access_key: "\ue000REDACTED\ue000d6b6\ue000token",
      } as ProviderFormData,
      onSubmit,
      providerId: "provider-1",
    });
    await chooseOption({
      selectLabel: "Authentication Method",
      optionLabel: "Default Credentials (IAM Role)",
    });
    await act(() => user.click(findButton("Update Provider")));
    expect(onSubmit).toHaveBeenCalledTimes(1);
  });

  it("offers no chat model names on TypeSafe, which serves decisions only", () => {
    render({
      initialValues: {
        ...(createDefaultFormData("TYPESAFE") as ProviderFormData),
        name: "ts",
      },
    });
    expect(
      container.querySelector('input[placeholder="qwen3-coder, llama-5-70b"]')
    ).toBeNull();
  });

  it("marks the form dirty when switching SDKs", async () => {
    const user = userEvent.setup();
    const onDirtyChange = vi.fn();
    render({
      initialValues: {
        ...(createDefaultFormData("OPENAI") as ProviderFormData),
        name: "proxy",
      } as ProviderFormData,
      onSubmit: vi.fn(),
      onDirtyChange: onDirtyChange,
    });
    expect(onDirtyChange).toHaveBeenLastCalledWith(false);
    const trigger = container.querySelector<HTMLButtonElement>(
      'button[aria-haspopup="listbox"]'
    );
    if (!trigger) throw new Error("no SDK select");
    await act(() => user.click(trigger));
    const option = [
      ...document.querySelectorAll<HTMLElement>('[role="option"]'),
    ].find((candidate) => candidate.textContent === "Azure OpenAI");
    if (!option) throw new Error("no Azure OpenAI option");
    await act(() => user.click(option));
    expect(onDirtyChange).toHaveBeenLastCalledWith(true);
  });

  describe("headers", () => {
    const apiKeyToken = "\ue000REDACTED\ue000d6b6\ue000api-key-payload";
    const headerToken = "\ue000REDACTED\ue000ab12\ue000header-payload";
    const teamToken = "\ue000REDACTED\ue000cd34\ue000team-payload";

    function renderStoredProvider(
      onSubmit = vi.fn(),
      headers = [{ name: "X-Gateway-Key", value: headerToken }]
    ) {
      render({
        initialValues: {
          ...(createDefaultFormData("OPENAI") as ProviderFormData),
          name: "gateway",
          openai_api_key: apiKeyToken,
          openai_base_url: "https://gateway.example/v1",
          openai_default_headers: headers,
        } as ProviderFormData,
        onSubmit,
        providerId: "provider-1",
      });
    }

    const byLabel = (label: string) => {
      const element = container.querySelector<HTMLInputElement>(
        `input[aria-label="${label}"]`
      );
      if (!element) throw new Error(`no input labeled ${label}`);
      return element;
    };
    const apiKeyInput = () => {
      const element = container.querySelector<HTMLInputElement>(
        'input[name="openai_api_key"]'
      );
      if (!element) throw new Error("no API key input");
      return element;
    };
    const queryButtonByLabel = (label: string) =>
      container.querySelector<HTMLButtonElement>(
        `button[aria-label="${label}"]`
      );
    const countReentryMessages = () =>
      container.textContent?.split(CREDENTIAL_REENTRY_MESSAGE).length - 1;

    it("masks a stored header value like a credential", () => {
      renderStoredProvider();
      expect(byLabel("Header 1 name").value).toBe("X-Gateway-Key");
      const value = byLabel("Value of X-Gateway-Key");
      expect(value.type).toBe("password");
      expect(value.value).toBe("");
      expect(value.placeholder).toBe("••••ab12");
      expect(container.innerHTML).not.toContain("header-payload");
    });

    it("clears a stored value when its header is renamed", async () => {
      const user = userEvent.setup();
      const onSubmit = vi.fn();
      renderStoredProvider(onSubmit);
      await act(() => user.type(byLabel("Header 1 name"), "-2"));
      expect(byLabel("Value of X-Gateway-Key-2").placeholder).toBe("value");
      await act(() => user.click(findButton("Update Provider")));
      expect(onSubmit).not.toHaveBeenCalled();
      expect(container.textContent).toContain("Enter a header value");
    });

    it("adds and removes headers", async () => {
      const user = userEvent.setup();
      const onSubmit = vi.fn();
      renderStoredProvider(onSubmit);
      await act(() => user.click(findButton("Add header")));
      await act(() => user.type(byLabel("Header 2 name"), "X-Team"));
      await act(() => user.type(byLabel("Value of X-Team"), "decisions"));
      const removeStored = queryButtonByLabel("Remove X-Gateway-Key");
      if (!removeStored) throw new Error("no remove button");
      await act(() => user.click(removeStored));
      expect(queryButtonByLabel("Remove X-Gateway-Key")).toBeNull();
      await act(() => user.type(apiKeyInput(), "sk-new"));
      await act(() => user.click(findButton("Update Provider")));
      expect(onSubmit).toHaveBeenCalledTimes(1);
      expect(onSubmit.mock.calls[0][0].openai_default_headers).toEqual([
        { name: "X-Team", value: "decisions" },
      ]);
    });

    it("asks for every stored credential again when the base URL changes", async () => {
      const user = userEvent.setup();
      const onSubmit = vi.fn();
      renderStoredProvider(onSubmit);
      expect(countReentryMessages()).toBe(0);
      await act(() => user.type(input("https://api.openai.com/v1"), "2"));
      expect(countReentryMessages()).toBe(2);
      await act(() => user.click(findButton("Update Provider")));
      expect(onSubmit).not.toHaveBeenCalled();
    });

    it("ignores an empty header row", async () => {
      const user = userEvent.setup();
      const onSubmit = vi.fn();
      renderStoredProvider(onSubmit);
      await act(() => user.click(findButton("Add header")));
      expect(countReentryMessages()).toBe(0);
      expect(container.textContent).not.toContain("Enter a header name");
      expect(container.textContent).not.toContain("Enter a header value");
      await act(() => user.click(findButton("Update Provider")));
      expect(onSubmit).toHaveBeenCalledTimes(1);
    });

    it("asks for every stored credential again once a new header is named", async () => {
      const user = userEvent.setup();
      renderStoredProvider();
      await act(() => user.click(findButton("Add header")));
      await act(() => user.type(byLabel("Header 2 name"), "X-Team"));
      expect(countReentryMessages()).toBe(2);
    });

    it("asks for the other stored values again when a header gets a new value", async () => {
      const user = userEvent.setup();
      const onSubmit = vi.fn();
      renderStoredProvider(onSubmit, [
        { name: "X-Gateway-Key", value: headerToken },
        { name: "X-Team", value: teamToken },
      ]);
      await act(() => user.type(byLabel("Value of X-Team"), "attackers"));
      expect(countReentryMessages()).toBe(2);
      expect(
        byLabel("Value of X-Gateway-Key").getAttribute("aria-invalid")
      ).toBe("true");
      await act(() => user.click(findButton("Update Provider")));
      expect(onSubmit).not.toHaveBeenCalled();
      await act(() => user.type(apiKeyInput(), "sk-new"));
      await act(() =>
        user.type(byLabel("Value of X-Gateway-Key"), "gateway-key")
      );
      expect(countReentryMessages()).toBe(0);
      await act(() => user.click(findButton("Update Provider")));
      expect(onSubmit).toHaveBeenCalledTimes(1);
    });

    it("marks the right row when an earlier header is cleared", async () => {
      const user = userEvent.setup();
      renderStoredProvider(vi.fn(), [
        { name: "X-Gateway-Key", value: headerToken },
        { name: "X-Team", value: teamToken },
      ]);
      await act(() => user.clear(byLabel("Header 1 name")));
      await act(() => user.click(findButton("Update Provider")));
      expect(byLabel("Value of X-Team").getAttribute("aria-invalid")).toBe(
        "true"
      );
      expect(
        byLabel("Value of header 1").getAttribute("aria-invalid")
      ).not.toBe("true");
    });

    it("stops asking once a changed setting is reverted after a refused save", async () => {
      const user = userEvent.setup();
      const onSubmit = vi.fn();
      renderStoredProvider(onSubmit);
      const baseUrl = input("https://api.openai.com/v1");
      await act(() => user.type(baseUrl, "2"));
      await act(() => user.click(findButton("Update Provider")));
      expect(onSubmit).not.toHaveBeenCalled();
      await act(() => user.type(baseUrl, "{Backspace}"));
      expect(countReentryMessages()).toBe(0);
      expect(apiKeyInput().getAttribute("aria-invalid")).not.toBe("true");
      await act(() => user.click(findButton("Update Provider")));
      expect(onSubmit).toHaveBeenCalledTimes(1);
    });

    it("doesn't test the connection while a header has no value", async () => {
      const user = userEvent.setup();
      renderStoredProvider();
      await act(() => user.click(findButton("Add header")));
      await act(() => user.type(byLabel("Header 2 name"), "X-Team"));
      await act(() => user.click(findButton("Test connection")));
      expect(environment.mock.getAllOperations()).toHaveLength(0);
      expect(container.textContent).toContain("Enter a header value");
    });

    it("asks for the API key and the header value when a header is added", async () => {
      const user = userEvent.setup();
      renderStoredProvider();
      await act(() => user.click(findButton("Add header")));
      await act(() => user.type(byLabel("Header 2 name"), "Host"));
      await act(() => user.type(byLabel("Value of Host"), "internal"));
      expect(countReentryMessages()).toBe(2);
      await act(() => user.type(apiKeyInput(), "sk-new"));
      expect(countReentryMessages()).toBe(1);
      expect(
        byLabel("Value of X-Gateway-Key").getAttribute("aria-invalid")
      ).toBe("true");
    });
  });
});
