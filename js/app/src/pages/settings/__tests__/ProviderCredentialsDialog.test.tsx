import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { userEvent } from "storybook/test";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import type { ProviderServerCredentialsPanelProvider } from "@phoenix/components/generative/ProviderServerCredentialsPanel";
import { CredentialsProvider } from "@phoenix/contexts/CredentialsContext";
import { ThemeProvider } from "@phoenix/contexts/ThemeContext";
import {
  ViewerContext,
  type ViewerContextType,
} from "@phoenix/contexts/ViewerContext";
import type { CredentialsProps } from "@phoenix/store/credentialsStore";

import { ProviderCredentialsDialog } from "../ProviderCredentialsDialog";

installTestMatchMedia();
installTestStorage();

function makeProvider(
  overrides: Partial<ProviderServerCredentialsPanelProvider> = {}
): ProviderServerCredentialsPanelProvider {
  return {
    name: "OpenAI",
    key: "OPENAI",
    credentialRequirements: [
      { envVarName: "OPENAI_API_KEY", isRequired: true },
    ],
    credentialsSet: false,
    ...overrides,
  };
}

function makeViewer(
  roleName: "ADMIN" | "MEMBER" | "VIEWER"
): ViewerContextType["viewer"] {
  return {
    id: `user-${roleName.toLowerCase()}`,
    username: roleName.toLowerCase(),
    email: `${roleName.toLowerCase()}@example.com`,
    profilePictureUrl: null,
    isManagementUser: false,
    role: { name: roleName },
    authMethod: "LOCAL",
  } as ViewerContextType["viewer"];
}

describe("ProviderCredentialsDialog", () => {
  let container: HTMLDivElement;
  let root: Root;
  let environment: ReturnType<typeof createMockEnvironment>;

  beforeEach(() => {
    localStorage.clear();
    environment = createMockEnvironment();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  async function renderDialog({
    provider = makeProvider(),
    viewer = null,
    browserCredentials,
  }: {
    provider?: ProviderServerCredentialsPanelProvider;
    viewer?: ViewerContextType["viewer"];
    browserCredentials?: Partial<CredentialsProps>;
  } = {}) {
    await act(async () => {
      root.render(
        <RelayEnvironmentProvider environment={environment}>
          <ThemeProvider themeMode="light" disableBodyTheme>
            <ViewerContext.Provider value={{ viewer, refetchViewer: () => {} }}>
              <CredentialsProvider {...browserCredentials}>
                <ProviderCredentialsDialog provider={provider} />
              </CredentialsProvider>
            </ViewerContext.Provider>
          </ThemeProvider>
        </RelayEnvironmentProvider>
      );
    });
  }

  it.each([
    ["when authentication is disabled", null],
    ["for an admin user", makeViewer("ADMIN")],
  ])(
    "explains browser vs. server credential scope %s and allows switching tabs",
    async (_label, viewer) => {
      await renderDialog({ viewer });

      expect(container.textContent).toContain("Configure OpenAI Credentials");
      expect(container.textContent).not.toContain("for your personal use");
      expect(container.textContent).toMatch(/Playground/i);
      expect(container.textContent).toMatch(/evaluator previews/i);
      expect(container.textContent).toMatch(/saved project evaluators/i);
      expect(container.textContent).toMatch(/shared with all users/i);
      expect(container.textContent).toMatch(/environment credentials/i);
      expect(container.textContent).toMatch(/approved role/i);

      const tabs = [...container.querySelectorAll<HTMLElement>('[role="tab"]')];
      const browserTab = tabs.find((tab) =>
        tab.textContent?.includes("Browser")
      );
      const serverTab = tabs.find((tab) => tab.textContent?.includes("Server"));
      expect(browserTab?.getAttribute("aria-selected")).toBe("true");
      expect(serverTab?.getAttribute("aria-selected")).toBe("false");

      const user = userEvent.setup();
      await act(async () => {
        await user.click(serverTab!);
      });
      await act(async () => {
        environment.mock.resolveMostRecentOperation((operation) =>
          MockPayloadGenerator.generate(operation, {
            Query: () => ({
              secrets: { edges: [] },
            }),
          })
        );
      });

      expect(serverTab?.getAttribute("aria-selected")).toBe("true");
      expect(container.textContent).toContain(
        "Stored encrypted and overrides server environment variables."
      );
    }
  );

  it.each(["MEMBER", "VIEWER"] as const)(
    "explains browser vs. server credential scope for a %s user without showing the Server tab",
    async (role) => {
      await renderDialog({ viewer: makeViewer(role) });

      expect(container.querySelector('[role="tab"]')).toBeNull();
      expect(container.textContent).not.toContain("for your personal use");
      expect(container.textContent).toMatch(/Playground/i);
      expect(container.textContent).toMatch(/evaluator previews/i);
      expect(container.textContent).toMatch(/saved project evaluators/i);
      expect(container.textContent).toMatch(/environment credentials/i);
      expect(container.textContent).toMatch(/approved role/i);
      expect(container.textContent).toMatch(/contact an administrator/i);
    }
  );

  it.each([
    {
      label: "neither browser nor server credentials are set",
      credentialsSet: false,
      browserCredentials: undefined,
      expectBrowser: false,
      expectServer: false,
    },
    {
      label: "only browser credentials are set",
      credentialsSet: false,
      browserCredentials: { OPENAI: { OPENAI_API_KEY: "sk-browser-key" } },
      expectBrowser: true,
      expectServer: false,
    },
    {
      label: "only server credentials are set",
      credentialsSet: true,
      browserCredentials: undefined,
      expectBrowser: false,
      expectServer: true,
    },
    {
      label: "both browser and server credentials are set",
      credentialsSet: true,
      browserCredentials: { OPENAI: { OPENAI_API_KEY: "sk-browser-key" } },
      expectBrowser: true,
      expectServer: true,
    },
  ])(
    "shows credential-set indicators accurately when $label",
    async ({
      credentialsSet,
      browserCredentials,
      expectBrowser,
      expectServer,
    }) => {
      await renderDialog({
        provider: makeProvider({ credentialsSet }),
        browserCredentials,
      });

      const getTab = (label: string) =>
        [...container.querySelectorAll<HTMLElement>('[role="tab"]')].find(
          (tab) => tab.textContent?.includes(label)
        );

      expect(
        Boolean(
          getTab("Browser")?.querySelector('[aria-label="credentials set"]')
        )
      ).toBe(expectBrowser);
      expect(
        Boolean(
          getTab("Server")?.querySelector('[aria-label="credentials set"]')
        )
      ).toBe(expectServer);
    }
  );
});
