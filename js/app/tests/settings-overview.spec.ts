import { expect, test } from "@playwright/test";

import {
  expectOverviewCards,
  getOverviewCard,
  getOverviewCardLinks,
} from "./utils/overviewCards";

const USAGE_LINK_NAMES = [
  "View: Database",
  "View: Spans",
  "Manage: Default retention",
];

// This server turns the assistant off, so nobody has an Assistant card here.
// See settings-assistant-overview.spec.ts. Where a pattern allows two labels,
// other specs decide whether the section has anything in it yet.
const ROLES = [
  {
    role: "admin",
    canViewUsage: true,
    configuration: [
      { linkName: "Manage: Users", path: "/settings/users" },
      { linkName: /^(Create|Manage): API Keys$/, path: "/settings/api-keys" },
      { linkName: /^(Add|Manage): AI Providers$/, path: "/settings/providers" },
      { linkName: "Manage: Sandboxes", path: "/settings/sandboxes" },
      { linkName: "Connect: MCP", path: "/settings/mcp" },
    ],
    hiddenTabs: ["agents"],
  },
  {
    role: "member",
    canViewUsage: false,
    configuration: [
      { linkName: "View: AI Providers", path: "/settings/providers" },
      { linkName: "View: Sandboxes", path: "/settings/sandboxes" },
      { linkName: "Connect: MCP", path: "/settings/mcp" },
    ],
    hiddenTabs: ["users", "api-keys", "secrets", "agents"],
  },
  {
    role: "viewer",
    canViewUsage: false,
    configuration: [
      { linkName: "View: AI Providers", path: "/settings/providers" },
      { linkName: "Connect: MCP", path: "/settings/mcp" },
    ],
    hiddenTabs: ["users", "api-keys", "sandboxes", "secrets", "agents"],
  },
] as const;

for (const { role, canViewUsage, configuration, hiddenTabs } of ROLES) {
  test.describe(`settings overview as ${role}`, () => {
    test.use({ storageState: `playwright/.auth/${role}.json` });

    test("shows only the cards of the sections the role can open", async ({
      page,
    }) => {
      await page.goto("/settings/general");
      await expectOverviewCards({
        page,
        section: "Configuration",
        linkNames: configuration.map(({ linkName }) => linkName),
      });
      if (canViewUsage) {
        await expectOverviewCards({
          page,
          section: "Usage",
          linkNames: USAGE_LINK_NAMES,
        });
      } else {
        await expect(page.getByRole("region", { name: "Usage" })).toHaveCount(
          0
        );
      }
      await expect(page.getByText("couldn’t load")).toHaveCount(0);
    });

    test("opens each section from its card with the keyboard", async ({
      page,
    }) => {
      for (const { linkName, path } of configuration) {
        await page.goto("/settings/general");
        await page.getByRole("link", { name: linkName }).press("Enter");
        await expect(page).toHaveURL(path);
      }
    });

    test("redirects from the sections it hides", async ({ page }) => {
      for (const tab of hiddenTabs) {
        await page.goto(`/settings/${tab}`);
        await expect(page).toHaveURL("/settings/general");
      }
    });

    test(`${canViewUsage ? "can" : "cannot"} read admin data from the API`, async ({
      request,
    }) => {
      for (const field of [
        "userCount",
        "systemApiKeys { id }",
        "userApiKeys { id }",
        "dbTableStats { numBytes }",
      ]) {
        const response = await request.post("/graphql", {
          data: { query: `{ ${field} }` },
        });
        const { errors } = (await response.json()) as {
          errors?: { message: string }[];
        };
        if (canViewUsage) {
          expect(errors, field).toBeUndefined();
        } else {
          expect(errors?.[0]?.message, field).toMatch(/only admin/i);
        }
      }
    });
  });
}

test("counts the system keys and the keys of users for an admin", async ({
  page,
}) => {
  await page.goto("/settings/general");
  const card = getOverviewCard({ page, linkName: /: API Keys$/ });
  await expect(card).toContainText(/(\d+|No) system keys?/);
  await expect(card).toContainText(/\d+ user keys?/);
});

test("opens a section by clicking anywhere on its card", async ({ page }) => {
  await page.goto("/settings/general");
  const card = getOverviewCard({ page, linkName: "Manage: Users" });
  await expect(card.getByRole("img", { name: /admin/ })).toBeVisible();
  const box = await card.boundingBox();
  if (!box) {
    throw new Error("The Users card has no box");
  }
  await page.mouse.click(box.x + box.width / 2, box.y + box.height - 8);
  await expect(page).toHaveURL("/settings/users");
});

test("reveals a card's link on hover and on keyboard focus", async ({
  page,
}) => {
  await page.goto("/settings/general");
  const link = page.getByRole("link", { name: "Connect: MCP" });
  await expect(link).toHaveCSS("opacity", "0");
  await getOverviewCard({ page, linkName: "Connect: MCP" }).hover();
  await expect(link).toHaveCSS("opacity", "1");
  await page.mouse.move(0, 0);
  await expect(link).toHaveCSS("opacity", "0");
  // A key press makes the browser show focus the way it does for the keyboard.
  await page.keyboard.press("Shift");
  await link.focus();
  await expect(link).toHaveCSS("opacity", "1");
});

test("gives each card one tab stop, in reading order", async ({
  page,
  browserName,
}) => {
  test.skip(
    browserName === "webkit",
    "Safari leaves links out of the tab order by default"
  );
  await page.goto("/settings/general");
  const usageLinks = getOverviewCardLinks({ page, section: "Usage" });
  const configurationLinks = getOverviewCardLinks({
    page,
    section: "Configuration",
  });
  await expect(usageLinks).toHaveCount(3);
  await expect(configurationLinks).toHaveCount(5);
  const links = [
    ...(await usageLinks.all()),
    ...(await configurationLinks.all()),
  ];
  await links[0].focus();
  for (const link of links.slice(1)) {
    await page.keyboard.press("Tab");
    await expect(link).toBeFocused();
  }
});
