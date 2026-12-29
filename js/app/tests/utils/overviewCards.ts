import { expect, type Locator, type Page } from "@playwright/test";

/**
 * Waits until the overview cards in a section are exactly those whose links
 * have the given accessible names, in order.
 */
export async function expectOverviewCards({
  page,
  section,
  linkNames,
}: {
  page: Page;
  section: string;
  linkNames: readonly (string | RegExp)[];
}): Promise<void> {
  const links = getOverviewCardLinks({ page, section });
  await expect(links).toHaveCount(linkNames.length);
  for (const [index, linkName] of linkNames.entries()) {
    await expect(links.nth(index)).toHaveAccessibleName(linkName);
  }
}

export function getOverviewCardLinks({
  page,
  section,
}: {
  page: Page;
  section: string;
}): Locator {
  return page.getByRole("region", { name: section }).getByRole("link");
}

/**
 * The card whose link has the given accessible name.
 */
export function getOverviewCard({
  page,
  linkName,
}: {
  page: Page;
  linkName: string | RegExp;
}): Locator {
  return page
    .getByRole("listitem")
    .filter({ has: page.getByRole("link", { name: linkName }) });
}
