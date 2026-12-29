import type { ViewerAccess } from "@phoenix/utils/viewerPermissionUtils";

import { getSettingsTabVisibility } from "../settingsTabs";

function listHiddenTabs({
  viewerAccess,
  isAssistantDisabled = false,
}: {
  viewerAccess: ViewerAccess;
  isAssistantDisabled?: boolean;
}): string[] {
  return Object.entries(
    getSettingsTabVisibility({ viewerAccess, isAssistantDisabled })
  )
    .filter(([, isVisible]) => !isVisible)
    .map(([tabId]) => tabId);
}

describe("getSettingsTabVisibility", () => {
  it.each([
    { roleName: "ADMIN", isAuthenticationEnabled: true, hiddenTabs: [] },
    {
      roleName: "MEMBER",
      isAuthenticationEnabled: true,
      hiddenTabs: ["users", "api-keys", "secrets"],
    },
    {
      roleName: "VIEWER",
      isAuthenticationEnabled: true,
      hiddenTabs: ["users", "api-keys", "sandboxes", "secrets"],
    },
    {
      roleName: null,
      isAuthenticationEnabled: false,
      hiddenTabs: ["users", "api-keys"],
    },
  ])(
    "hides $hiddenTabs from $roleName with authentication $isAuthenticationEnabled",
    ({ hiddenTabs, ...viewerAccess }) => {
      expect(listHiddenTabs({ viewerAccess })).toEqual(hiddenTabs);
    }
  );

  it("hides the assistant when the deployment disables it", () => {
    expect(
      listHiddenTabs({
        viewerAccess: { roleName: "ADMIN", isAuthenticationEnabled: true },
        isAssistantDisabled: true,
      })
    ).toEqual(["agents"]);
  });
});
