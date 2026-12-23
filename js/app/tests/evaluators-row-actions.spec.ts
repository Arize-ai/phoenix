import { randomUUID } from "crypto";
import type { APIRequestContext, Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

import { waitForGraphQLToSettle } from "./utils/waitForGraphQLToSettle";

const EMPTY_INPUT_MAPPING = { literal_mapping: {}, path_mapping: {} };

async function createDecisionEvaluator({
  request,
  name,
}: {
  request: APIRequestContext;
  name: string;
}): Promise<string> {
  const decisionResponse = await request.post("/graphql", {
    data: {
      operationName: "CreateRowActionsDecisionForTest",
      query: `
        mutation CreateRowActionsDecisionForTest($input: CreateDecisionInput!) {
          createDecision(input: $input) {
            version {
              id
            }
          }
        }
      `,
      variables: {
        input: {
          name,
          version: {
            templateFormat: "MUSTACHE",
            state: { json: "{{input}}" },
            questions: [
              {
                predicate: {
                  name: "is_helpful",
                  instructions: "Is the response helpful?",
                },
              },
            ],
            modelProvider: "OPENAI",
            modelName: "gpt-4o-mini",
          },
        },
      },
    },
  });
  expect(decisionResponse.ok()).toBeTruthy();
  const decisionBody = await decisionResponse.json();
  expect(decisionBody.errors).toBeUndefined();
  const evaluatorResponse = await request.post("/v1/evaluators", {
    data: {
      type: "decision",
      name,
      decision: {
        selector: {
          type: "version",
          decision_version_id: decisionBody.data.createDecision.version.id,
        },
      },
    },
  });
  expect(evaluatorResponse.ok()).toBeTruthy();
  return (await evaluatorResponse.json()).data.id;
}

/** A project evaluator, turned off so it never queues work. */
async function createProjectEvaluator({
  request,
  name,
}: {
  request: APIRequestContext;
  name: string;
}): Promise<{ projectId: string; projectEvaluatorId: string }> {
  const projectResponse = await request.post("/v1/projects", {
    data: { name },
  });
  expect(projectResponse.ok()).toBeTruthy();
  const projectId = (await projectResponse.json()).data.id;
  const evaluatorId = await createDecisionEvaluator({ request, name });
  const bindingResponse = await request.post(
    `/v1/projects/${encodeURIComponent(projectId)}/evaluators`,
    {
      data: {
        name,
        evaluator_id: evaluatorId,
        evaluation_target: "SPAN",
        sampling_rate: 1,
        enabled: false,
      },
    }
  );
  expect(bindingResponse.ok()).toBeTruthy();
  return {
    projectId,
    projectEvaluatorId: (await bindingResponse.json()).data.id,
  };
}

/**
 * Creates a dataset with a decision evaluator bound under each name.
 * @param params.datasetName - name of the new dataset
 * @param params.evaluatorNames - one dataset evaluator is bound per name
 * @returns the dataset's id
 */
async function createDatasetWithEvaluators({
  request,
  datasetName,
  evaluatorNames,
}: {
  request: APIRequestContext;
  datasetName: string;
  evaluatorNames: string[];
}): Promise<string> {
  const datasetResponse = await request.post("/v1/datasets/upload?sync=true", {
    data: {
      action: "create",
      name: datasetName,
      inputs: [{ input: "What is 2+2?" }],
      outputs: [{ output: "4" }],
    },
  });
  expect(datasetResponse.ok()).toBeTruthy();
  const datasetId: string = (await datasetResponse.json()).data.dataset_id;
  for (const name of evaluatorNames) {
    const evaluatorId = await createDecisionEvaluator({ request, name });
    const bindingResponse = await request.post(
      `/v1/datasets/${encodeURIComponent(datasetId)}/evaluators`,
      {
        data: {
          name,
          evaluator_id: evaluatorId,
          input_mapping: EMPTY_INPUT_MAPPING,
        },
      }
    );
    expect(bindingResponse.ok()).toBeTruthy();
  }
  return datasetId;
}

async function createDatasetEvaluator({
  request,
  name,
}: {
  request: APIRequestContext;
  name: string;
}): Promise<void> {
  await createDatasetWithEvaluators({
    request,
    datasetName: name,
    evaluatorNames: [name],
  });
}

/**
 * Searches for the two evaluators, sorts them by name both ways, then
 * narrows the search to the first one.
 */
async function expectSearchAndSortToRefetchRows({
  page,
  searchLabel,
  alphaName,
  betaName,
  suffix,
}: {
  page: Page;
  searchLabel: string;
  alphaName: string;
  betaName: string;
  suffix: string;
}) {
  const evaluatorLinks = page.getByRole("link", {
    name: new RegExp(`-evaluator-${suffix}$`),
  });
  const nameHeader = page.getByRole("columnheader", { name: "name" });
  const sortByName = nameHeader.getByRole("button", {
    name: "name",
    exact: true,
  });
  const search = page.getByRole("searchbox", { name: searchLabel });

  await search.fill(suffix);
  await expect(evaluatorLinks).toHaveCount(2);

  await sortByName.click();
  await expect(nameHeader).toHaveAttribute("aria-sort", "ascending");
  await expect(evaluatorLinks).toHaveText([alphaName, betaName]);

  await sortByName.click();
  await expect(nameHeader).toHaveAttribute("aria-sort", "descending");
  await expect(evaluatorLinks).toHaveText([betaName, alphaName]);

  await search.fill(alphaName);
  await expect(evaluatorLinks).toHaveText([alphaName]);
}

async function openRowMenu({ page, name }: { page: Page; name: string }) {
  await page
    .getByRole("row")
    .filter({ hasText: name })
    .getByRole("button", { name: "Evaluator actions" })
    .click();
}

async function deleteFromRowMenu({ page, name }: { page: Page; name: string }) {
  const row = page.getByRole("row").filter({ hasText: name });
  await expect(row).toBeVisible();
  await openRowMenu({ page, name });
  await page.getByRole("menuitem", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete evaluator" }).click();
  await expect(row).toHaveCount(0);
}

const uniqueName = (prefix: string) => `${prefix}-${randomUUID().slice(0, 8)}`;

test.describe("Evaluators page row actions", () => {
  test("project evaluators tab edits and deletes from the row menu", async ({
    page,
  }) => {
    const name = uniqueName("row-actions-project");
    const { projectId, projectEvaluatorId } = await createProjectEvaluator({
      request: page.request,
      name,
    });

    await page.goto("/evaluators/project-evaluators");
    await openRowMenu({ page, name });
    await page.getByRole("menuitem", { name: "Edit" }).click();
    await page.waitForURL(
      `**/projects/${encodeURIComponent(projectId)}/evaluators/${encodeURIComponent(projectEvaluatorId)}/edit**`
    );

    await page.goto("/evaluators/project-evaluators");
    await deleteFromRowMenu({ page, name });
  });

  test("dataset evaluators tab edits and deletes from the row menu", async ({
    page,
  }) => {
    const name = uniqueName("row-actions-dataset");
    await createDatasetEvaluator({ request: page.request, name });

    await page.goto("/evaluators/dataset-evaluators");
    await openRowMenu({ page, name });
    await page.getByRole("menuitem", { name: "Edit" }).click();
    const editDialog = page.getByRole("dialog", {
      name: "Edit decision evaluator",
    });
    await expect(editDialog).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(editDialog).toHaveCount(0);

    await deleteFromRowMenu({ page, name });
  });

  test("dataset evaluators tab keeps a deleted row out when a list request answers after the delete", async ({
    page,
  }) => {
    const name = uniqueName("row-actions-dataset-late-list");
    await createDatasetEvaluator({ request: page.request, name });
    let releaseListResponses: () => void = () => {};
    const listResponsesReleased = new Promise<void>((resolve) => {
      releaseListResponses = resolve;
    });
    const listResponsesReadFromServer: Promise<unknown>[] = [];
    const deliveredListResponses: Promise<void>[] = [];
    await page.route("**/graphql", async (route) => {
      const body = route.request().postDataJSON() as { query?: string };
      if (!body.query?.startsWith("query DatasetEvaluatorsTabTableQuery(")) {
        await route.continue();
        return;
      }
      const responseRead = route.fetch();
      listResponsesReadFromServer.push(responseRead);
      const response = await responseRead;
      const delivered = listResponsesReleased.then(() =>
        route.fulfill({ response })
      );
      deliveredListResponses.push(delivered);
      await delivered;
    });

    await page.goto("/evaluators/dataset-evaluators");
    await expect(page.getByRole("row").filter({ hasText: name })).toBeVisible();
    // A list request held here never finishes, so this settles only when none
    // started after the page's own requests.
    await waitForGraphQLToSettle(page);
    await Promise.all(listResponsesReadFromServer);
    await deleteFromRowMenu({ page, name });
    releaseListResponses();
    await Promise.all(deliveredListResponses);

    await expect(page.getByRole("row").filter({ hasText: name })).toHaveCount(
      0
    );
  });

  test("all evaluators tab deletes project and dataset evaluators from the row menu", async ({
    page,
  }) => {
    const projectEvaluatorName = uniqueName("row-actions-all-project");
    const datasetEvaluatorName = uniqueName("row-actions-all-dataset");
    await createProjectEvaluator({
      request: page.request,
      name: projectEvaluatorName,
    });
    await createDatasetEvaluator({
      request: page.request,
      name: datasetEvaluatorName,
    });

    await page.goto("/evaluators/all");
    await deleteFromRowMenu({ page, name: projectEvaluatorName });
    await deleteFromRowMenu({ page, name: datasetEvaluatorName });
  });
});

test.describe("Dataset evaluators search and sort", () => {
  for (const { title, searchLabel, getPath } of [
    {
      title: "dataset evaluators tab",
      searchLabel: "Search evaluators or datasets",
      getPath: () => "/evaluators/dataset-evaluators",
    },
    {
      title: "dataset's evaluators page",
      searchLabel: "Search evaluators by name",
      getPath: (datasetId: string) =>
        `/datasets/${encodeURIComponent(datasetId)}/evaluators`,
    },
  ]) {
    test(`${title} refetches rows when the search or sort changes`, async ({
      page,
    }) => {
      const suffix = randomUUID().slice(0, 8);
      const alphaName = `alpha-evaluator-${suffix}`;
      const betaName = `beta-evaluator-${suffix}`;
      const datasetId = await createDatasetWithEvaluators({
        request: page.request,
        datasetName: `search-sort-${suffix}`,
        evaluatorNames: [betaName, alphaName],
      });

      await page.goto(getPath(datasetId));
      await expectSearchAndSortToRefetchRows({
        page,
        searchLabel,
        alphaName,
        betaName,
        suffix,
      });
    });
  }
});
