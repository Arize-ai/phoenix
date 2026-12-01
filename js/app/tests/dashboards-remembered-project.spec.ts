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
  test("forgets the remembered project after it is deleted", async ({
    page,
  }) => {
    const keptProjectName = `dashboards-kept-${randomUUID()}`;
    const keptProjectId = await createProject({
      page,
      projectName: keptProjectName,
    });
    const deletedProjectName = `dashboards-deleted-${randomUUID()}`;
    const deletedProjectId = await createProject({
      page,
      projectName: deletedProjectName,
    });

    await page.goto("/dashboards");
    await selectDashboardProject({ page, projectName: keptProjectName });
    await expect(page).toHaveURL(
      new RegExp(`/dashboards/projects/${keptProjectId}`)
    );
    await page.goto("/dashboards");
    await expect(page).toHaveURL(
      new RegExp(`/dashboards/projects/${keptProjectId}`)
    );
    await expect(
      page.getByRole("button", { name: `Project: ${keptProjectName}` })
    ).toBeVisible();

    await selectDashboardProject({ page, projectName: deletedProjectName });
    await expect(page).toHaveURL(
      new RegExp(`/dashboards/projects/${deletedProjectId}`)
    );
    const deleteResponse = await page.request.delete(
      `/v1/projects/${encodeURIComponent(deletedProjectName)}`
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
