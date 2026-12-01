import { randomUUID } from "crypto";
import { expect, test, type Locator, type Page } from "@playwright/test";

async function createProject(
  page: Page,
  projectName: string,
  description: string
) {
  await page.goto("/projects");
  await page.waitForURL("**/projects");
  await page.getByRole("button", { name: "New Project" }).click();
  await expect(
    page.getByRole("heading", { name: "New project" })
  ).toBeVisible();
  await page.getByRole("textbox", { name: "Name" }).fill(projectName);
  await page.getByRole("textbox", { name: "Description" }).fill(description);
  await page.getByRole("button", { name: "Create" }).click();
  await expect(page).toHaveURL(/\/projects\/.+/);
}

/**
 * Give a project its first span through the REST API. A brand-new project is
 * covered by the onboarding guide until it has a trace, so tests that work
 * with the tabs of a fresh project seed one first.
 */
async function sendSpan({
  page,
  projectName,
  endTime = new Date(),
  durationMs = 50,
}: {
  page: Page;
  projectName: string;
  endTime?: Date;
  durationMs?: number;
}): Promise<void> {
  const response = await page.request.post(
    `/v1/projects/${encodeURIComponent(projectName)}/spans`,
    {
      data: {
        data: [
          {
            name: "seed-span",
            context: {
              trace_id: randomUUID().replace(/-/g, ""),
              span_id: randomUUID().replace(/-/g, "").slice(0, 16),
            },
            span_kind: "CHAIN",
            parent_id: null,
            start_time: new Date(endTime.getTime() - durationMs).toISOString(),
            end_time: endTime.toISOString(),
            status_code: "OK",
            attributes: { "input.value": "hello", "session.id": randomUUID() },
          },
        ],
      },
    }
  );
  expect(response.ok()).toBeTruthy();
}

function onboardingGuide(page: Page) {
  return page.getByRole("region", { name: "Set up tracing for this project" });
}

async function clickSortableHeaderAndExpect(
  header: Locator,
  direction: "ascending" | "descending"
) {
  await header.locator(".sort").click();
  await expect(header).toHaveAttribute("aria-sort", direction);
}

test.describe.serial("Projects", () => {
  const projectName = `test-project-${randomUUID()}`;
  test("can create a project", async ({ page }) => {
    await page.goto("/projects");
    await page.waitForURL("**/projects");

    await page.getByRole("button", { name: "New Project" }).click();
    await expect(
      page.getByRole("heading", { name: "New project" })
    ).toBeVisible();

    await page.getByRole("textbox", { name: "Name" }).fill(projectName);
    await page
      .getByRole("textbox", { name: "Description" })
      .fill("A project created in Playwright");

    await page.getByRole("button", { name: "Create" }).click();
    // toHaveURL because React Router client-side nav doesn't trigger a full "load" event
    await expect(page).toHaveURL(/\/projects\/.+/);

    // Project name appears in breadcrumbs, not as a heading
    await expect(
      page.getByRole("list", { name: "Breadcrumbs" }).getByRole("link", {
        name: projectName,
      })
    ).toBeVisible();
  });

  test("can delete a project and it disappears from the listing", async ({
    page,
  }) => {
    await page.goto("/projects");
    await page.waitForURL("**/projects");

    const search = page.getByRole("searchbox", {
      name: "Search projects by name",
    });
    await search.fill(projectName);
    const projectItem = page
      .locator("tr, li")
      .filter({ hasText: projectName })
      .first();
    await expect(projectItem).toBeVisible();
    await projectItem.getByRole("button").last().click();

    await page.getByRole("menuitem", { name: "Delete" }).click();
    await expect(
      page.getByRole("heading", { name: "Delete Project", exact: true })
    ).toBeVisible();

    await page.getByRole("button", { name: "Delete Project" }).click();
    await expect(
      page.getByRole("heading", { name: "Delete Project", exact: true })
    ).not.toBeVisible();

    await expect(
      page.getByRole("link", { name: projectName })
    ).not.toBeVisible();
    await expect(
      page.getByRole("heading", { name: projectName, exact: true })
    ).not.toBeVisible();
  });

  test("supports table filtering and sorting on projects page", async ({
    page,
  }) => {
    const id = randomUUID().slice(0, 8);
    const projectNameA = `compiler-project-${id}-a`;
    const projectNameZ = `compiler-project-${id}-z`;

    await createProject(page, projectNameA, "Compiler sort test project A");
    await createProject(page, projectNameZ, "Compiler sort test project Z");

    await page.goto("/projects");
    await page.waitForURL("**/projects");

    await page.getByRole("radio", { name: "Table view" }).click();

    const search = page.getByRole("searchbox", {
      name: "Search projects by name",
    });
    await search.fill(`compiler-project-${id}`);
    await expect(page.getByRole("link", { name: projectNameA })).toBeVisible();
    await expect(page.getByRole("link", { name: projectNameZ })).toBeVisible();

    const table = page.getByTestId("projects-table");
    await expect(table).toBeVisible();
    const nameHeader = page.getByRole("columnheader", { name: "name" });

    await clickSortableHeaderAndExpect(nameHeader, "ascending");
    await expect(page.getByRole("link", { name: projectNameA })).toBeVisible();

    await clickSortableHeaderAndExpect(nameHeader, "descending");
    await expect(page.getByRole("link", { name: projectNameZ })).toBeVisible();

    await search.fill(projectNameA);
    await expect(page.getByRole("link", { name: projectNameA })).toBeVisible();
    await expect(
      page.getByRole("link", { name: projectNameZ })
    ).not.toBeVisible();
  });

  test("blocks a new project's tabs with onboarding until its first trace arrives", async ({
    page,
  }) => {
    const newProjectName = `test-onboarding-${randomUUID().slice(0, 8)}`;
    await createProject(page, newProjectName, "Awaiting traces");

    // The guide covers the tab panel and takes focus; the panel behind it is
    // inert while the tab strip stays usable.
    const guide = onboardingGuide(page);
    await expect(guide).toBeVisible();
    await expect(guide).toContainText("Waiting for traces to arrive");
    const panels = page.locator(".project-onboarding-overlay__content");
    await expect(panels).toHaveAttribute("inert", "");

    // Config is usable before the first trace: its panel is not wrapped by
    // the guide at all.
    await page.getByRole("tab", { name: "Config" }).click();
    await expect(guide).not.toBeVisible();
    await expect(page.locator(".project-onboarding-overlay")).toHaveCount(0);
    await expect(
      page.getByRole("heading", { name: "Project Settings" })
    ).toBeVisible();

    // Back on a streaming tab the guide returns.
    await page.getByRole("tab", { name: "Spans" }).click();
    await expect(guide).toBeVisible();

    // The first span dismisses the guide without a reload, and the table
    // underneath already shows it.
    await sendSpan({ page, projectName: newProjectName });
    await expect(guide).not.toBeVisible({ timeout: 20_000 });
    await expect(panels).not.toHaveAttribute("inert", "");
    await expect(page.getByText("seed-span").first()).toBeVisible();
  });

  test("can edit project description and gradient from config tab", async ({
    page,
  }) => {
    const editProjectName = `test-edit-project-${randomUUID().slice(0, 8)}`;
    await createProject(page, editProjectName, "Original description");

    // Navigate to the Config tab. It stays usable on a project with no traces.
    await page.getByRole("tab", { name: "Config" }).click();

    // Locate the Project Settings card
    const settingsCard = page
      .locator("section")
      .filter({ has: page.getByRole("heading", { name: "Project Settings" }) });
    await expect(settingsCard).toBeVisible();

    // Verify the Edit button is visible
    const editButton = settingsCard.getByRole("button", { name: "Edit" });
    await expect(editButton).toBeVisible();

    // Verify the project name is displayed as read-only
    await expect(settingsCard.getByLabel("Project Name")).toHaveValue(
      editProjectName
    );

    // Click Edit to enter edit mode
    await editButton.click();

    // Verify the description field is visible and editable
    const descriptionField = settingsCard.getByLabel("Description");
    await expect(descriptionField).toBeVisible();

    // Update the description
    await descriptionField.fill("Updated description");

    // Save changes
    await settingsCard.getByRole("button", { name: "Save" }).click();

    // After save, should exit edit mode — Edit button should reappear
    await expect(editButton).toBeVisible();

    // Verify the updated description is shown in read-only mode
    await expect(settingsCard.getByLabel("Description")).toHaveValue(
      "Updated description"
    );

    // Re-enter edit mode and verify description is pre-filled
    await editButton.click();
    await expect(settingsCard.getByLabel("Description")).toHaveValue(
      "Updated description"
    );

    // Cancel should exit edit mode without saving
    await settingsCard.getByLabel("Description").fill("Should not be saved");
    await settingsCard.getByRole("button", { name: "Cancel" }).click();
    await expect(editButton).toBeVisible();
    await expect(settingsCard.getByLabel("Description")).toHaveValue(
      "Updated description"
    );
  });

  test("project table remains usable after mutation workflows", async ({
    page,
  }) => {
    const postMutationProject = `compiler-post-mutation-${randomUUID().slice(0, 8)}`;
    await createProject(
      page,
      postMutationProject,
      "Created after previous mutations to verify table stability"
    );

    await page.goto("/projects");
    await page.waitForURL("**/projects");

    const search = page.getByRole("searchbox", {
      name: "Search projects by name",
    });
    await search.fill(postMutationProject);

    await expect(
      page.getByRole("link", { name: postMutationProject })
    ).toBeVisible();
  });
});

for (const view of ["Grid view", "Table view"]) {
  for (const {
    action,
    dialogName,
    button,
    remainingCount,
    remainingLatency,
  } of [
    {
      action: "Clear All Data",
      dialogName: "Clear Project",
      button: "Clear",
      remainingCount: "0",
      remainingLatency: "--",
    },
    {
      action: "Remove Data",
      dialogName: "Remove Data",
      button: "Remove Data",
      remainingCount: "1",
      remainingLatency: "50ms",
    },
  ]) {
    test(`${view} updates project metrics after ${action}`, async ({
      page,
    }) => {
      const projectName = `metrics-${randomUUID()}`;
      const now = Date.now();
      const dayMs = 24 * 60 * 60 * 1000;
      await createProject(page, projectName, "Project metrics refresh");
      await sendSpan({
        page,
        projectName,
        endTime: new Date(now - 45 * dayMs),
        durationMs: 500,
      });
      await sendSpan({ page, projectName, endTime: new Date(now) });

      const timeRange = new URLSearchParams({
        timeRangeStart: new Date(now - 60 * dayMs).toISOString(),
        timeRangeEnd: new Date(now + dayMs).toISOString(),
      });
      await page.goto(`/projects?${timeRange}`);
      await page.getByRole("radio", { name: view }).click();
      await page
        .getByRole("searchbox", { name: "Search projects by name" })
        .fill(projectName);
      const projectItems = page
        .getByRole(view === "Grid view" ? "listitem" : "row")
        .filter({
          has: page.getByRole("heading", { name: "Traces", exact: true }),
        });
      await expect(projectItems).toHaveCount(1);
      const projectItem = projectItems.filter({ hasText: projectName });
      const traceCount = projectItem
        .getByRole("heading", { name: "Traces", exact: true })
        .locator("..");
      const sessionCount = projectItem
        .getByRole("heading", { name: "Sessions", exact: true })
        .locator("..");
      await expect(traceCount.getByText("2", { exact: true })).toBeVisible();
      await expect(sessionCount.getByText("2", { exact: true })).toBeVisible();

      const p50Latency = projectItem
        .getByRole("heading", { name: "Latency P50", exact: true })
        .locator("..");
      await expect(
        p50Latency.getByText("275ms", { exact: true })
      ).toBeVisible();

      let metricsQueryCount = 0;
      page.on("request", (request) => {
        const body = request.postData();
        if (body?.includes("query ProjectsPageProjectMetricsQuery")) {
          metricsQueryCount++;
        }
      });

      await projectItem.getByRole("button").last().click();
      await page.getByRole("menuitem", { name: action, exact: true }).click();
      const dialog = page.getByRole("dialog", { name: dialogName });
      await dialog.getByRole("button", { name: button, exact: true }).click();
      await expect(dialog).not.toBeVisible();

      await expect(
        traceCount.getByText(remainingCount, { exact: true })
      ).toBeVisible();
      await expect(
        sessionCount.getByText(remainingCount, { exact: true })
      ).toBeVisible();
      await expect(
        p50Latency.getByText(remainingLatency, { exact: true })
      ).toBeVisible();
      expect(metricsQueryCount).toBe(0);
    });
  }
}
