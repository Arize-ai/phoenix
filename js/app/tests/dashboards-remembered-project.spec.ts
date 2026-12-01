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

  test("removes a project deleted in Tracing from the Dashboards picker", async ({
    page,
  }) => {
    const projectName = `dashboards-deleted-${randomUUID()}`;
    const projectId = await createProject({ page, projectName });

    await page.goto("/dashboards");
    await page.getByRole("button", { name: "Project", exact: true }).click();
    const deletedProjectOption = page.getByRole("menuitemradio", {
      name: projectName,
      exact: true,
    });
    await deletedProjectOption.click();
    await expect(page).toHaveURL(
      new RegExp(`/dashboards/projects/${projectId}`)
    );

    await page.getByRole("link", { name: /^Tracing\b/ }).click();
    await page
      .getByRole("searchbox", { name: "Search projects by name" })
      .fill(projectName);
    const projectItem = page
      .locator("tr, li")
      .filter({ hasText: projectName })
      .first();
    await projectItem.getByRole("button").last().click();
    await page.getByRole("menuitem", { name: "Delete", exact: true }).click();
    const projectLink = page.getByRole("link", {
      name: projectName,
      exact: true,
    });
    await page.getByRole("button", { name: "Delete Project" }).click();
    await expect(projectLink).toHaveCount(0);

    await page.getByRole("link", { name: "Dashboards", exact: true }).click();
    await expect(page.getByText("No project selected")).toBeVisible();
    await page.getByRole("button", { name: "Project", exact: true }).click();
    const defaultProjectOption = page.getByRole("menuitemradio", {
      name: "default",
      exact: true,
    });
    await expect(defaultProjectOption).toBeVisible();
    await expect(deletedProjectOption).toHaveCount(0);
  });

  test("redirects before loading the unselected picker and preserves the previous page", async ({
    page,
  }) => {
    const projectName = `dashboards-remembered-${randomUUID()}`;
    const projectId = await createProject({ page, projectName });

    await page.goto("/dashboards");
    await selectDashboardProject({ page, projectName });
    const selectedProject = page.getByRole("button", {
      name: `Project: ${projectName}`,
    });
    const sideNavigation = page.getByTestId("application-side-navigation");
    await expect(selectedProject).toBeVisible();
    await sideNavigation.getByRole("link", { name: /^Tracing\b/ }).click();
    await expect(page).toHaveURL(/\/projects(?:\?|$)/);
    await expect(
      page.getByRole("searchbox", { name: "Search projects by name" })
    ).toBeVisible();

    const unselectedPickerRequests: string[] = [];
    page.on("request", (request) => {
      if (!new URL(request.url()).pathname.endsWith("/graphql")) {
        return;
      }
      const body = request.postDataJSON() as {
        query?: string;
        variables?: { hasSelectedProject?: boolean };
      } | null;
      if (
        body?.query?.includes("query dashboardsLoaderQuery(") &&
        body.variables?.hasSelectedProject === false
      ) {
        unselectedPickerRequests.push(request.url());
      }
    });
    await sideNavigation
      .getByRole("link", { name: "Dashboards", exact: true })
      .click();
    await expect(page).toHaveURL(
      new RegExp(`/dashboards/projects/${projectId}`)
    );
    await expect(selectedProject).toBeVisible();
    expect(unselectedPickerRequests).toHaveLength(0);

    await page.goBack();
    await expect(page).toHaveURL(/\/projects(?:\?|$)/);

    await sideNavigation
      .getByRole("link", { name: "Dashboards", exact: true })
      .click();
    await expect(selectedProject).toBeVisible();
    const deleteResponse = await page.request.delete(
      `/v1/projects/${encodeURIComponent(projectName)}`
    );
    expect(deleteResponse.ok()).toBeTruthy();
    await sideNavigation
      .getByRole("link", { name: "Dashboards", exact: true })
      .click();
    await expect(page.getByText("No project selected")).toBeVisible();
  });
});
