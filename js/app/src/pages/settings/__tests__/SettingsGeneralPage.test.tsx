import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { loadQuery, RelayEnvironmentProvider } from "react-relay";
import { createMemoryRouter, RouterProvider } from "react-router";
import { createMockEnvironment, MockPayloadGenerator } from "relay-test-utils";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import { ThemeProvider } from "@phoenix/contexts/ThemeContext";

import type { settingsGeneralPageLoaderQuery } from "../__generated__/settingsGeneralPageLoaderQuery.graphql";
import { SettingsGeneralPage } from "../SettingsGeneralPage";
import {
  GENERAL_USAGE_NUM_DAYS,
  settingsGeneralPageLoaderGQL,
} from "../settingsGeneralPageLoader";
import {
  getUsageQueryVariables,
  getUsageTimeRanges,
} from "../usage/usageTimeRange";

installTestMatchMedia();

let container: HTMLDivElement;
let root: Root;
let originalConfig: typeof window.Config;

beforeEach(() => {
  originalConfig = { ...window.Config };
  // With authentication on and no viewer, the default retention policy card,
  // which has its own query, is hidden.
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
});

async function renderGeneralPage(
  environment: ReturnType<typeof createMockEnvironment>
) {
  const timeRanges = getUsageTimeRanges({ numDays: GENERAL_USAGE_NUM_DAYS });
  const { spanCountTimeRange, timeBinConfig } = getUsageQueryVariables({
    timeRanges,
  });
  const router = createMemoryRouter(
    [
      {
        path: "/settings/general",
        element: <SettingsGeneralPage />,
        loader: () => ({
          queryRef: loadQuery<settingsGeneralPageLoaderQuery>(
            environment,
            settingsGeneralPageLoaderGQL,
            { spanCountTimeRange, timeBinConfig }
          ),
          timeRanges,
        }),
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
}

describe("SettingsGeneralPage", () => {
  it("shows the platform details while the usage summary loads", async () => {
    const environment = createMockEnvironment();
    await renderGeneralPage(environment);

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
          }),
        })
      );
    });

    expect(container.querySelector('[aria-label="Loading usage"]')).toBeNull();
    expect(container.textContent).toContain("2.0 GiB");
    expect(container.textContent).toContain("Hostname");
  });
});
