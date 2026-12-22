import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMemoryRouter, RouterProvider } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { DEFAULT_RETENTION_POLICY_NAME } from "@phoenix/constants";
import { ThemeProvider } from "@phoenix/contexts/ThemeContext";

import { SettingsGeneralPage } from "../SettingsGeneralPage";
import { settingsGeneralPageLoader } from "../settingsGeneralPageLoader";

type MockEnvironment = ReturnType<typeof createMockEnvironment>;

const relayEnvironmentRef = vi.hoisted(() => ({
  current: null as MockEnvironment | null,
}));

vi.mock("@phoenix/RelayEnvironment", () => ({
  get default() {
    return relayEnvironmentRef.current;
  },
}));

installTestMatchMedia();

let container: HTMLDivElement;
let root: Root;
let originalConfig: typeof window.Config;

beforeEach(() => {
  originalConfig = { ...window.Config };
  // With authentication on, the loader reads the viewer's role to decide
  // whether to request usage.
  window.Config.authenticationEnabled = true;
  window.Config.allowExternalResources = false;
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  window.Config = originalConfig;
  relayEnvironmentRef.current = null;
});

function listOperationNames(environment: MockEnvironment) {
  return environment.mock
    .getAllOperations()
    .map((operation) => operation.request.node.params.name);
}

async function renderGeneralPageAs({ roleName }: { roleName: string }) {
  const environment = createMockEnvironment();
  relayEnvironmentRef.current = environment;
  const router = createMemoryRouter(
    [
      {
        path: "/settings/general",
        element: <SettingsGeneralPage />,
        loader: settingsGeneralPageLoader,
      },
    ],
    { initialEntries: ["/settings/general"] }
  );
  await act(async () => {
    root.render(
      <RelayEnvironmentProvider environment={environment}>
        <ThemeProvider themeMode="light" disableBodyTheme>
          <RouterProvider router={router} />
        </ThemeProvider>
      </RelayEnvironmentProvider>
    );
  });
  await act(async () => {
    environment.mock.resolveMostRecentOperation((operation) =>
      MockPayloadGenerator.generate(operation, {
        UserRole: () => ({ name: roleName }),
      })
    );
  });
  return environment;
}

describe("SettingsGeneralPage", () => {
  it("shows an admin the platform details while the usage summary loads", async () => {
    const environment = await renderGeneralPageAs({ roleName: "ADMIN" });

    expect(container.textContent).toContain("Hostname");
    expect(
      container.querySelector('[aria-label="Loading usage"]')
    ).not.toBeNull();

    await act(async () => {
      environment.mock.resolveMostRecentOperation((operation) =>
        MockPayloadGenerator.generate(operation, {
          Query: () => ({
            dbTableStats: [{ numBytes: 2 * 1024 ** 3 }],
            dbStorageCapacityBytes: null,
            spanCountTimeSeries: { data: [] },
            projects: {
              pageInfo: { hasNextPage: false },
              edges: [
                {
                  node: {
                    id: "alpha",
                    traceRetentionPolicy: {
                      id: "policy-default",
                      name: DEFAULT_RETENTION_POLICY_NAME,
                      rule: {
                        __typename: "TraceRetentionRuleMaxDays",
                        maxDays: 0,
                      },
                    },
                  },
                },
                {
                  node: {
                    id: "beta",
                    traceRetentionPolicy: {
                      id: "policy-weekly",
                      name: "Weekly",
                      rule: {
                        __typename: "TraceRetentionRuleMaxDays",
                        maxDays: 7,
                      },
                    },
                  },
                },
              ],
            },
          }),
        })
      );
    });

    expect(container.querySelector('[aria-label="Loading usage"]')).toBeNull();
    expect(container.textContent).toContain("2.0 GiB");
    expect(container.textContent).toContain("No capacity limit set");
    expect(container.textContent).toContain("Kept forever1of 2 projects");
    expect(
      container.querySelector('a[href="/settings/data"]')?.textContent
    ).toBeTruthy();
    expect(container.textContent).not.toContain("Retention Policy");
    expect(container.textContent).toContain("Hostname");
  });

  it("does not request or show usage for a member", async () => {
    const environment = await renderGeneralPageAs({ roleName: "MEMBER" });

    expect(container.textContent).toContain("Hostname");
    expect(container.textContent).not.toContain("Usage");
    expect(container.querySelector('[aria-label="Loading usage"]')).toBeNull();
    expect(listOperationNames(environment)).not.toContain(
      "settingsGeneralPageLoaderQuery"
    );
  });
});
