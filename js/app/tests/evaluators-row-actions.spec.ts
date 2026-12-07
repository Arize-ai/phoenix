import { randomUUID } from "crypto";
import type { APIRequestContext, Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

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

async function createDatasetEvaluator({
  request,
  name,
}: {
  request: APIRequestContext;
  name: string;
}): Promise<void> {
  const datasetResponse = await request.post("/v1/datasets/upload?sync=true", {
    data: {
      action: "create",
      name,
      inputs: [{ input: "What is 2+2?" }],
      outputs: [{ output: "4" }],
    },
  });
  expect(datasetResponse.ok()).toBeTruthy();
  const datasetId = (await datasetResponse.json()).data.dataset_id;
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
