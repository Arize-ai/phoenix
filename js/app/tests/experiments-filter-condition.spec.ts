import { randomUUID } from "crypto";
import {
  type APIRequestContext,
  expect,
  type Page,
  type Request,
  test,
} from "@playwright/test";

const SUFFIX = randomUUID().slice(0, 8);
const GPT_HOT = `gpt-hot-${SUFFIX}`;
const GPT_COLD = `gpt-cold-${SUFFIX}`;
const CLAUDE = `claude-${SUFFIX}`;
const ALL_EXPERIMENTS = [GPT_HOT, GPT_COLD, CLAUDE];

async function createDatasetWithExperiments(
  request: APIRequestContext
): Promise<{ datasetId: string; datasetName: string }> {
  // Not SUFFIX: a worker that runs more than one group of these tests runs
  // beforeAll once per group with the same SUFFIX, and dataset names must be
  // unique.
  const datasetName = `experiment-filter-${randomUUID().slice(0, 8)}`;
  const createDatasetResponse = await request.post(
    "/v1/datasets/upload?sync=true",
    {
      data: {
        action: "create",
        name: datasetName,
        inputs: [{ question: "What is 2+2?" }],
        outputs: [{ answer: "4" }],
      },
    }
  );
  expect(
    createDatasetResponse.ok(),
    await createDatasetResponse.text()
  ).toBeTruthy();
  const datasetId: string = (await createDatasetResponse.json()).data
    .dataset_id;
  const metadataByName = {
    [GPT_HOT]: { model: "gpt-5", temperature: 0.7 },
    [GPT_COLD]: { model: "gpt-5", temperature: 0 },
    [CLAUDE]: { model: "claude", temperature: 1 },
  };
  for (const [name, metadata] of Object.entries(metadataByName)) {
    const response = await request.post(
      `/v1/datasets/${datasetId}/experiments`,
      { data: { name, metadata } }
    );
    expect(response.ok()).toBeTruthy();
  }
  return { datasetId, datasetName };
}

function filterField(page: Page) {
  return page.getByRole("textbox", { name: "Filter experiments" });
}

async function expectExperiments(page: Page, names: string[]) {
  for (const name of ALL_EXPERIMENTS) {
    const link = page.getByRole("link", { name, exact: true });
    if (names.includes(name)) {
      await expect(link).toBeVisible();
    } else {
      await expect(link).toHaveCount(0);
    }
  }
}

function urlFilterCondition(page: Page): string | null {
  return new URL(page.url()).searchParams.get("experimentFilterCondition");
}

function isExperimentsQuery({
  request,
  condition,
}: {
  request: Request;
  condition: string | null;
}): boolean {
  if (!new URL(request.url()).pathname.endsWith("/graphql")) {
    return false;
  }
  const body = request.postDataJSON() as {
    query?: string;
    variables?: { experimentFilterCondition?: string | null };
  };
  return (
    body.query?.startsWith("query ExperimentsPageQuery(") === true &&
    body.variables?.experimentFilterCondition === condition
  );
}

async function holdExperimentsQuery({
  page,
  condition,
}: {
  page: Page;
  condition: string | null;
}) {
  const matchesRequest = (request: Request): boolean =>
    isExperimentsQuery({ request, condition });
  let release: () => void = () => {};
  const heldResponse = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/graphql", async (route) => {
    if (matchesRequest(route.request())) {
      await heldResponse;
    }
    await route.continue();
  });
  return { matchesRequest, release };
}

test.describe("Experiments filter condition", () => {
  let datasetId: string;
  let datasetName: string;

  test.beforeAll(async ({ request }) => {
    ({ datasetId, datasetName } = await createDatasetWithExperiments(request));
  });

  test("filters metadata and searches names in one field, keeping the condition after reload", async ({
    page,
  }) => {
    await page.goto(`/datasets/${datasetId}/experiments`);
    await expectExperiments(page, ALL_EXPERIMENTS);
    await expect(filterField(page)).toHaveCount(1);
    await expect(
      page.getByRole("searchbox", { name: "Search experiments" })
    ).toHaveCount(0);
    await expect(
      page.getByRole("button", { name: "Filter experiments by metadata" })
    ).toHaveCount(0);

    await filterField(page).click();
    await page.keyboard.type('metadata["model"] == "gpt-5"');
    await page.keyboard.press("Escape");
    await expectExperiments(page, [GPT_HOT, GPT_COLD]);
    await expect
      .poll(() => urlFilterCondition(page))
      .toBe('metadata["model"] == "gpt-5"');

    await filterField(page).click();
    await page.keyboard.press("End");
    await page.keyboard.type(' and "cold" in name');
    await page.keyboard.press("Escape");
    await expectExperiments(page, [GPT_COLD]);

    await page.reload();
    await expect(filterField(page)).toHaveText(
      'metadata["model"] == "gpt-5" and "cold" in name'
    );
    await expectExperiments(page, [GPT_COLD]);

    await page.getByRole("button", { name: "Clear filter condition" }).click();
    await expect.poll(() => urlFilterCondition(page)).toBeNull();
    await expectExperiments(page, ALL_EXPERIMENTS);
  });

  test("ranks common experiment suggestions and fields ahead of metadata", async ({
    page,
  }) => {
    await page.goto(`/datasets/${datasetId}/experiments`);
    const field = filterField(page);
    await expect(field).toHaveAttribute(
      "aria-placeholder",
      'filter condition (e.g. "text" in name)'
    );
    await field.click();

    const suggestions = page.getByRole("listbox").getByRole("option");
    await expect(suggestions).toHaveText([
      /^search experiment name for text/,
      /^created after a date/,
      /^match a metadata value/,
      /^name/,
      /^description/,
      /^created_at/,
      /^updated_at/,
      /^repetitions/,
      /^project_name/,
      /^metadata/,
    ]);
  });

  test("combines metadata conditions in the filter field", async ({ page }) => {
    await page.goto(
      `/datasets/${datasetId}/experiments?experimentFilterCondition=${encodeURIComponent(
        'metadata["model"] == "gpt-5"'
      )}`
    );
    await expectExperiments(page, [GPT_HOT, GPT_COLD]);

    await filterField(page).click();
    await page.keyboard.press("End");
    await page.keyboard.type(' and metadata["temperature"] == 0.7');
    await page.keyboard.press("Escape");

    await expect(filterField(page)).toHaveText(
      'metadata["model"] == "gpt-5" and metadata["temperature"] == 0.7'
    );
    await expectExperiments(page, [GPT_HOT]);
  });

  test("restores the filter field and rows with browser Back and Forward", async ({
    page,
  }) => {
    const firstCondition = 'metadata["model"] == "gpt-5"';
    const secondCondition = 'metadata["model"] == "claude"';
    await page.goto(
      `/datasets/${datasetId}/experiments?experimentFilterCondition=${encodeURIComponent(firstCondition)}`
    );
    await expectExperiments(page, [GPT_HOT, GPT_COLD]);

    await page.evaluate(() => {
      const state = window.history.state;
      window.history.pushState({ ...state, idx: (state?.idx ?? 0) + 1 }, "");
    });
    await filterField(page).fill(secondCondition);
    await expectExperiments(page, [CLAUDE]);
    await expect.poll(() => urlFilterCondition(page)).toBe(secondCondition);

    await page.goBack();
    await expect.poll(() => urlFilterCondition(page)).toBe(firstCondition);
    await expect(filterField(page)).toHaveText(firstCondition);
    await expectExperiments(page, [GPT_HOT, GPT_COLD]);

    await page.goForward();
    await expect.poll(() => urlFilterCondition(page)).toBe(secondCondition);
    await expect(filterField(page)).toHaveText(secondCondition);
    await expectExperiments(page, [CLAUDE]);
  });

  test("preserves a newer draft while a filter navigation finishes", async ({
    page,
  }) => {
    const submittedCondition = 'metadata["model"] == "gpt-5"';
    const newerDraft = "repetitions >";
    await page.goto(`/datasets/${datasetId}/experiments`);
    await expectExperiments(page, ALL_EXPERIMENTS);

    const heldQuery = await holdExperimentsQuery({
      page,
      condition: submittedCondition,
    });

    try {
      await Promise.all([
        page.waitForRequest(heldQuery.matchesRequest),
        filterField(page).fill(submittedCondition),
      ]);
      await filterField(page).fill(newerDraft);
    } finally {
      heldQuery.release();
    }

    await expect.poll(() => urlFilterCondition(page)).toBe(submittedCondition);
    await expectExperiments(page, [GPT_HOT, GPT_COLD]);
    await expect(filterField(page)).toHaveText(newerDraft);
    await expect(
      page.getByRole("button", { name: "Filter condition error" })
    ).toBeVisible();
  });

  test("waits for unfiltered rows before clearing a filter from the URL", async ({
    page,
  }) => {
    const condition = 'metadata["model"] == "gpt-5"';
    await page.goto(
      `/datasets/${datasetId}/experiments?experimentFilterCondition=${encodeURIComponent(condition)}`
    );
    await expectExperiments(page, [GPT_HOT, GPT_COLD]);

    const heldQuery = await holdExperimentsQuery({ page, condition: null });

    try {
      await Promise.all([
        page.waitForRequest(heldQuery.matchesRequest),
        page.getByRole("button", { name: "Clear filter condition" }).click(),
      ]);
      // Give the router a render opportunity while the response is held.
      await page.evaluate(
        () => new Promise((resolve) => requestAnimationFrame(resolve))
      );
      expect(urlFilterCondition(page)).toBe(condition);
      await expectExperiments(page, [GPT_HOT, GPT_COLD]);
    } finally {
      heldQuery.release();
    }

    await expect.poll(() => urlFilterCondition(page)).toBeNull();
    await expectExperiments(page, ALL_EXPERIMENTS);
  });

  test("supersedes a pending filter when the draft returns to the applied filter", async ({
    page,
  }) => {
    const appliedCondition = 'metadata["model"] == "gpt-5"';
    const pendingCondition = 'metadata["model"] == "claude"';
    await page.goto(
      `/datasets/${datasetId}/experiments?experimentFilterCondition=${encodeURIComponent(appliedCondition)}`
    );
    await expectExperiments(page, [GPT_HOT, GPT_COLD]);

    const heldQuery = await holdExperimentsQuery({
      page,
      condition: pendingCondition,
    });

    try {
      await Promise.all([
        page.waitForRequest(heldQuery.matchesRequest),
        filterField(page).fill(pendingCondition),
      ]);
      await Promise.all([
        page.waitForEvent("requestfailed", heldQuery.matchesRequest),
        filterField(page).fill(appliedCondition),
      ]);
    } finally {
      heldQuery.release();
    }

    expect(urlFilterCondition(page)).toBe(appliedCondition);
    await expect(filterField(page)).toHaveText(appliedCondition);
    await expectExperiments(page, [GPT_HOT, GPT_COLD]);
  });

  test("says No results when the condition matches nothing", async ({
    page,
  }) => {
    await page.goto(
      `/datasets/${datasetId}/experiments?experimentFilterCondition=${encodeURIComponent(
        'metadata["model"] == "missing"'
      )}`
    );
    await expect(page.getByText("No results")).toBeVisible();
  });

  test("shows a rejected URL condition in the field over an unfiltered table", async ({
    page,
  }) => {
    await page.goto(
      `/datasets/${datasetId}/experiments?experimentFilterCondition=${encodeURIComponent(
        "repetitions >"
      )}`
    );
    await expectExperiments(page, ALL_EXPERIMENTS);
    await expect(filterField(page)).toHaveText("repetitions >");
    await expect(
      page.getByRole("button", { name: "Filter condition error" })
    ).toBeVisible();
    expect(urlFilterCondition(page)).toBe("repetitions >");

    await page.getByRole("button", { name: "Clear filter condition" }).click();
    await expect.poll(() => urlFilterCondition(page)).toBeNull();
    await page.reload();
    await expect(filterField(page)).not.toHaveText("repetitions >");
    await expectExperiments(page, ALL_EXPERIMENTS);
  });

  for (const field of ["name", "description"] as const) {
    test(`refetches after an edit stops matching the ${field} filter`, async ({
      page,
      request,
    }) => {
      const name = `edit-${field}-${SUFFIX}`;
      const marker = `matching-${field}-${SUFFIX}`;
      const originalName = field === "name" ? marker : name;
      const response = await request.post(
        `/v1/datasets/${datasetId}/experiments`,
        {
          data: { name: originalName, description: marker },
        }
      );
      expect(response.ok()).toBeTruthy();
      const condition = `"${marker}" in ${field}`;
      await page.goto(
        `/datasets/${datasetId}/experiments?experimentFilterCondition=${encodeURIComponent(condition)}`
      );
      const row = page.getByRole("row").filter({
        has: page.getByRole("link", { name: originalName, exact: true }),
      });
      await row.getByRole("button", { name: "Experiment action menu" }).click();
      await page.getByRole("menuitem", { name: "Edit", exact: true }).click();
      const dialog = page.getByRole("dialog");
      await dialog
        .getByRole("textbox", {
          name: field === "name" ? "Name" : "Description",
          exact: true,
        })
        .fill("updated");
      await dialog.getByRole("button", { name: "Save", exact: true }).click();
      await expect(dialog).toHaveCount(0);
      await expect(page.getByText("No results", { exact: true })).toBeVisible();
      expect(urlFilterCondition(page)).toBe(condition);
    });
  }

  test("keeps the condition in the URL after the dataset breadcrumb", async ({
    page,
  }) => {
    const condition = 'metadata["model"] == "claude"';
    await page.goto(
      `/datasets/${datasetId}/experiments?experimentFilterCondition=${encodeURIComponent(
        condition
      )}`
    );
    await expectExperiments(page, [CLAUDE]);

    await page.getByRole("link", { name: datasetName, exact: true }).click();
    await expect
      .poll(() => new URL(page.url()).pathname)
      .toBe(`/datasets/${datasetId}`);
    await expect.poll(() => urlFilterCondition(page)).toBe(condition);
    await expectExperiments(page, [CLAUDE]);
  });
});
