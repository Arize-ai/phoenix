import { randomUUID } from "crypto";
import {
  type APIRequestContext,
  expect,
  type Page,
  test,
} from "@playwright/test";

async function createDatasetWithExperiments({
  request,
  experimentNames,
}: {
  request: APIRequestContext;
  experimentNames: string[];
}): Promise<string> {
  const createDatasetResponse = await request.post(
    "/v1/datasets/upload?sync=true",
    {
      data: {
        action: "create",
        name: `experiment-delete-${randomUUID().slice(0, 8)}`,
        inputs: [{ question: "What is 2+2?" }],
        outputs: [{ answer: "4" }],
      },
    }
  );
  expect(createDatasetResponse.ok()).toBeTruthy();
  const datasetId: string = (await createDatasetResponse.json()).data
    .dataset_id;
  for (const name of experimentNames) {
    const response = await request.post(
      `/v1/datasets/${datasetId}/experiments`,
      { data: { name } }
    );
    expect(response.ok()).toBeTruthy();
  }
  return datasetId;
}

async function deleteExperiment({ page, name }: { page: Page; name: string }) {
  await page
    .getByRole("row")
    .filter({ has: page.getByRole("link", { name, exact: true }) })
    .getByRole("button", { name: "Experiment action menu" })
    .click();
  await page.getByRole("menuitem", { name: "Delete" }).click();
  await page.getByRole("button", { name: "Delete Experiment" }).click();
}

test("deleting experiments updates the count and shows the empty state", async ({
  page,
  request,
}) => {
  const datasetId = await createDatasetWithExperiments({
    request,
    experimentNames: ["first-experiment", "second-experiment"],
  });
  await page.goto(`/datasets/${datasetId}/experiments`);
  const experimentsTab = page.getByRole("tab", { name: /Experiments/ });
  await expect(experimentsTab).toHaveText(/Experiments\s*2/);

  await deleteExperiment({ page, name: "first-experiment" });
  await expect(
    page.getByRole("link", { name: "first-experiment", exact: true })
  ).toHaveCount(0);
  await expect(experimentsTab).toHaveText(/Experiments\s*1/);

  await deleteExperiment({ page, name: "second-experiment" });
  await expect(experimentsTab).toHaveText(/Experiments\s*0/);
  await expect(
    page.getByText(
      "Run experiments to evaluate and improve your AI applications."
    )
  ).toBeVisible();
});
