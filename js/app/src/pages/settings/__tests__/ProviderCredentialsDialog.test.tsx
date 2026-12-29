import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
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

describe("ProviderCredentialsDialog", () => {
  let container: HTMLDivElement;
  let root: Root;

  beforeEach(() => {
    localStorage.clear();
    container = document.createElement("div");
    document.body.appendChild(container);
    root = createRoot(container);
  });

  afterEach(() => {
    act(() => root.unmount());
    container.remove();
  });

  async function renderDialog({
    provider,
    viewer = null,
  }: {
    provider: ProviderServerCredentialsPanelProvider;
    viewer?: ViewerContextType["viewer"];
  }) {
    await act(async () => {
      root.render(
        <ThemeProvider themeMode="light" disableBodyTheme>
          <ViewerContext.Provider value={{ viewer, refetchViewer: () => {} }}>
            <CredentialsProvider>
              <ProviderCredentialsDialog provider={provider} />
            </CredentialsProvider>
          </ViewerContext.Provider>
        </ThemeProvider>
      );
    });
  }

  it.each([
    {
      label: "AWS Bedrock",
      provider: makeProvider({
        name: "AWS Bedrock",
        key: "AWS",
        credentialRequirements: [
          { envVarName: "AWS_ACCESS_KEY_ID", isRequired: true },
          { envVarName: "AWS_SECRET_ACCESS_KEY", isRequired: true },
        ],
      }),
      expectedMatch: /the AWS credential chain, such as an IAM role/i,
      forbiddenMatch: /managed identity/i,
    },
    {
      label: "Azure OpenAI",
      provider: makeProvider({
        name: "Azure OpenAI",
        key: "AZURE_OPENAI",
        credentialRequirements: [
          { envVarName: "AZURE_OPENAI_API_KEY", isRequired: true },
        ],
      }),
      expectedMatch: /an Azure managed identity/i,
      forbiddenMatch: /IAM role/i,
    },
    {
      label: "OpenAI",
      provider: makeProvider(),
      expectedMatch: /need server credentials\./i,
      forbiddenMatch: /IAM role|managed identity/i,
    },
  ])(
    "mentions a default credential chain fallback only for providers that support it: $label",
    async ({ provider, expectedMatch, forbiddenMatch }) => {
      await renderDialog({ provider });

      expect(container.textContent).toMatch(expectedMatch);
      expect(container.textContent).not.toMatch(forbiddenMatch);
    }
  );

  it("shows the Server tab to admins only", async () => {
    await renderDialog({ provider: makeProvider() });
    expect(
      container.querySelector('[role="tab"][data-key="server"]')
    ).not.toBeNull();

    await renderDialog({
      provider: makeProvider(),
      viewer: {
        authMethod: "LOCAL",
        email: "member@localhost",
        id: "member",
        isManagementUser: false,
        profilePictureUrl: null,
        role: { name: "MEMBER" },
        username: "member",
      } as NonNullable<ViewerContextType["viewer"]>,
    });

    expect(container.querySelector('[role="tab"]')).toBeNull();
    expect(container.textContent).toMatch(/contact an administrator/i);
  });
});
