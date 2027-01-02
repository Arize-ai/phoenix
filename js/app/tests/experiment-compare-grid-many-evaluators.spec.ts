import { randomUUID } from "crypto";
import type { APIRequestContext, Locator, Page } from "@playwright/test";
import { expect, test } from "@playwright/test";

/**
 * A dataset with many evaluators must not make the experiment compare grid
 * unusable: the evaluator summaries must not cover the example rows, and the
 * evaluator list must stay bounded until the user asks for all of it.
 */
const NUM_EXAMPLES = 3;
// the reference output column and the one experiment each get a summary
const NUM_SUMMARY_COLUMNS = 2;
// the grid summarizes this many evaluators before it offers "Show all"
const NUM_COLLAPSED_EVALUATORS = 8;
// each evaluator adds about 33px to a summary, so 9 or more would exceed this
const MAX_COLLAPSED_SUMMARY_HEIGHT_PX = 300;

function getEvaluatorName(evaluatorIndex: number): string {
  return `sdk_eval_${String(evaluatorIndex + 1).padStart(2, "0")}`;
}

/**
 * Creates a dataset with one experiment whose runs each carry one annotation
 * per evaluator, the way evaluators run from an SDK do, and returns the URL of
 * the experiment compare grid.
 */
async function seedExperimentWithEvaluators({
  request,
  numEvaluators,
}: {
  request: APIRequestContext;
  numEvaluators: number;
}): Promise<string> {
  const createDatasetResponse = await request.post(
    "/v1/datasets/upload?sync=true",
    {
      data: {
        action: "create",
        name: `compare-grid-evaluators-${randomUUID().slice(0, 8)}`,
        inputs: Array.from({ length: NUM_EXAMPLES }, (_, exampleIndex) => ({
          question: `Example question ${exampleIndex}`,
        })),
        outputs: Array.from({ length: NUM_EXAMPLES }, (_, exampleIndex) => ({
          answer: `Reference answer ${exampleIndex}`,
        })),
      },
    }
  );
  expect(createDatasetResponse.ok()).toBeTruthy();
  const datasetId: string = (await createDatasetResponse.json()).data
    .dataset_id;

  const examplesResponse = await request.get(
    `/v1/datasets/${datasetId}/examples`
  );
  expect(examplesResponse.ok()).toBeTruthy();
  const exampleIds: string[] = (
    await examplesResponse.json()
  ).data.examples.map((example: { id: string }) => example.id);

  const createExperimentResponse = await request.post(
    `/v1/datasets/${datasetId}/experiments`,
    { data: { name: `experiment-${randomUUID().slice(0, 8)}` } }
  );
  expect(createExperimentResponse.ok()).toBeTruthy();
  const experimentId: string = (await createExperimentResponse.json()).data.id;

  const startTime = new Date(Date.now() - 2000).toISOString();
  const endTime = new Date(Date.now() - 1000).toISOString();
  for (const exampleId of exampleIds) {
    const createRunResponse = await request.post(
      `/v1/experiments/${experimentId}/runs`,
      {
        data: {
          dataset_example_id: exampleId,
          output: { answer: "An answer" },
          repetition_number: 1,
          start_time: startTime,
          end_time: endTime,
        },
      }
    );
    expect(createRunResponse.ok()).toBeTruthy();
    const runId: string = (await createRunResponse.json()).data.id;
    for (
      let evaluatorIndex = 0;
      evaluatorIndex < numEvaluators;
      evaluatorIndex++
    ) {
      const createEvaluationResponse = await request.post(
        "/v1/experiment_evaluations",
        {
          data: {
            experiment_run_id: runId,
            name: getEvaluatorName(evaluatorIndex),
            annotator_kind: "CODE",
            start_time: startTime,
            end_time: endTime,
            result: { label: "PASS", score: 1 },
          },
        }
      );
      expect(createEvaluationResponse.ok()).toBeTruthy();
    }
  }
  return `/datasets/${datasetId}/compare?experimentId=${experimentId}`;
}

/**
 * The height of the row that summarizes each experiment's evaluators
 */
async function getSummaryRowHeight({ table }: { table: Locator }) {
  return table
    .locator("thead tr")
    .nth(1)
    .evaluate((row) => row.getBoundingClientRect().height);
}

/**
 * The compare grid's table and the element that scrolls it
 */
function locateGrid({ page }: { page: Page }): {
  table: Locator;
  scrollContainer: Locator;
} {
  const table = page.locator("table").filter({
    has: page.getByRole("columnheader", { name: /reference output/ }),
  });
  return { table, scrollContainer: table.locator("xpath=..") };
}

test.describe("Experiment compare grid with many evaluators", () => {
  // a short panel, where an unbounded sticky header covers every example row
  test.use({ viewport: { width: 1280, height: 600 } });

  test("keeps the example rows reachable and the summary bounded", async ({
    page,
    request,
  }) => {
    const compareUrl = await seedExperimentWithEvaluators({
      request,
      numEvaluators: 37,
    });
    await page.goto(compareUrl);
    const { table, scrollContainer } = locateGrid({ page });
    const titleCell = table.getByRole("columnheader", {
      name: /reference output/,
    });
    await expect(titleCell).toBeVisible();

    // the summary is cut to the first evaluators, with a way to show them all
    await expect(table.getByRole("button", { name: "Show all" })).toHaveCount(
      NUM_SUMMARY_COLUMNS
    );
    expect(await getSummaryRowHeight({ table })).toBeLessThan(
      MAX_COLLAPSED_SUMMARY_HEIGHT_PX
    );

    // after scrolling to the last example, the title row is still pinned and
    // the example is visible below it rather than covered by it
    await scrollContainer.evaluate((container) => {
      container.scrollTop = container.scrollHeight;
    });
    const lastExample = table
      .getByText(`Example question ${NUM_EXAMPLES - 1}`)
      .first();
    await lastExample.scrollIntoViewIfNeeded();
    await expect(titleCell).toBeInViewport({ ratio: 1 });
    await expect(lastExample).toBeInViewport({ ratio: 1 });
    const titleBox = await titleCell.boundingBox();
    const exampleBox = await lastExample.boundingBox();
    expect(exampleBox!.y).toBeGreaterThanOrEqual(
      titleBox!.y + titleBox!.height
    );

    // every evaluator's result is still listed in the example rows
    await expect(
      table.locator("tbody").getByText(getEvaluatorName(36), { exact: true })
    ).not.toHaveCount(0);
  });

  test("shows the whole summary once the user asks for it", async ({
    page,
    request,
  }) => {
    const compareUrl = await seedExperimentWithEvaluators({
      request,
      numEvaluators: 12,
    });
    await page.goto(compareUrl);
    const { table } = locateGrid({ page });
    const collapsedHeight = await getSummaryRowHeight({ table });

    await table.getByRole("button", { name: "Show all" }).first().click();
    await expect(table.getByRole("button", { name: "Show less" })).toHaveCount(
      NUM_SUMMARY_COLUMNS
    );
    expect(await getSummaryRowHeight({ table })).toBeGreaterThan(
      collapsedHeight
    );

    await table.getByRole("button", { name: "Show less" }).first().click();
    await expect(table.getByRole("button", { name: "Show all" })).toHaveCount(
      NUM_SUMMARY_COLUMNS
    );
    expect(await getSummaryRowHeight({ table })).toBe(collapsedHeight);
  });

  // the toggle appears exactly when the evaluators no longer fit the cap
  for (const { numEvaluators, hasToggle } of [
    { numEvaluators: NUM_COLLAPSED_EVALUATORS, hasToggle: false },
    { numEvaluators: NUM_COLLAPSED_EVALUATORS + 1, hasToggle: true },
  ]) {
    test(`${hasToggle ? "offers" : "does not offer"} Show all with ${numEvaluators} evaluators`, async ({
      page,
      request,
    }) => {
      const compareUrl = await seedExperimentWithEvaluators({
        request,
        numEvaluators,
      });
      await page.goto(compareUrl);
      const { table } = locateGrid({ page });
      await expect(
        table
          .getByText(getEvaluatorName(numEvaluators - 1), { exact: true })
          .first()
      ).toBeAttached();
      await expect(table.getByRole("button", { name: "Show all" })).toHaveCount(
        hasToggle ? NUM_SUMMARY_COLUMNS : 0
      );
    });
  }
});
