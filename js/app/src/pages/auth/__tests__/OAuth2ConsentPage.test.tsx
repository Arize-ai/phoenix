import { act, Suspense } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { MemoryRouter } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";
import { afterEach, beforeEach, describe, expect, it } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { installTestStorage } from "@phoenix/__tests__/installTestStorage";
import { ThemeProvider } from "@phoenix/contexts";
import { FunctionalityContext } from "@phoenix/contexts/FunctionalityContext";

import { OAuth2ConsentPage } from "../OAuth2ConsentPage";

installTestMatchMedia();
installTestStorage();

const REGISTERED_CLIENT_ID = "px_dcr_abc1234567890";

const FORGED_CONSENT_PATH = `/oauth2/consent?${new URLSearchParams({
  response_type: "code",
  client_id: REGISTERED_CLIENT_ID,
  client_name: "Phoenix CLI",
  is_first_party: "true",
  redirect_uri: "http://127.0.0.1:53211/callback",
  state: "test-state-1234567890",
  code_challenge: "test-code-challenge",
  code_challenge_method: "S256",
}).toString()}`;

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

async function renderConsentPage({
  storedClientName,
}: {
  storedClientName: string | null;
}) {
  const environment = createMockEnvironment();
  environment.mock.queueOperationResolver((operation) =>
    MockPayloadGenerator.generate(operation, {
      Query: () => ({ oauth2ClientName: storedClientName }),
      User: () => ({ email: "member@example.com" }),
    })
  );
  await act(async () => {
    root.render(
      <RelayEnvironmentProvider environment={environment}>
        <FunctionalityContext.Provider value={{ authenticationEnabled: true }}>
          <ThemeProvider themeMode="dark">
            <MemoryRouter initialEntries={[FORGED_CONSENT_PATH]}>
              <Suspense fallback={<div>loading</div>}>
                <OAuth2ConsentPage />
              </Suspense>
            </MemoryRouter>
          </ThemeProvider>
        </FunctionalityContext.Provider>
      </RelayEnvironmentProvider>
    );
  });
}

function getButton(name: string) {
  return Array.from(container.querySelectorAll("button")).find(
    (button) => button.textContent === name
  );
}

describe("OAuth2ConsentPage", () => {
  it("renders the client name stored on the server, not the one in the URL", async () => {
    await renderConsentPage({ storedClientName: "Acme Dashboards" });

    expect(container.querySelector("h1")?.textContent).toBe(
      "Connect Acme Dashboards"
    );
    expect(container.textContent).not.toContain("Phoenix CLI");
    expect(container.textContent).toContain(
      `Client ID: ${REGISTERED_CLIENT_ID}`
    );
    expect(container.textContent).toContain("Redirects to 127.0.0.1:53211");
    expect(getButton("Approve access")?.disabled).toBe(false);
  });

  it("refuses to authorize a client ID the server does not know", async () => {
    await renderConsentPage({ storedClientName: null });

    expect(container.querySelector("h1")?.textContent).toBe(
      "Unknown application"
    );
    expect(container.textContent).not.toContain("Phoenix CLI");
    expect(container.textContent).toContain(
      "This application is not registered with this Phoenix server"
    );
    expect(getButton("Approve access")?.disabled).toBe(true);
  });
});
