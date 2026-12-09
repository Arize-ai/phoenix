import { randomUUID } from "crypto";
import type { APIRequestContext } from "@playwright/test";
import { expect, test } from "@playwright/test";

async function createDatasetWithVersions({
  request,
  numVersions,
}: {
  request: APIRequestContext;
  numVersions: number;
}) {
  const datasetName = `versions-aside-${randomUUID().slice(0, 8)}`;
  const createResponse = await request.post("/v1/datasets/upload?sync=true", {
    data: {
      action: "create",
      name: datasetName,
      inputs: [{ question: "version 1" }],
      outputs: [{ answer: "version 1" }],
    },
  });
  expect(createResponse.ok()).toBeTruthy();
  const datasetId: string = (await createResponse.json()).data.dataset_id;
  for (let versionNumber = 2; versionNumber <= numVersions; versionNumber++) {
    const appendResponse = await request.post("/v1/datasets/upload?sync=true", {
      data: {
        action: "append",
        name: datasetName,
        inputs: [{ question: `version ${versionNumber}` }],
        outputs: [{ answer: `version ${versionNumber}` }],
      },
    });
    expect(appendResponse.ok()).toBeTruthy();
  }
  return { datasetId };
}

async function createDatasetWithTwoVersions(request: APIRequestContext) {
  const { datasetId } = await createDatasetWithVersions({
    request,
    numVersions: 2,
  });
  const versionsResponse = await request.get(
    `/v1/datasets/${datasetId}/versions`
  );
  expect(versionsResponse.ok()).toBeTruthy();
  const versionIdsNewestFirst: string[] = (
    await versionsResponse.json()
  ).data.map((version: { version_id: string }) => version.version_id);
  expect(versionIdsNewestFirst).toHaveLength(2);
  return {
    datasetId,
    newestVersionId: versionIdsNewestFirst[0],
    oldestVersionId: versionIdsNewestFirst[1],
  };
}

test.describe("Dataset versions aside", () => {
  test("opens from the examples toolbar with the newest version first and closes from its close button", async ({
    page,
    request,
  }) => {
    const { datasetId, newestVersionId, oldestVersionId } =
      await createDatasetWithTwoVersions(request);
    await page.goto(`/datasets/${datasetId}/examples`);
    await expect(page.getByRole("tab", { name: /Versions/ })).toHaveCount(0);

    const versionsAside = page.getByRole("region", { name: "Versions" });
    const versionsButton = page.getByRole("button", {
      name: "Versions",
      exact: true,
    });
    await expect(versionsAside).toHaveCount(0);
    await expect(versionsButton).toHaveAttribute("aria-expanded", "false");

    await versionsButton.click();
    await expect(versionsButton).toHaveAttribute("aria-expanded", "true");
    const timelineItems = versionsAside.getByRole("listitem");
    await expect(timelineItems).toHaveCount(2);
    await expect(timelineItems.nth(0)).toContainText(newestVersionId);
    await expect(timelineItems.nth(1)).toContainText(oldestVersionId);

    await versionsAside.getByRole("button", { name: "Close versions" }).click();
    await expect(versionsAside).toHaveCount(0);
    await expect(versionsButton).toHaveAttribute("aria-expanded", "false");
  });

  test("stays open across reloads and example details, and starts closed when returning from another tab", async ({
    page,
    request,
  }) => {
    const { datasetId } = await createDatasetWithTwoVersions(request);
    const versionsAside = page.getByRole("region", { name: "Versions" });
    const versionsButton = page.getByRole("button", {
      name: "Versions",
      exact: true,
    });
    await page.goto(`/datasets/${datasetId}/examples`);
    await versionsButton.click();
    await expect(versionsAside).toBeVisible();

    await page.reload();
    await expect(versionsButton).toHaveAttribute("aria-expanded", "true");
    await expect(versionsAside).toBeVisible();

    await page.locator("tbody tr").first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await expect(versionsAside).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(versionsAside).toBeVisible();

    await page.getByRole("tab", { name: /^Experiments/ }).click();
    await page.getByRole("tab", { name: /^Examples/ }).click();
    await expect(versionsButton).toHaveAttribute("aria-expanded", "false");
    await expect(versionsAside).toHaveCount(0);
  });

  test("old versions links open the aside on the examples tab", async ({
    page,
    request,
  }) => {
    const { datasetId } = await createDatasetWithTwoVersions(request);
    await page.goto(`/datasets/${datasetId}/versions`);
    await page.waitForURL(
      `**/datasets/${datasetId}/examples?openVersions=true`
    );
    const versionsAside = page.getByRole("region", { name: "Versions" });
    await expect(versionsAside.getByRole("listitem")).toHaveCount(2);

    await page.locator("tbody tr").first().click();
    await expect(page.getByRole("dialog")).toBeVisible();
    await expect(versionsAside).toBeVisible();
    await page.keyboard.press("Escape");
    await expect(page.getByRole("dialog")).toHaveCount(0);
    await expect(versionsAside).toBeVisible();

    await versionsAside.getByRole("button", { name: "Close versions" }).click();
    await expect(versionsAside).toHaveCount(0);
    await expect(page).toHaveURL(
      new RegExp(`/datasets/${datasetId}/examples$`)
    );
  });

  test("loads more versions when scrolled to the end", async ({
    page,
    request,
  }) => {
    const { datasetId } = await createDatasetWithVersions({
      request,
      numVersions: 51,
    });
    await page.goto(`/datasets/${datasetId}/examples?openVersions=true`);
    const timelineItems = page
      .getByRole("region", { name: "Versions" })
      .getByRole("listitem");
    await expect(timelineItems).toHaveCount(50);

    await timelineItems.last().scrollIntoViewIfNeeded();
    await expect(timelineItems).toHaveCount(51);
  });
});
