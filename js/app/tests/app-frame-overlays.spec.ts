import { expect, test, type Page } from "@playwright/test";

import { DRAWER_SIDE_NAV_GAP_PX } from "@phoenix/components/core/overlay/constants";

async function openAssistant(page: Page) {
  await page.getByRole("button", { name: "Ask PXI" }).click();
  const rail = page.getByRole("complementary", { name: "Assistant" });
  await expect(rail).toBeVisible();
  const acknowledgeButton = rail.getByRole("button", { name: "Acknowledge" });
  const input = rail.getByLabel("Message input");
  await expect(acknowledgeButton.or(input)).toBeVisible();
  if (await acknowledgeButton.isVisible()) {
    await acknowledgeButton.click();
  }
  await expect(input).toBeVisible();
  return rail;
}

// Runs only in the `app-frame` project (see playwright.config.ts), which
// provides the assistant-enabled Phoenix server these tests require.
test.describe("application frame overlays", () => {
  test("Tier 1 keeps the rail collaborative and restores focus", async ({
    page,
  }) => {
    await page.goto("/datasets");
    const rail = await openAssistant(page);
    const railInput = rail.getByLabel("Message input");
    await rail.evaluate((element) => {
      element.setAttribute("data-e2e-identity", "persistent-rail");
    });
    await railInput.fill("draft survives viewport modality");

    const trigger = page.getByTestId("create-dataset-button");
    await trigger.click();

    const dialog = page.getByRole("dialog", { name: "Create Dataset" });
    await expect(dialog).toBeVisible();
    await expect(
      page.getByTestId("application-side-navigation")
    ).toHaveAttribute("inert", "");
    await expect(
      page.getByTestId("application-top-navigation")
    ).not.toHaveAttribute("inert", "");
    await expect(
      page.getByTestId("application-top-navigation-page-controls")
    ).toHaveAttribute("inert", "");
    await expect(page.getByTestId("content")).toHaveAttribute("inert", "");
    await expect(page.getByTestId("application-drawer-plane")).toHaveAttribute(
      "inert",
      ""
    );
    await expect(
      page.getByTestId("application-viewport-modal-plane")
    ).not.toHaveAttribute("inert", "");
    await expect(rail).not.toHaveAttribute("inert", "");
    expect(
      await rail.evaluate((element) => element.closest("[inert]") == null)
    ).toBe(true);
    await expect(dialog).not.toHaveAttribute("aria-modal", "true");

    await dialog.getByRole("tab", { name: "From scratch" }).click();
    await dialog.getByLabel("Dataset Name").fill("collaborative draft");
    await railInput.focus();
    await expect(railInput).toBeFocused();
    await railInput.press("Escape");
    await expect(dialog).toBeVisible();

    await dialog.getByLabel("Dataset Name").focus();
    await dialog.getByLabel("Dataset Name").press("Escape");
    await expect(dialog).not.toBeVisible();
    await expect(page.getByTestId("content")).not.toHaveAttribute("inert", "");
    await expect(trigger).toBeFocused();
    await expect(rail).toHaveAttribute("data-e2e-identity", "persistent-rail");
    await expect(railInput).toHaveValue("draft survives viewport modality");
  });

  test("Tier 1 keeps a detached assistant interactive", async ({ page }) => {
    await page.goto("/datasets");
    const rail = await openAssistant(page);
    await rail
      .getByRole("button", { name: "Switch assistant to floating panel" })
      .click();

    const assistantInput = page.getByLabel("Message input");
    await expect(assistantInput).toBeVisible();
    // The detached panel may float over the top nav; activate the trigger
    // with the keyboard since this test audits assistant interactivity, not
    // trigger hit-targets.
    await page.getByTestId("create-dataset-button").focus();
    await page.keyboard.press("Enter");

    const dialog = page.getByRole("dialog", { name: "Create Dataset" });
    await expect(dialog).toBeVisible();
    expect(
      await assistantInput.evaluate(
        (element) => element.closest("[inert]") == null
      )
    ).toBe(true);

    await assistantInput.fill("detached draft remains interactive");
    await expect(assistantInput).toHaveValue(
      "detached draft remains interactive"
    );
    await page.getByRole("button", { name: "Close assistant" }).click();
    await expect(assistantInput).not.toBeVisible();
    await expect(dialog).toBeVisible();
  });

  test("Tier 1 keeps the closed assistant available from the top nav", async ({
    page,
  }) => {
    await page.goto("/datasets");
    await page.getByTestId("create-dataset-button").click();

    const dialog = page.getByRole("dialog", { name: "Create Dataset" });
    const assistantButton = page.getByRole("button", { name: "Ask PXI" });
    await expect(dialog).toBeVisible();
    await expect(assistantButton).toBeVisible();
    expect(
      await assistantButton.evaluate(
        (element) => element.closest("[inert]") == null
      )
    ).toBe(true);

    await assistantButton.click();
    await expect(
      page.getByRole("complementary", { name: "Assistant" })
    ).toBeVisible();
    await expect(dialog).toBeVisible();
  });

  test("fullscreen dialogs clear the top navigation with matching margins", async ({
    page,
  }) => {
    await page.goto("/datasets");
    await page.getByTestId("create-dataset-button").click();

    const dialog = page.getByRole("dialog", { name: "Create Dataset" });
    await expect(dialog).toBeVisible();

    const [dialogGeometry, viewportGeometry, topNavGeometry, pxiGeometry] =
      await Promise.all([
        dialog.boundingBox(),
        page.getByTestId("application-viewport").boundingBox(),
        page.getByTestId("application-top-navigation").boundingBox(),
        page.getByRole("button", { name: "Ask PXI" }).boundingBox(),
      ]);

    expect(dialogGeometry).not.toBeNull();
    expect(viewportGeometry).not.toBeNull();
    expect(topNavGeometry).not.toBeNull();
    expect(pxiGeometry).not.toBeNull();

    const topMargin = dialogGeometry!.y - viewportGeometry!.y;
    const bottomMargin =
      viewportGeometry!.y +
      viewportGeometry!.height -
      dialogGeometry!.y -
      dialogGeometry!.height;
    expect(topMargin).toBeCloseTo(bottomMargin, 0);
    expect(dialogGeometry!.y).toBeGreaterThanOrEqual(
      topNavGeometry!.y + topNavGeometry!.height
    );
    expect(dialogGeometry!.y).toBeGreaterThanOrEqual(
      pxiGeometry!.y + pxiGeometry!.height
    );
  });

  test("tall non-fullscreen dialogs clear the top navigation", async ({
    page,
    request,
  }) => {
    const datasetName = `app-frame-tall-dialog-${Date.now()}`;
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
    expect(createDatasetResponse.ok()).toBeTruthy();
    const datasetId: string = (await createDatasetResponse.json()).data
      .dataset_id;

    const experimentName = `tall-metadata-${Date.now()}`;
    const metadata = Object.fromEntries(
      Array.from({ length: 60 }, (_, index) => [`key_${index}`, index])
    );
    const createExperimentResponse = await request.post(
      `/v1/datasets/${datasetId}/experiments`,
      { data: { name: experimentName, metadata } }
    );
    expect(createExperimentResponse.ok()).toBeTruthy();

    await page.goto(`/datasets/${datasetId}/experiments`);
    await page
      .getByRole("button", { name: "Experiment action menu" })
      .first()
      .click();
    await page.getByRole("menuitem", { name: "View details" }).click();

    const dialog = page.getByRole("dialog").filter({ hasText: experimentName });
    await expect(dialog).toBeVisible();
    await expect(dialog.getByText('"key_0"')).toBeVisible();
    // The dialog zooms in from scale(0.8), which would report a box that
    // starts lower than its resting position.
    await dialog.evaluate((element) =>
      Promise.all(
        element.getAnimations({ subtree: true }).map(({ finished }) => finished)
      )
    );

    const [dialogGeometry, viewportGeometry, topNavGeometry, pxiGeometry] =
      await Promise.all([
        dialog.boundingBox(),
        page.getByTestId("application-viewport").boundingBox(),
        page.getByTestId("application-top-navigation").boundingBox(),
        page.getByRole("button", { name: "Ask PXI" }).boundingBox(),
      ]);

    expect(dialogGeometry).not.toBeNull();
    expect(viewportGeometry).not.toBeNull();
    expect(topNavGeometry).not.toBeNull();
    expect(pxiGeometry).not.toBeNull();

    const bottomMargin =
      viewportGeometry!.y +
      viewportGeometry!.height -
      dialogGeometry!.y -
      dialogGeometry!.height;
    // A dialog short enough to be centered with room to spare proves nothing.
    expect(bottomMargin).toBeLessThan(topNavGeometry!.height * 2);
    expect(dialogGeometry!.y).toBeGreaterThanOrEqual(
      topNavGeometry!.y + topNavGeometry!.height
    );
    expect(dialogGeometry!.y).toBeGreaterThanOrEqual(
      pxiGeometry!.y + pxiGeometry!.height
    );
  });

  test("centers notifications within the application viewport", async ({
    page,
  }) => {
    await page.goto("/datasets");
    const rail = await openAssistant(page);

    await page.getByTestId("create-dataset-button").click();
    const dialog = page.getByRole("dialog", { name: "Create Dataset" });
    await dialog.getByRole("tab", { name: "From scratch" }).click();
    await dialog
      .getByLabel("Dataset Name")
      .fill(`app-frame-toast-${Date.now()}`);
    await dialog.getByRole("button", { name: "Create Dataset" }).click();

    const toast = page.locator(".react-aria-Toast").filter({
      hasText: "Dataset created",
    });
    await expect(toast).toBeVisible();

    const [toastGeometry, viewportGeometry, railGeometry] = await Promise.all([
      toast.boundingBox(),
      page.getByTestId("application-viewport").boundingBox(),
      rail.boundingBox(),
    ]);

    expect(toastGeometry).not.toBeNull();
    expect(viewportGeometry).not.toBeNull();
    expect(railGeometry).not.toBeNull();
    expect(toastGeometry!.x + toastGeometry!.width / 2).toBeCloseTo(
      viewportGeometry!.x + viewportGeometry!.width / 2,
      0
    );
    expect(toastGeometry!.x + toastGeometry!.width).toBeLessThanOrEqual(
      railGeometry!.x
    );
  });

  test("a drawer belongs to the page-content row and never crosses the rail", async ({
    page,
  }) => {
    await page.goto("/settings/access/members");
    const rail = await openAssistant(page);
    const collapseSideNavigation = page.getByRole("button", {
      name: "Collapse side navigation",
    });
    if (await collapseSideNavigation.isVisible()) {
      await collapseSideNavigation.click();
    }
    const sideNavigation = page.getByTestId("application-side-navigation");
    await sideNavigation.evaluate(async (element) => {
      await Promise.all(
        element
          .getAnimations({ subtree: true })
          .map((animation) => animation.finished.catch(() => {}))
      );
    });
    const railInput = rail.getByLabel("Message input");
    await rail.evaluate((element) => {
      element.setAttribute("data-e2e-identity", "persistent-rail");
    });
    await railInput.fill("draft survives drawer navigation");

    await page.getByRole("link", { name: "member", exact: true }).click();
    const drawer = page.getByRole("complementary", {
      name: "Detail drawer",
    });
    await expect(drawer).toBeVisible();
    await drawer.evaluate(async (element) => {
      await Promise.all(
        element.getAnimations().map((animation) => animation.finished)
      );
    });

    const [contentGeometry, drawerGeometry, railGeometry, viewportGeometry] =
      await Promise.all([
        page.getByTestId("content").boundingBox(),
        drawer.boundingBox(),
        rail.boundingBox(),
        page.getByTestId("application-viewport").boundingBox(),
      ]);

    expect(contentGeometry).not.toBeNull();
    expect(drawerGeometry).not.toBeNull();
    expect(railGeometry).not.toBeNull();
    expect(viewportGeometry).not.toBeNull();

    expect(drawerGeometry!.y).toBeCloseTo(contentGeometry!.y, 0);
    expect(drawerGeometry!.y + drawerGeometry!.height).toBeCloseTo(
      contentGeometry!.y + contentGeometry!.height,
      0
    );
    expect(drawerGeometry!.x + drawerGeometry!.width).toBeCloseTo(
      viewportGeometry!.x + viewportGeometry!.width,
      0
    );
    expect(drawerGeometry!.x + drawerGeometry!.width).toBeLessThanOrEqual(
      railGeometry!.x
    );

    const resizeHandle = drawer.getByRole("separator", {
      name: "Resize drawer",
    });
    await resizeHandle.focus();
    await resizeHandle.press("End");

    const [collapsedDrawerGeometry, collapsedViewportGeometry] =
      await Promise.all([
        drawer.boundingBox(),
        page.getByTestId("application-viewport").boundingBox(),
      ]);
    expect(
      collapsedViewportGeometry!.width - collapsedDrawerGeometry!.width
    ).toBeCloseTo(80, 0);

    await page.getByRole("button", { name: "Expand side navigation" }).click();
    await sideNavigation.evaluate(async (element) => {
      await Promise.all(
        element
          .getAnimations({ subtree: true })
          .map((animation) => animation.finished.catch(() => {}))
      );
    });

    const [expandedDrawerGeometry, expandedViewportGeometry, navGeometry] =
      await Promise.all([
        drawer.boundingBox(),
        page.getByTestId("application-viewport").boundingBox(),
        sideNavigation.boundingBox(),
      ]);
    expect(navGeometry).not.toBeNull();
    expect(
      expandedViewportGeometry!.width -
        expandedDrawerGeometry!.width -
        navGeometry!.width
    ).toBeCloseTo(DRAWER_SIDE_NAV_GAP_PX, 0);

    await expect(rail).toHaveAttribute("data-e2e-identity", "persistent-rail");
    await expect(railInput).toHaveValue("draft survives drawer navigation");
  });
});
