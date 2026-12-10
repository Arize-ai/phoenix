import { expect, test, type Page } from "@playwright/test";

async function hideColumnAndReload({
  page,
  columnName,
}: {
  page: Page;
  columnName: string;
}) {
  const header = page.getByRole("columnheader", { name: columnName });
  await expect(header).toBeVisible();

  await page.getByRole("button", { name: "Columns" }).click();
  await page
    .getByLabel("Columns", { exact: true })
    .getByText(columnName, { exact: true })
    .click();
  await expect(header).not.toBeVisible();

  await page.reload();
  // without this, the hidden header would pass before the table renders
  await expect(page.getByRole("columnheader", { name: "kind" })).toBeVisible();
  await expect(header).not.toBeVisible();
}

test.describe("Evaluators page table columns", () => {
  test("project evaluators tab remembers hidden columns", async ({ page }) => {
    await page.goto("/evaluators/project-evaluators");
    await page.waitForURL("**/evaluators/project-evaluators**");

    await hideColumnAndReload({ page, columnName: "status" });
  });

  test("dataset evaluators tab remembers hidden columns", async ({ page }) => {
    await page.goto("/evaluators/dataset-evaluators");
    await page.waitForURL("**/evaluators/dataset-evaluators");

    await hideColumnAndReload({ page, columnName: "description" });
  });
});
