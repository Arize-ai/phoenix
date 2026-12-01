import { randomUUID } from "crypto";
import type { Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

async function createProject({
  page,
  projectName,
}: {
  page: Page;
  projectName: string;
}): Promise<string> {
  const response = await page.request.post("/v1/projects", {
    data: { name: projectName },
  });
  expect(response.ok()).toBeTruthy();
  const body = await response.json();
  return body.data.id;
}

async function selectDashboardProject({
  page,
  projectName,
}: {
  page: Page;
  projectName: string;
}) {
  await page.getByRole("button", { name: /^Project/ }).click();
  await page
    .getByRole("searchbox", { name: "Search projects" })
    .fill(projectName);
  await page.getByRole("menuitemradio", { name: projectName }).click();
}

test.describe("Dashboards remembered project", () => {
  test("returns to the remembered project when it still exists", async ({
    page,
  }) => {
    const projectName = `dashboards-kept-${randomUUID()}`;
    const projectId = await createProject({ page, projectName });

    await page.goto("/dashboards");
    await selectDashboardProject({ page, projectName });
    await expect(page).toHaveURL(
      new RegExp(`/dashboards/projects/${projectId}`)
    );

    await page.goto("/dashboards");
    await expect(page).toHaveURL(
      new RegExp(`/dashboards/projects/${projectId}`)
    );
    await expect(
      page.getByRole("button", { name: `Project: ${projectName}` })
    ).toBeVisible();
  });

  test("forgets the remembered project after it is deleted", async ({
    page,
  }) => {
    const projectName = `dashboards-deleted-${randomUUID()}`;
    const projectId = await createProject({ page, projectName });

    await page.goto("/dashboards");
    await selectDashboardProject({ page, projectName });
    await expect(page).toHaveURL(
      new RegExp(`/dashboards/projects/${projectId}`)
    );

    const deleteResponse = await page.request.delete(
      `/v1/projects/${encodeURIComponent(projectName)}`
    );
    expect(deleteResponse.ok()).toBeTruthy();

    for (let visit = 0; visit < 2; visit++) {
      await page.goto("/dashboards");
      await expect(page.getByText("No project selected")).toBeVisible();
      await expect(page).toHaveURL(/\/dashboards(\?|$)/);
      await expect(page.getByText("Something went wrong")).toHaveCount(0);
      await expect(page.getByRole("button", { name: "Project" })).toBeVisible();
    }
  });
});
