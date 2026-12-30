import { expect, test } from "@playwright/test";

import { expectOverviewCards, getOverviewCard } from "./utils/overviewCards";

const ROLES = [
  { role: "admin", chatsLinkName: "Manage: Chats & data" },
  { role: "member", chatsLinkName: "Manage: Chats & data" },
  { role: "viewer", chatsLinkName: "View: Chats & data" },
] as const;

for (const { role, chatsLinkName } of ROLES) {
  test.describe(`assistant overview as ${role}`, () => {
    test.use({ storageState: `playwright/.auth/app-frame/${role}.json` });

    test("reaches the assistant settings from the General tab", async ({
      page,
    }) => {
      await page.goto("/settings/general");
      const link = page.getByRole("link", { name: "Manage: Assistant" });
      await link.press("Enter");
      await expect(page).toHaveURL("/settings/agents");
      await expectOverviewCards({
        page,
        section: "Overview",
        linkNames: [
          "Manage: Tools",
          "Manage: Permissions",
          "Manage: Tracing & privacy",
          chatsLinkName,
        ],
      });
    });

    test("opens each assistant tab from its card with the keyboard", async ({
      page,
    }) => {
      for (const { linkName, path } of [
        { linkName: "Manage: Tools", path: "/settings/agents/tools" },
        {
          linkName: "Manage: Permissions",
          path: "/settings/agents/permissions",
        },
        {
          linkName: "Manage: Tracing & privacy",
          path: "/settings/agents/tracing",
        },
        { linkName: chatsLinkName, path: "/settings/agents/chats" },
      ]) {
        await page.goto("/settings/agents");
        await page.getByRole("link", { name: linkName }).press("Enter");
        await expect(page).toHaveURL(path);
      }
    });
  });
}

test("shows a tool that the viewer turns on", async ({ page }) => {
  await page.goto("/settings/agents");
  const card = getOverviewCard({ page, linkName: "Manage: Tools" });
  await expect(card).toContainText("None");
  await card.getByRole("link").press("Enter");
  await page.getByRole("switch", { name: /subagents/i }).press("Space");
  await page.getByRole("tab", { name: "General" }).last().click();
  await expect(card.getByRole("img", { name: "Subagents" })).toBeVisible();
});
