import { randomUUID } from "crypto";
import { expect, test } from "@playwright/test";

import { createDecisionEvaluator } from "./utils/createDecisionEvaluator";

const LABELS = ["rude", "polite"];

test("choosing a label filters the evaluations to it until it is removed", async ({
  page,
}) => {
  const request = page.request;
  const name = `evaluations-${randomUUID().slice(0, 8)}`;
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
  const projectEvaluatorId = (await bindingResponse.json()).data.id;

  const spanIds = LABELS.map(() => randomUUID().replace(/-/g, "").slice(0, 16));
  const startTimeMs = Date.now() - 60_000;
  const spansResponse = await request.post(
    `/v1/projects/${encodeURIComponent(name)}/spans`,
    {
      data: {
        data: LABELS.map((label, index) => ({
          name: `${label}-span`,
          context: {
            trace_id: randomUUID().replace(/-/g, ""),
            span_id: spanIds[index],
          },
          span_kind: "CHAIN",
          parent_id: null,
          start_time: new Date(startTimeMs).toISOString(),
          end_time: new Date(startTimeMs + 50).toISOString(),
          status_code: "OK",
          attributes: {},
        })),
      },
    }
  );
  expect(spansResponse.ok()).toBeTruthy();
  // Not found until the spans are inserted.
  await expect
    .poll(async () => {
      const response = await request.post("/v1/span_annotations?sync=true", {
        data: {
          data: LABELS.map((label, index) => ({
            span_id: spanIds[index],
            name,
            annotator_kind: "LLM",
            result: { label },
          })),
        },
      });
      return response.status();
    })
    .toBe(200);

  await page.goto(
    `/projects/${projectId}/evaluators/${projectEvaluatorId}/evaluations`
  );
  const rudeRow = page.getByRole("row").filter({ hasText: "rude-span" });
  const politeRow = page.getByRole("row").filter({ hasText: "polite-span" });
  await expect(rudeRow).toBeVisible();
  await expect(politeRow).toBeVisible();

  const rudeShare = page.getByRole("button", { name: "rude 1 50%" });
  const politeSeries = page.getByRole("button", { name: "Hide polite" });
  const rudeSeries = page.getByRole("button", { name: "Hide rude" });
  await expect(politeSeries).toBeVisible();
  await expect(rudeSeries).toBeVisible();

  await rudeShare.click();
  await expect(politeRow).toBeHidden();
  await expect(rudeRow).toBeVisible();
  await expect(politeSeries).toBeHidden();
  await expect(rudeSeries).toBeVisible();

  await page.reload();
  await expect(rudeRow).toBeVisible();
  await expect(politeRow).toBeHidden();

  await rudeShare.click();
  await expect(politeRow).toBeVisible();

  await rudeShare.click();
  await expect(politeRow).toBeHidden();
  await page.getByRole("button", { name: "Remove", exact: true }).click();
  await expect(politeRow).toBeVisible();
  await expect(rudeRow).toBeVisible();
});
