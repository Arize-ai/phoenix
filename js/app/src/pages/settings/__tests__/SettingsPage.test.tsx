import { act } from "react";
import { createRoot, type Root } from "react-dom/client";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { vi } from "vitest";

import { installTestMatchMedia } from "@phoenix/__tests__/installTestMatchMedia";
import {
  ViewerContext,
  type ViewerContextType,
} from "@phoenix/contexts/ViewerContext";

import { SettingsPage } from "../SettingsPage";

installTestMatchMedia();

let container: HTMLDivElement;
let root: Root;
let originalAuthenticationEnabled: boolean;

beforeEach(() => {
  originalAuthenticationEnabled = window.Config.authenticationEnabled;
  window.Config.authenticationEnabled = false;
  container = document.createElement("div");
  document.body.appendChild(container);
  root = createRoot(container);
});

afterEach(() => {
  act(() => {
    root.unmount();
  });
  container.remove();
  window.Config.authenticationEnabled = originalAuthenticationEnabled;
  vi.restoreAllMocks();
});

function CurrentSettingsRoute() {
  const { pathname } = useLocation();
  return <output>{pathname}</output>;
}

const ADMIN_VIEWER_CONTEXT = {
  viewer: { role: { name: "ADMIN" } } as ViewerContextType["viewer"],
  refetchViewer: () => {},
};

async function renderSettingsPage(
  initialEntry: string,
  viewerContext: ViewerContextType = { viewer: null, refetchViewer: () => {} }
) {
  await act(async () => {
    root.render(
      <ViewerContext.Provider value={viewerContext}>
        <MemoryRouter initialEntries={[initialEntry]}>
          <Routes>
            <Route path="/settings" element={<SettingsPage />}>
              <Route path="general" element={<CurrentSettingsRoute />} />
              <Route
                path="access/*"
                element={
                  <>
                    <div>Access control page</div>
                    <CurrentSettingsRoute />
                  </>
                }
              />
              <Route path="users/*" element={null} />
              <Route path="api-keys" element={<div>API Keys page</div>} />
            </Route>
          </Routes>
        </MemoryRouter>
      </ViewerContext.Provider>
    );
  });
}

describe("SettingsPage access control without authentication", () => {
  it.each(["/settings/access/members", "/settings/api-keys"])(
    "redirects %s to general settings",
    async (initialEntry) => {
      await renderSettingsPage(initialEntry);

      expect(container.querySelector("output")?.textContent).toBe(
        "/settings/general"
      );
      expect(container.textContent).not.toContain("Access control page");
      expect(container.textContent).not.toContain("API Keys page");
    }
  );
});

describe("SettingsPage legacy users links", () => {
  it.each([
    ["/settings/users", "/settings/access/members"],
    ["/settings/users/user-1", "/settings/access/members/user-1"],
  ])("sends an admin from %s to %s", async (initialEntry, expectedPath) => {
    window.Config.authenticationEnabled = true;
    await renderSettingsPage(initialEntry, ADMIN_VIEWER_CONTEXT);

    expect(container.querySelector("output")?.textContent).toBe(expectedPath);
  });
});
