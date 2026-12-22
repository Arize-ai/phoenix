import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { RelayEnvironmentProvider } from "react-relay";
import { createMemoryRouter, RouterProvider } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { PreferencesProvider } from "@phoenix/contexts";
import { ThemeProvider } from "@phoenix/contexts/ThemeContext";

import { SettingsDataPage } from "../SettingsDataPage";
import { settingsDataPageLoader } from "../settingsDataPageLoader";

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

async function renderDataPageAs({ roleName }: { roleName: string }) {
  const environment = createMockEnvironment();
  relayEnvironmentRef.current = environment;
  const router = createMemoryRouter(
    [
      {
        path: "/settings/data",
        element: <SettingsDataPage />,
        loader: settingsDataPageLoader,
      },
    ],
    { initialEntries: ["/settings/data"] }
  );
  await act(async () => {
    root.render(
      <RelayEnvironmentProvider environment={environment}>
        <ThemeProvider themeMode="light" disableBodyTheme>
          <PreferencesProvider>
            <RouterProvider router={router} />
          </PreferencesProvider>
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
  const pageOperation = environment.mock.getMostRecentOperation();
  await act(async () => {
    environment.mock.resolve(
      pageOperation,
      MockPayloadGenerator.generate(pageOperation, {
        Query: () => ({
          dbTableStats: [],
          dbStorageCapacityBytes: null,
          spanCountTimeSeries: { data: [] },
          projects: { edges: [] },
          defaultProjectTraceRetentionPolicy: {
            id: "policy-default",
            rule: { __typename: "TraceRetentionRuleMaxDays", maxDays: 0 },
            projects: { pageInfo: { hasNextPage: false }, edges: [] },
          },
          projectTraceRetentionPolicies: { edges: [] },
        }),
      })
    );
  });
  return pageOperation;
}

describe("SettingsDataPage", () => {
  it("shows an admin the usage cards and the retention policies", async () => {
    const pageOperation = await renderDataPageAs({ roleName: "ADMIN" });

    expect(pageOperation.request.variables.canViewUsage).toBe(true);
    expect(container.textContent).toContain("Span volume");
    expect(container.textContent).toContain("Spans ingested");
    expect(container.textContent).toContain("Default retention");
    expect(container.textContent).toContain("Spans in the last 30 days");
    expect(container.textContent).toContain("Retention Policies");
  });

  it("shows a member the retention policies without requesting usage", async () => {
    const pageOperation = await renderDataPageAs({ roleName: "MEMBER" });

    expect(pageOperation.request.node.params.name).toBe(
      "settingsDataPageLoaderQuery"
    );
    expect(pageOperation.request.variables.canViewUsage).toBe(false);
    expect(container.textContent).toContain("Retention Policies");
    expect(container.textContent).not.toContain("Span volume");
    expect(container.textContent).not.toContain("Default retention");
  });
});
