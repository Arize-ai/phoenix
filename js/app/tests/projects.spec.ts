import { randomUUID } from "crypto";
import {
  expect,
  test,
  type Locator,
  type Page,
  type Request,
} from "@playwright/test";

/**
 * Resolves once no GraphQL request has been in flight for half a second.
 * Playwright's "networkidle" load state belongs to a document navigation, so
 * after an in-app history move it is already satisfied; this watches the
 * requests themselves. Call it before the action whose requests it should see.
 *
 * Only requests seen starting are counted: a request already in flight when
 * this attaches, such as a page's background refresh, finishes on its own
 * time and must not drive the count below zero, which would never settle.
 */
function waitForGraphQLToSettle(page: Page): Promise<void> {
  const isGraphQL = (request: Request) => request.url().includes("/graphql");
  return new Promise((resolve, reject) => {
    const inFlight = new Set<Request>();
    let quiet: NodeJS.Timeout | undefined;
    const deadline = setTimeout(() => {
      stop();
      reject(new Error("GraphQL requests did not settle within 30s"));
    }, 30_000);
    const stop = () => {
      clearTimeout(quiet);
      clearTimeout(deadline);
      page.off("request", onRequest);
      page.off("requestfinished", onSettled);
      page.off("requestfailed", onSettled);
    };
    const armQuiet = () => {
      clearTimeout(quiet);
      if (inFlight.size === 0) {
        quiet = setTimeout(() => {
          stop();
          resolve();
        }, 500);
      }
    };
    const onRequest = (request: Request) => {
      if (isGraphQL(request)) {
        inFlight.add(request);
        clearTimeout(quiet);
      }
    };
    const onSettled = (request: Request) => {
      if (inFlight.delete(request)) {
        armQuiet();
      }
    };
    page.on("request", onRequest);
    page.on("requestfinished", onSettled);
    page.on("requestfailed", onSettled);
    armQuiet();
  });
}

async function createProject(
  page: Page,
  projectName: string,
  description: string
) {
  await page.goto("/projects");
  await page.waitForURL(/\/projects(\?|$)/);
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

/**
 * Gives each prompt variable beyond input, output and metadata a path. The
 * record has no field of the same name for those, so Create waits on them.
 * Fields that already hold a path (a template default, a copied mapping) are
 * left alone. Returns how many arrived filled in.
 */
async function fillDeclaredVariablePaths(
  page: Page,
  dialog: Locator
): Promise<number> {
  const declaredVariablePaths = dialog.getByRole("textbox", {
    name: /^(?!(input|output|metadata) ).+ path mapping$/,
  });
  await expect(declaredVariablePaths.first()).toBeVisible();
  let prefilled = 0;
  for (const pathField of await declaredVariablePaths.all()) {
    // The field is a CodeMirror editor: its placeholder is rendered as text,
    // so an empty field is recognized by the placeholder being shown.
    const isEmpty = (await pathField.locator(".cm-placeholder").count()) > 0;
    if (!isEmpty) {
      prefilled += 1;
      continue;
    }
    await pathField.click();
    await page.keyboard.insertText("input");
  }
  return prefilled;
}

// The evaluator slideovers are routes, so the test asserts on them. Each ends
// in `(\?|$)` because project pages always carry a time-range search param.
const EVALUATORS_URL = /\/projects\/[^/]+\/evaluators(\?|$)/;
const NEW_LLM_EVALUATOR_URL = /\/projects\/[^/]+\/evaluators\/new\/llm(\?|$)/;
const EVALUATOR_GALLERY_URL = /\/projects\/[^/]+\/evaluators\/gallery(\?|$)/;
const GALLERY_AGENTS_CATEGORY_URL =
  /\/projects\/[^/]+\/evaluators\/gallery\?.*\bcategory=AGENTS\b/;
const GALLERY_TEMPLATE_EVALUATOR_URL =
  /\/projects\/[^/]+\/evaluators\/gallery\/new\/template\/[^/?]+(\?|$)/;
const EDIT_EVALUATOR_URL = /\/projects\/[^/]+\/evaluators\/[^/]+\/edit(\?|$)/;
const EVALUATOR_DETAILS_URL = /\/projects\/[^/]+\/evaluators\/[^/]+(\?|$)/;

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
    await page.waitForURL(/\/projects(\?|$)/);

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
    await page.waitForURL(/\/projects(\?|$)/);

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
    await page.waitForURL(/\/projects(\?|$)/);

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

  test("can create, edit, and delete a span LLM evaluator", async ({
    page,
  }) => {
    const evaluatorProjectName = `evaluator-project-${randomUUID().slice(0, 8)}`;
    const evaluatorName = `span-evaluator-${randomUUID().slice(0, 8)}`;
    const updatedEvaluatorName = `${evaluatorName}-updated`;
    await createProject(
      page,
      evaluatorProjectName,
      "Project evaluator lifecycle test"
    );

    const evaluatorsTab = page.getByRole("tab", { name: "Evaluators" });
    await evaluatorsTab.click();
    await expect(page).toHaveURL(EVALUATORS_URL);

    await expect(
      page.getByText("Evaluators read span inputs", { exact: false })
    ).toBeVisible();
    await expect(
      page.getByRole("link", { name: "Browse eval gallery" })
    ).toBeVisible();
    await expect(
      page.getByRole("button", { name: "Build from scratch" })
    ).toBeVisible();
    await expect(
      page.getByRole("searchbox", { name: "Search evaluators by name" })
    ).toHaveCount(0);
    await expect(
      page.getByRole("table", { name: "Project evaluators" })
    ).toHaveCount(0);
    await expect(evaluatorsTab).toContainText("0");

    await page.getByRole("button", { name: "Build from scratch" }).click();
    await expect(
      page.getByRole("menuitem", { name: "Browse eval gallery" })
    ).toHaveCount(0);
    await page.getByRole("menuitem", { name: "New LLM evaluator" }).click();

    // The slideover is a route of its own, so it is linkable and closable with
    // the browser's back button.
    await expect(page).toHaveURL(NEW_LLM_EVALUATOR_URL);
    const createDialog = page.getByRole("dialog", {
      name: "New LLM evaluator",
    });
    await expect(createDialog).toBeVisible();
    // The test bench's inspector reads the evaluator's inputs off a record:
    // the sample span, in a project with no spans yet.
    await expect(
      createDialog.getByRole("heading", { name: "Evaluator inputs" })
    ).toBeVisible();
    await page.goBack();
    await expect(createDialog).not.toBeVisible();
    await expect(page).toHaveURL(EVALUATORS_URL);
    await page.goForward();
    await expect(createDialog).toBeVisible();
    // The annotation output has a "Name" field too; the evaluator's own name is
    // the first one.
    await createDialog.getByLabel("Name").first().fill(evaluatorName);
    await createDialog
      .getByRole("button", { name: "Create", exact: true })
      .click();
    await expect(createDialog).not.toBeVisible();

    const table = page.getByRole("table", { name: "Project evaluators" });
    await expect(
      page.getByRole("searchbox", { name: "Search evaluators by name" })
    ).toBeVisible();
    const evaluatorRow = table
      .getByRole("row")
      .filter({ hasText: evaluatorName });
    await expect(evaluatorRow).toBeVisible();
    await expect(evaluatorsTab).toContainText("1");
    // Exact, because the generated evaluator name contains "span" as a
    // substring.
    await expect(
      evaluatorRow.getByRole("cell", { name: "Span", exact: true })
    ).toBeVisible();
    await expect(
      evaluatorRow.getByRole("cell", { name: "100%" })
    ).toBeVisible();

    // The evaluator's name links to its read-only details page.
    await evaluatorRow
      .getByRole("link", { name: evaluatorName, exact: true })
      .click();
    await expect(page).toHaveURL(EVALUATOR_DETAILS_URL);
    await expect(
      page.getByRole("heading", { name: `Evaluator: ${evaluatorName}` })
    ).toBeVisible();
    await expect(page.getByRole("heading", { name: "Scope" })).toBeVisible();
    await expect(page.getByRole("heading", { name: "Prompt" })).toBeVisible();
    await page.goBack();
    await expect(page).toHaveURL(EVALUATORS_URL);

    await evaluatorRow
      .getByRole("button", { name: "Evaluator actions" })
      .click();
    await page.getByRole("menuitem", { name: "Edit" }).click();
    await expect(page).toHaveURL(EDIT_EVALUATOR_URL);
    const editDialog = page.getByRole("dialog", {
      name: `Edit LLM evaluator “${evaluatorName}”`,
    });
    await expect(editDialog).toBeVisible();
    await editDialog.getByLabel("Name").first().fill(updatedEvaluatorName);
    await editDialog.getByRole("button", { name: "Update" }).click();
    await expect(editDialog).not.toBeVisible();

    // The edit slideover is nested under the details page, so saving lands on
    // the details view showing the fresh name.
    await expect(page).toHaveURL(EVALUATOR_DETAILS_URL);
    await expect(
      page.getByRole("heading", { name: `Evaluator: ${updatedEvaluatorName}` })
    ).toBeVisible();

    // Deletion lives on the list's row action menu, not the details page.
    const listSettled = waitForGraphQLToSettle(page);
    await page.goBack();
    await expect(page).toHaveURL(EVALUATORS_URL);
    // The list renders from the Relay store and refreshes over the network
    // in the background; nothing visible marks that refresh landing. Deleting
    // while it is in flight makes the refresh resolve the deleted row's
    // evaluator after the commit, which errors the query and unmounts the
    // page, so let the refresh land first — a user would not beat a request.
    await listSettled;
    const updatedRow = table
      .getByRole("row")
      .filter({ hasText: updatedEvaluatorName });
    await expect(updatedRow).toBeVisible();
    await updatedRow.getByRole("button", { name: "Evaluator actions" }).click();
    await page.getByRole("menuitem", { name: "Delete" }).click();
    const deleteDialog = page.getByRole("dialog").filter({
      has: page.getByRole("heading", { name: "Delete evaluator" }),
    });
    await expect(deleteDialog).toBeVisible();
    await deleteDialog
      .getByRole("button", { name: "Delete evaluator" })
      .click();
    await expect(deleteDialog).not.toBeVisible();
    await expect(updatedRow).not.toBeVisible();
    await expect(evaluatorsTab).toContainText("0");
    await expect(
      page.getByRole("button", { name: "Build from scratch" })
    ).toBeVisible();
    await expect(
      page.getByRole("searchbox", { name: "Search evaluators by name" })
    ).toHaveCount(0);
  });

  test("creating an evaluator from the gallery lands on the evaluator list", async ({
    page,
  }) => {
    const galleryProjectName = `gallery-project-${randomUUID().slice(0, 8)}`;
    const evaluatorName = `gallery-evaluator-${randomUUID().slice(0, 8)}`;
    await createProject(
      page,
      galleryProjectName,
      "Project evaluator gallery creation test"
    );

    await page.getByRole("tab", { name: "Evaluators" }).click();
    await expect(page).toHaveURL(EVALUATORS_URL);

    // The gallery is a route of its own, so it is linkable and closable with
    // the browser's back button.
    const gallery = page.getByRole("dialog", { name: "Evaluator gallery" });
    await page.getByRole("link", { name: "Browse eval gallery" }).click();
    await expect(page).toHaveURL(EVALUATOR_GALLERY_URL);
    await expect(gallery).toBeVisible();
    await page.goBack();
    await expect(gallery).not.toBeVisible();
    await expect(page).toHaveURL(EVALUATORS_URL);

    // A category card opens the gallery on that category, with no card
    // selected until one is chosen.
    await page.getByRole("link", { name: /^Agents/ }).click();
    await expect(page).toHaveURL(GALLERY_AGENTS_CATEGORY_URL);
    await expect(gallery).toBeVisible();
    await expect(
      gallery.getByText("Select an evaluator or template to see details.")
    ).toBeVisible();
    await gallery
      .getByRole("listbox", { name: "Evaluators and templates" })
      .getByRole("group", { name: "Agents", exact: true })
      .getByRole("option")
      .first()
      .click();

    // Dismissing the creation slideover returns to the gallery it was
    // launched from, still on its category: the slideover nests under the
    // gallery route and keeps its search.
    await gallery
      .getByRole("button", { name: "Customize this evaluator" })
      .click();
    await expect(page).toHaveURL(GALLERY_TEMPLATE_EVALUATOR_URL);
    const createDialog = page.getByRole("dialog", {
      name: /^Create “.+” evaluator$/,
    });
    await expect(createDialog).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(createDialog).not.toBeVisible();
    await expect(page).toHaveURL(GALLERY_AGENTS_CATEGORY_URL);
    await expect(gallery).toBeVisible();

    // Creating one ends the journey on the list, showing the new evaluator.
    await gallery
      .getByRole("button", { name: "Customize this evaluator" })
      .click();
    await expect(createDialog).toBeVisible();
    await createDialog.getByLabel("Name").first().fill(evaluatorName);
    // Every template here declares such a variable, and ships a default path
    // for it, so at least one field arrives filled in.
    expect(await fillDeclaredVariablePaths(page, createDialog)).toBeGreaterThan(
      0
    );
    await createDialog
      .getByRole("button", { name: "Create", exact: true })
      .click();
    await expect(createDialog).not.toBeVisible();
    await expect(gallery).not.toBeVisible();
    await expect(page).toHaveURL(EVALUATORS_URL);
    const evaluatorRows = page
      .getByRole("table", { name: "Project evaluators" })
      .getByRole("row");
    await expect(
      evaluatorRows.filter({ hasText: evaluatorName })
    ).toBeVisible();

    // A duplicate's default name is valid and unused, so it saves as is.
    const copyName = `${evaluatorName}_copy`;
    await page.getByRole("button", { name: "Add evaluator" }).click();
    await page
      .getByRole("menuitem", { name: "Copy existing LLM evaluator" })
      .click();
    await page.getByRole("menuitem", { name: evaluatorName }).click();
    const copyDialog = page.getByRole("dialog", {
      name: /^Copy LLM evaluator/,
    });
    await expect(copyDialog).toBeVisible();
    await expect(copyDialog.getByLabel("Name").first()).toHaveValue(copyName);
    await fillDeclaredVariablePaths(page, copyDialog);
    await copyDialog
      .getByRole("button", { name: "Create", exact: true })
      .click();
    await expect(copyDialog).not.toBeVisible();
    await expect(evaluatorRows.filter({ hasText: copyName })).toBeVisible();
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
    await page.waitForURL(/\/projects(\?|$)/);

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
      const seededSpans = [
        { endTime: new Date(now - 45 * dayMs), durationMs: 500 },
        { endTime: new Date(now) },
      ];
      for (const seededSpan of seededSpans) {
        await sendSpan({ page, projectName, ...seededSpan });
      }
      // Span ingestion is asynchronous and the projects page loads each
      // project's metrics once, so it must not load before every span lands.
      await expect
        .poll(async () => {
          const response = await page.request.get(
            `/v1/projects/${encodeURIComponent(projectName)}/spans`
          );
          return (await response.json()).data.length;
        })
        .toBe(seededSpans.length);
      const seededCount = String(seededSpans.length);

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
      await expect(
        traceCount.getByText(seededCount, { exact: true })
      ).toBeVisible();
      await expect(
        sessionCount.getByText(seededCount, { exact: true })
      ).toBeVisible();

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
